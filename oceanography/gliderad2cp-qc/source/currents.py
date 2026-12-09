"""Synthetic QC and depth integration benchmark for gliderad2cp."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import xarray as xr
from gliderad2cp.process_shear import _quality_control_velocities
from gliderad2cp.process_currents import _grid_velocity, _reference_velocity
from gliderad2cp.tools import get_options

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
LEVELS=(50,70,80,90)
DIMS=("depth","profile_index")

def emit(n,v):
    (OUT/n).write_text(json.dumps(v,indent=2,allow_nan=False)+"\n")

def stage():
    rng=np.random.default_rng(20261209)
    z=np.linspace(0,200,101)
    i=np.arange(8)
    mid=(z[:,None]-1)/200
    e=.07*np.sin(2*np.pi*z[:,None]/200)*(1+.08*i)+.028+.003*i
    n=.045*np.cos(2*np.pi*z[:,None]/200)*(1-.05*i)-.03
    se=.07*2*np.pi/200*np.cos(2*np.pi*mid)*(1+.08*i)
    sn=-.045*2*np.pi/200*np.sin(2*np.pi*mid)*(1-.05*i)
    w=(1+.8*(z[:,None]/200)**2)*(1+.06*i)
    vals=np.stack((se,se,sn,sn))
    total=vals.shape
    bad=rng.random(total)<.20
    corr=np.where(bad,rng.uniform(52,81,total),rng.uniform(83,100,total))
    noise=rng.normal(0,.000045,total)+bad*rng.normal(.001,.0012,total)
    amplitude=rng.uniform(53,66,total); amplitude[:,0,:]=30
    np.savez_compressed(OUT/"mission.npz",depth=z,time=i*3600.,weights=w,
                       truth_e=e,truth_n=n,corr=corr,amplitude=amplitude,shear=vals+noise)

def compute(threshold,quiet=False):
    d=np.load(OUT/"mission.npz")
    t,z,w=d["time"],d["depth"],d["weights"]
    shape=d["shear"].shape
    coords={"depth":z,"profile_index":np.arange(len(t))}
    proxy=xr.Dataset(coords=coords)
    for i in range(4):
        j=str(i+1)
        v=np.zeros(shape[1:]) if quiet else d["shear"][i]
        proxy["VelocityBeam"+j]=DIMS,v*20
        proxy["AmplitudeBeam"+j]=DIMS,d["amplitude"][i]
        proxy["CorrelationBeam"+j]=DIMS,d["corr"][i]
    clean=_quality_control_velocities(proxy,get_options(verbose=False,QC_correlation_threshold=threshold))
    v=np.stack([clean["VelocityBeam"+str(i+1)].values/20 for i in range(4)])
    retained=float(np.isfinite(v).mean())
    avg=xr.Dataset(coords=coords)
    for direction,pair in (("E",v[:2]),("N",v[2:])):
        with np.errstate(invalid="ignore",divide="ignore"):
            med=np.nansum(pair,axis=0)/np.isfinite(pair).sum(axis=0)
        # After reporting retained coverage, fill gaps in gridded shear by linear interpolation.
        for j in range(len(t)):
            good=np.isfinite(med[:,j])
            med[:,j]=np.interp(z,z[good],med[good,j])
        avg["shear_"+direction+"_median"]=DIMS,med
    avg["time_in_bin"]=DIMS,w
    avg["time"]="profile_index",t
    truth=np.stack((d["truth_e"],d["truth_n"]))
    if quiet: truth=np.zeros_like(truth)
    dac=np.average(truth,axis=1,weights=np.broadcast_to(w,truth.shape)).T
    raw=_reference_velocity(_grid_velocity(avg),dict(dac=dac,dive_time=t,xy_displacement_through_water=np.zeros((len(t),2))))
    estimate=np.stack([raw["velocity_"+a+"_DAC_reference"].values for a in "EN"])
    error=estimate-truth
    closure=np.average(estimate,axis=1,weights=np.broadcast_to(w,truth.shape)).T-dac
    return dict(threshold=threshold,retained=retained,rmse=float(np.sqrt(np.mean(error**2))),
                max_abs=float(np.max(np.abs(error))),dac_residual=float(np.max(np.abs(closure)))), (z,truth,estimate,avg)

def baseline():
    b,(z,truth,estimate,avg)=compute(80)
    emit("baseline.json",b)
    cols={k:arr.ravel() for k,arr in zip(("east_truth","north_truth","east_estimate","north_estimate"),(*truth,*estimate))}
    pd.DataFrame(dict(depth=np.repeat(z,truth.shape[-1]),dive=np.tile(np.arange(truth.shape[-1]),len(z)),
                      **cols)).to_csv(OUT/"profiles.csv",index=False)

def sweep():
    pd.DataFrame([compute(x)[0] for x in LEVELS]).to_csv(OUT/"sweep.csv",index=False)

def null():
    emit("null.json",compute(80,True)[0])

def report():
    b=json.loads((OUT/"baseline.json").read_text())
    n=json.loads((OUT/"null.json").read_text())
    s=pd.read_csv(OUT/"sweep.csv")
    emit("validation.json",dict(checks=dict(profile_rmse=b["rmse"]<.02,
        dac_closure=b["dac_residual"]<1e-12,
        retention_monotone=bool((s.retained.diff().iloc[1:]<=0).all()),
        zero_current=n["max_abs"]<1e-12),
        baseline=b,null=n,retention=s.retained.tolist(),qc_rmse=s.rmse.tolist()))

def render():
    import matplotlib.pyplot as plt
    d=np.load(OUT/"mission.npz")
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    im=ax.imshow(d["corr"][0],aspect="auto",extent=[-.5,7.5,200,0],cmap="viridis",vmin=50,vmax=100)
    ax.set(xlabel="Synthetic dive index",ylabel="Depth (m)",title="Input correlation, first along-beam proxy")
    fig.colorbar(im,ax=ax,label="Correlation score")
    fig.savefig(OUT/"quality.png",dpi=150);plt.close(fig)
    p=pd.read_csv(OUT/"profiles.csv");fig,axes=plt.subplots(1,2,sharey=True,figsize=(9,5),layout="constrained")
    for ax,a in zip(axes,("east","north")):
        for dive in (0,3,7):
            g=p[p.dive.eq(dive)]
            h,=ax.plot(g[a+"_truth"],g.depth,label=f"Dive {dive}")
            ax.plot(g[a+"_estimate"],g.depth,"--",color=h.get_color())
        ax.set(xlabel="Velocity (m/s)",title=a.title())
    axes[0].set(ylabel="Depth (m)",ylim=(200,0));axes[1].legend()
    fig.suptitle("Reference profiles (solid) and reconstructed profiles (dashed)")
    fig.savefig(OUT/"profiles.png",dpi=150);plt.close(fig)
    s=pd.read_csv(OUT/"sweep.csv");fig,axes=plt.subplots(1,2,figsize=(8,4),layout="constrained")
    for ax,y,label in zip(axes,(100*s.retained,s.rmse),("Retained measurements (%)","Velocity RMSE (m/s)")):
        ax.plot(s.threshold,y,"o-")
        ax.set(xlabel="Correlation threshold",ylabel=label,xticks=LEVELS)
    fig.savefig(OUT/"sweep.png",dpi=150)

if __name__=="__main__":
    globals()[sys.argv[1]]()
