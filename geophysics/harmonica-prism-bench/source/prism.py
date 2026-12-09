"""Prism gravity and comparison of level-to-level estimates."""
import csv
import json
import sys
from pathlib import Path
import harmonica as hm
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr

out=Path("outputs");out.mkdir(exist_ok=True)
prisms=[[-5300,-1700,-3000,1500,-2600,-400],[2400,5600,-2000,2600,-2100,-500],
        [-900,1300,2500,5300,-2700,-700]]
rho=[500,-350,250]
extent=[-10,10,-10,10]


def save(n,v):
    (out/f"{n}.json").write_text(json.dumps(v,indent=2,allow_nan=False)+"\n")


def fig(f,n):
    f.savefig(out/f"{n}.png",dpi=145)
    plt.close(f)


def physics(x,y,z):
    return hm.prism_gravity((x,y,z),prisms,rho,field="g_z",parallel=False)


def stage():
    rng=np.random.default_rng(42)
    x,y=rng.uniform(-10000,10000,(2,1600))
    obs=physics(x,y,np.full_like(x,500))+rng.normal(0,.05,len(x))
    axis=np.linspace(-10000,10000,40)
    e,n=np.meshgrid(axis,axis)
    z500=physics(e,n,np.full_like(e,500))
    z1000=physics(e,n,np.full_like(e,1000))
    np.savez_compressed(out/"survey.npz",x=x,y=y,obs=obs,axis=axis,z500=z500,z1000=z1000)
    save("manifest",dict(seed=42,points=len(x),prisms=prisms,rho_kg_m3=rho,noise_mgal=.05,levels_m=[500,1000]))
    f,ax=plt.subplots(figsize=(6,5),layout="constrained")
    bound=max(abs(obs))
    p=ax.scatter(x/1000,y/1000,c=obs,s=8,cmap="RdBu_r",vmin=-bound,vmax=bound)
    ax.set(title="Synthetic survey at 500 m",xlabel="Easting (km)",ylabel="Northing (km)",aspect="equal")
    f.colorbar(p,ax=ax,label="Vertical gravity (mGal)")
    fig(f,"survey")


def fit(d,mode):
    args=dict(depth=900,damping=1e-11,parallel=False)
    if mode=="standard":
        m=hm.EquivalentSources(**args)
    else:
        m=hm.EquivalentSourcesGB(window_size=6000,random_state=42,**args)
    x,y,obs,axis=(d[k] for k in ("x","y","obs","axis"))
    m.fit((x,y,np.full_like(x,500)),obs)
    e,n=np.meshgrid(axis,axis)
    pred=m.predict((e,n,np.full_like(e,1000)))
    assert np.isfinite(pred).all()
    np.savez_compressed(out/f"{mode}.npz",prediction=pred)


def fft(d):
    axis=d["axis"]
    g=xr.DataArray(d["z500"],dims=("northing","easting"),coords={"northing":axis,"easting":axis})
    up=hm.upward_continuation(g,height_displacement=500).values
    slope=hm.total_gradient_amplitude(g).values
    tilt=hm.tilt_angle(g).values
    assert all(np.isfinite(x).all() for x in (up,slope,tilt))
    np.savez_compressed(out/"fft.npz",prediction=up,slope=slope,tilt=tilt)


def report(d):
    truth=d["z1000"]
    preds={}
    summary={}
    for mode in ("standard","boosted","fft"):
        with np.load(out/f"{mode}.npz") as p:
            cand=p["prediction"];preds[mode]=cand
            e=cand-truth
            summary[mode]=dict(rmse=float(np.sqrt(np.mean(e**2))),mae=float(np.mean(abs(e))),
                               max_error=float(np.max(abs(e))),peak_abs=float(np.max(abs(cand))))
            if mode=="fft":slope,tilt=p["slope"],p["tilt"]
    bound=float(np.max(abs(d["z500"])))
    s,b,u=summary.values()
    checks=dict(standard_rmse=s["rmse"]<=.5,boosted_rmse=b["rmse"]<=.5,
        comparable=abs(s["rmse"]-b["rmse"])<=.25,total_gradient_nonnegative=bool(np.all(slope>=0)),
        tilt_bounded=bool(np.all(np.abs(tilt)<=np.pi/2)),upward_decay=u["peak_abs"]<bound)
    save("results",dict(methods=summary,checks=checks,peak_input=bound,peak_truth=float(np.max(abs(truth)))))
    save("validation",checks)
    with (out/"metrics.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["method","rmse","mae","max_error","peak_abs"])
        for mode,stats in summary.items():w.writerow([mode,*stats.values()])
    f,axes=plt.subplots(2,3,figsize=(11,7),layout="constrained")
    lim=max(np.max(abs(x)) for x in (truth,preds["standard"],preds["boosted"]))
    erl=max(np.max(abs(x-truth)) for x in preds.values())
    for ax,t,lab in zip(axes[0],(truth,preds["standard"],preds["boosted"]),("Direct prism field","Standard sources","Boosted sources")):
        im=ax.imshow(t,origin="lower",extent=extent,vmin=-lim,vmax=lim,cmap="RdBu_r");ax.set_title(lab)
    f.colorbar(im,ax=axes[0],label="mGal")
    for ax,(key,t) in zip(axes[1],preds.items()):
        im=ax.imshow(t-truth,origin="lower",extent=extent,vmin=-erl,vmax=erl,cmap="RdBu_r")
        ax.set(title=f"{key.title()} residual",xlabel="Easting (km)")
    f.colorbar(im,ax=axes[1],label="Residual (mGal)")
    axes[0,0].set_ylabel("Northing (km)");axes[1,0].set_ylabel("Northing (km)")
    fig(f,"comparison")
    f,axes=plt.subplots(1,2,figsize=(9,3.8),layout="constrained")
    for ax,t,lab in zip(axes,(slope,tilt),("Total gradient magnitude (mGal/m)","Tilt angle (rad)")):
        im=ax.imshow(t,origin="lower",extent=extent,cmap="viridis")
        ax.set(title=lab,xlabel="Easting (km)",ylabel="Northing (km)")
        f.colorbar(im,ax=ax,shrink=.8)
    fig(f,"transforms")


mode=sys.argv[1]
if mode=="stage":stage()
else:
    with np.load(out/"survey.npz") as d:
        if mode in ("standard","boosted"):fit(d,mode)
        elif mode=="fft":fft(d)
        elif mode=="report":report(d)
        else:raise ValueError(mode)
