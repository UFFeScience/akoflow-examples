"""Synthetic seismic arrivals, instrument response and elastic sources."""
import csv
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import welch
from pyrocko.trace import Trace
from pyrocko.response import PoleZeroResponse
from pyrocko.moment_tensor import MomentTensor

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
DT=.01
TIME=np.arange(6000)*DT
SNRS=(20,10,5)
MOM=1.2e16


def write(name,obj):
    (OUT/(name+".json")).write_text(json.dumps(obj,indent=2,allow_nan=False))


def read(name):
    return json.loads((OUT/(name+".json")).read_text())


def packet(t,f):
    z=np.maximum(t,0.)
    return (t>=0)*np.exp(-z/.40)*np.sin(2*np.pi*f*z)


def stage():
    rng=np.random.default_rng(20261209)
    distance=np.linspace(50,250,12)
    p=5+distance/6.;s=5+distance/3.55
    data=[]
    for snr in SNRS:
        rows=[]
        for pt,st in zip(p,s):
            signal=np.stack([packet(TIME-pt,5),.7*packet(TIME-st,3),
                             .35*packet(TIME-pt,5)+.5*packet(TIME-st,3)])
            windows=[(TIME>=pt)&(TIME<pt+.4),(TIME>=st)&(TIME<st+.4),(TIME>=pt)&(TIME<pt+.4)]
            scale=np.array([np.sqrt(np.mean(row[w]**2)) for row,w in zip(signal,windows)])
            rows.append(signal+scale[:,None]*10**(-snr/20)*rng.standard_normal(signal.shape))
        data.append(rows)
    x=TIME-30
    clean=np.exp(-x*x/(2*4.**2))*(np.sin(2*np.pi*.9*x)+.6*np.sin(2*np.pi*3*x)+.2*np.sin(2*np.pi*7*x))
    np.savez_compressed(OUT/"fixtures.npz",traces=data,clean=clean,p=p,s=s,distance=distance)
    write("fixtures",dict(seed=20261209,dt=DT,azimuth=np.arange(0,360,30).tolist(),
          snr_db=SNRS,poles=[[-2,5],[-2,-5]],zeros=[[0,0]],gain=2.,
          moment_scale=MOM,components=["Z","N","E"]))


