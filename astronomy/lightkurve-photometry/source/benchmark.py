"""Synthetic transit, stellar oscillation, and photometric noise benchmark."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import find_peaks

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
PERIOD,DURATION,DEPTH=3.45,.14,.0015
FREQ=np.array([1.25,2.80,4.15])
EPOCH=2459000.
TASKS=("transit","oscillation","noise")


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def table(name,fields,rows):
    with (OUT/f"{name}.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(fields)
        w.writerows(rows)


def phase(t,p,t0):
    return (t-t0+p/2)%p-p/2


def stage():
    rng=np.random.default_rng(20260331)
    t=np.arange(2880)/48
    white=rng.normal(0,3.5e-4,len(t))
    transit=1+.0016*np.sin(2*np.pi*t/8.4)-DEPTH*(abs(phase(t,PERIOD,.63))<=DURATION/2)+white
    osc=1+sum(a*np.sin(2*np.pi*f*t+p) for f,a,p in zip(FREQ,(.0018,.0012,.00085),(.1,.5,1.2)))
    osc+=rng.normal(0,.00045,len(t))
    clean=rng.normal(0,.0003,len(t))
    noisy=1+clean+.0025*np.sin(2*np.pi*t/5.2)+.0012*np.sin(2*np.pi*t/1.7)
    np.savez_compressed(OUT/"lightcurves.npz",t=t,transit=transit,oscillation=osc,noise=noisy,white=clean)
    write("manifest",dict(seed=20260331,baseline_days=60,cadences=len(t),cadence_minutes=30,epoch_jd=EPOCH,
                          injected_period=PERIOD,injected_duration=DURATION,injected_depth_ppm=DEPTH*1e6,
                          injected_frequencies=FREQ.tolist()))


def lc(t,y,sigma):
    from astropy.time import Time
    import lightkurve as lk
    return lk.LightCurve(time=Time(EPOCH+t,format="jd",scale="tdb"),flux=y,flux_err=np.full(len(y),sigma))


def transit():
    with np.load(OUT/"lightcurves.npz") as d:
        t,y=d["t"],d["transit"]
    curve=lc(t,y,.00035).flatten(window_length=101).remove_outliers(sigma=5)
    p=curve.to_periodogram(method="bls",period=np.arange(1,10.0001,.002),duration=[.10,.12,.14,.16,.18])
    period=float(p.period_at_max_power.value)
    idx=int(np.argmax(p.power.value))
    duration=float(p.duration_at_max_power.value)
    t0=float(p.transit_time_at_max_power.jd)
    depth=float(np.asarray(p.depth)[idx])
    snr=float(np.asarray(p.snr)[idx])
    q=phase(curve.time.jd,period,t0)
    flux=np.asarray(curve.flux)
    time=curve.time.jd-EPOCH
    table("bls",["period_days","power"],zip(p.period.value,p.power.value))
    table("folded",["phase_days","relative_flux"],zip(q,flux))
    np.savez_compressed(OUT/"transit.npz",t=t,y=y,flat_time=time,flat=flux,phase=q,
                        period=p.period.value,power=p.power.value)
    write("transit",dict(period=period,duration=duration,depth_ppm=1e6*depth,snr=snr,t0_offset_days=t0-EPOCH,
                         period_relative_error=abs(period/PERIOD-1),depth_relative_error=abs(depth/DEPTH-1)))


def oscillation():
    with np.load(OUT/"lightcurves.npz") as d:
        t,y=d["t"],d["oscillation"]
    p=lc(t,y,.00045).to_periodogram(method="lombscargle",frequency=np.arange(.1,6.001,.001),freq_unit="1/d")
    freq,power=p.frequency.value,p.power.value
    peaks,_=find_peaks(power,distance=25)
    top=peaks[np.argsort(power[peaks])[-5:][::-1]]
    peaks=freq[top]
    errors=np.min(abs(FREQ[:,None]-peaks),axis=1)
    table("oscillation",["frequency_per_day","power"],zip(freq,power))
    np.savez_compressed(OUT/"oscillation.npz",frequency=freq,power=power)
    write("oscillation",dict(finite=bool(np.isfinite(power).all()),peaks=peaks.tolist(),
                             nearest_errors=errors.tolist(),peak_to_median=float(power[top[0]]/np.median(power))))


def noise():
    with np.load(OUT/"lightcurves.npz") as d:
        t,y,w=d["t"],d["noise"],d["white"]
    curve=lc(t,y,.00030)
    raw=1e6*float(curve.estimate_cdpp())
    after=1e6*float(curve.flatten(window_length=101).estimate_cdpp())
    sizes=np.array([1,2,4,8,16])
    rms=np.array([np.std(w[:len(w)//n*n].reshape(-1,n).mean(axis=1),ddof=1)*1e6 for n in sizes])
    slope=float(np.polyfit(np.log(sizes),np.log(rms),1)[0])
    table("noise",["cadences","white_rms_ppm"],zip(sizes,rms))
    write("noise",dict(cdpp_raw_ppm=raw,cdpp_flat_ppm=after,cdpp_reduction=1-after/raw,bins=sizes.tolist(),
                       rms_ppm=rms.tolist(),slope=slope,monotone=bool(np.all(np.diff(rms)<0))))


def report():
    r={k:read(k) for k in TASKS}
    a,b,c=(r[k] for k in TASKS)
    tests=dict(period=a["period_relative_error"]<=.005,depth=a["depth_relative_error"]<=.20,snr=a["snr"]>=10,
               frequency=b["finite"] and max(b["nearest_errors"])<=.02,cdpp=c["cdpp_reduction"]>=.30,
               noise_monotone=c["monotone"],noise_slope=-.6<=c["slope"]<=-.4)
    write("results",r)
    write("validation",tests)
    table("metrics",["check","passed"],tests.items())


def render():
    r=read("results")
    with np.load(OUT/"transit.npz") as a,np.load(OUT/"oscillation.npz") as b:
        fig,axes=plt.subplots(2,1,figsize=(10,6),layout="constrained")
        axes[0].plot(a["t"],(a["y"]-1)*1e6,lw=.7,label="Raw")
        axes[0].plot(a["flat_time"],(a["flat"]-1)*1e6,lw=.6,label="Flattened")
        axes[0].set(xlabel="Time (days)",ylabel="Flux change (ppm)")
        axes[0].legend()
        keep=abs(a["phase"])<.4
        axes[1].scatter(a["phase"][keep],(a["flat"][keep]-1)*1e6,s=8,alpha=.35)
        edges=np.linspace(-.4,.4,33)
        for low,high in zip(edges[:-1],edges[1:]):
            v=a["flat"][(a["phase"]>=low)&(a["phase"]<high)]
            if len(v):
                axes[1].plot((low+high)/2,(v.mean()-1)*1e6,"o",color="#9d4b29",ms=3)
        axes[1].hlines(-DEPTH*1e6,-DURATION/2,DURATION/2,color="#218c86",ls="--",label="Injected depth")
        axes[1].set(xlabel="Time from mid-transit (days)",ylabel="Flux change (ppm)")
        axes[1].legend()
        fig.savefig(OUT/"transit.png",dpi=150)
        plt.close(fig)
        fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
        axes[0].plot(a["period"],a["power"])
        axes[0].axvline(PERIOD,ls=":",color="gray")
        axes[0].set(title="BLS",xlabel="Period (days)",ylabel="Power")
        axes[1].plot(b["frequency"],b["power"])
        for f in FREQ:
            axes[1].axvline(f,ls=":",color="gray")
        axes[1].set(title="Lomb–Scargle",xlabel="Frequency (1/day)",ylabel="Power")
        fig.savefig(OUT/"spectra.png",dpi=150)
        plt.close(fig)
    n=r["noise"]
    fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    axes[0].bar(["Raw input","Externally flattened"],[n["cdpp_raw_ppm"],n["cdpp_flat_ppm"]])
    axes[0].set(ylabel="SG CDPP proxy (ppm)")
    x=np.array(n["bins"])
    axes[1].loglog(x,n["rms_ppm"],"o-",label="Injected white noise")
    axes[1].loglog(x,n["rms_ppm"][0]/np.sqrt(x),"--",label="Inverse square root")
    axes[1].set(xlabel="Cadences averaged",ylabel="Binned RMS (ppm)")
    axes[1].legend()
    fig.savefig(OUT/"noise.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    {f.__name__:f for f in (stage,transit,oscillation,noise,report,render)}[sys.argv[1]]()