def picks():
    source=np.load(OUT/"fixtures.npz")
    rows=[];metrics={}
    for idx,snr in enumerate(SNRS):
        for phase,channel,times in [("P",0,source["p"]),("S",1,source["s"])]:
            errors=[];false=0
            for station,(y,truth) in enumerate(zip(source["traces"][idx,:,channel,:],times)):
                tr=Trace(tmin=0,deltat=DT,ydata=y.copy())
                tr.bandpass_fft(1.,12.)
                tr.sta_lta_centered(.22,2.0,scalingmethod=1)
                x=tr.get_xdata(); z=tr.ydata
                idxs=np.where((z[1:]>=.22)&(z[:-1]<.22))[0]+1
                # Evaluation windows are relative to the known fixture arrival.
                before=idxs[(x[idxs]>=2)&(x[idxs]<truth-1.)]
                close=idxs[(x[idxs]>=truth-1.)&(x[idxs]<=truth+1.)]
                detected=float(x[close[0]]) if len(close) else None
                false+=int(bool(len(before)))
                error=None if detected is None else detected-float(truth)
                if error is not None:
                    errors.append(abs(error))
                rows.append(dict(snr=snr,phase=phase,station=station+1,
                                 truth=float(truth),pick=detected,error=error,
                                 prior_trigger=bool(len(before))))
            metrics[f"{snr}_{phase}"]=dict(detection_rate=len(errors)/12,
                median_abs_error=float(np.median(errors)) if errors else None,prior_triggers=false)
    with (OUT/"picks.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    write("picks",metrics)


def spectral():
    a=read("fixtures")
    y=np.load(OUT/"fixtures.npz")["clean"]
    resp=PoleZeroResponse(zeros=[complex(*v) for v in a["zeros"]],
                          poles=[complex(*v) for v in a["poles"]],constant=a["gain"])
    tr=Trace(tmin=0,deltat=DT,ydata=y.copy())
    kwargs=dict(tfade=3.,freqlimits=(.05,.1,10.,12.),transfer_function=resp,
                cut_off_fading=False,demean=False)
    counts=tr.transfer(**kwargs)
    recovered=counts.transfer(invert=True,**kwargs).ydata
    central=slice(600,5400)
    err=np.linalg.norm((recovered-y)[central])/np.linalg.norm(y[central])
    f,psd=welch(np.stack([y,counts.ydata,recovered]),fs=1/DT,nperseg=1024)
    np.savez_compressed(OUT/"spectral.npz",clean=y,counts=counts.ydata,recovered=recovered,
                        frequencies=f,psd=psd)
    write("spectral",dict(relative_l2=float(err)))


def moments():
    iso=np.eye(3);dc=np.diag([1.,0.,-1.]);clvd=np.diag([1.,-.5,-.5])
    targets={"ISO":(1.,0.,0.),"DC":(0.,1.,0.),"CLVD":(0.,0.,1.),"Mixed":(.15,.70,.15)}
    result={}
    for name,target in targets.items():
        m=MOM*sum(w*v for w,v in zip(target,(iso,dc,clvd)))
        mt=MomentTensor(m=m)
        split=mt.standard_decomposition()
        expected=np.linalg.norm(m)/np.sqrt(2)
        mw_ref=np.log10(expected*1e7)/1.5-10.7
        result[name]=dict(ratios=[float(x[1]) for x in split[:3]],target=target,
           scalar_moment=float(mt.scalar_moment()),decomposition_moment=float(split[-1][0]),
           magnitude=float(mt.moment_magnitude()),magnitude_reference=float(mw_ref),
           magnitude_9_1=float((np.log10(expected)-9.1)/1.5),
           trace_relative=float(abs(np.trace(mt.deviatoric().m()))/expected),
           dc_nodal_planes=[list(map(float,v)) for v in mt.both_strike_dip_rake()] if name=="DC" else [])
    write("moments",result)


def report():
    p,s,m=[read(n) for n in ("picks","spectral","moments")]
    good=[p[f"{n}_P"] for n in (20,10)]
    checks=dict(arrivals=all(v["median_abs_error"] is not None and v["median_abs_error"]<=.15 and
                 v["detection_rate"]>=.9 and not v["prior_triggers"] for v in good),
       response=s["relative_l2"]<=1e-3,
       decomposition=all(max(abs(np.array(v["ratios"])-v["target"]))<=1e-4 for v in m.values()),
       magnitude=all(abs(v["magnitude"]-v["magnitude_reference"])<=1e-6 for v in m.values()),
       deviatoric=all(v["trace_relative"]<=1e-12 for v in m.values()))
    write("validation",dict(checks={k:bool(v) for k,v in checks.items()},picks=p,spectral=s,moments=m))


def render():
    a=np.load(OUT/"fixtures.npz")
    rows=list(csv.DictReader((OUT/"picks.csv").open()))
    fig,axes=plt.subplots(1,3,figsize=(12,4.7),layout="constrained",sharey=True)
    for i,(snr,ax) in enumerate(zip(SNRS,axes)):
        for j in range(12):
            x=a["traces"][i,j,0]
            ax.plot(TIME,j+1+.48*x/np.max(abs(x)),lw=.45,color="black")
        ax.scatter(a["p"],np.arange(1,13),s=11,label="True P")
        r=[x for x in rows if x["snr"]==str(snr) and x["phase"]=="P" and x["pick"]]
        ax.scatter([float(v["pick"]) for v in r],[int(v["station"]) for v in r],
                   s=14,marker="x",label="Picked P")
        ax.set(xlim=(7,50),title=f"{snr} dB",xlabel="Time (s)")
    axes[0].set_ylabel("Station");axes[0].legend(fontsize=8)
    fig.savefig(OUT/"waveforms.png",dpi=150);plt.close(fig)
    x=np.load(OUT/"spectral.npz")
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for v,lab in zip(x["psd"],("original","instrument","recovered")):
        axes[0].semilogy(x["frequencies"],np.maximum(v,1e-30),label=lab)
    axes[0].set(xlim=(0,12),xlabel="Frequency (Hz)",ylabel="PSD");axes[0].legend()
    axes[1].plot(TIME,x["recovered"]-x["clean"])
    axes[1].set(xlabel="Time (s)",ylabel="Recovered − original")
    fig.savefig(OUT/"response.png",dpi=150);plt.close(fig)
    m=read("moments");values=np.array([x["ratios"] for x in m.values()])
    fig,ax=plt.subplots(figsize=(7.5,4),layout="constrained")
    for j,label in enumerate(("ISO","DC","CLVD")):
        ax.bar(list(m),values[:,j],bottom=values[:,:j].sum(axis=1),label=label)
    ax.set(ylabel="Standard decomposition moment fraction",ylim=(0,1.05));ax.legend()
    fig.savefig(OUT/"moments.png",dpi=150)


{"stage":stage,"picks":picks,"spectral":spectral,"moments":moments,
 "report":report,"render":render}[sys.argv[1]]()
