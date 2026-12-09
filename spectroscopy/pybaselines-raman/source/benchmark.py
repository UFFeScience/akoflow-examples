"""Baseline correction of a synthetic Raman spectrum with known peaks."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
from pybaselines import Baseline

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
FAMILIES={
    "whittaker":{"asls":{"lam":1e6},"airpls":{"lam":1e6},"arpls":{"lam":1e6}},
    "polynomial":{"modpoly":{"poly_order":3},"imodpoly":{"poly_order":3},"penalized_poly":{"poly_order":3}},
    "morphology":{"mor":{"half_window":35},"imor":{"half_window":35},"pspline_asls":{"lam":1e5}},
}


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def stage():
    x=np.linspace(200,1800,1000)
    t=(x-200)/1600
    true=.28+.68*np.exp(-2.8*t)+.39*t*t
    centers=np.array([355,610,865,1180,1510])
    widths=np.array([11,16,19,14,13])
    heights=np.array([.62,.91,1,.71,.80])
    z=(x[None]-centers[:,None])/widths[:,None]
    s=heights[:,None]*np.stack([np.exp(-z[0]**2/2),1/(1+z[1]**2),
                                np.exp(-z[2]**2/2),1/(1+z[3]**2),np.exp(-z[4]**2/2)])
    signal=np.sum(s,axis=0)
    raw=true+signal+np.random.default_rng(20261209).normal(0,.02,len(x))
    np.savez_compressed(OUT/"input.npz",x=x,true=true,signal=signal,raw=raw,centers=centers,widths=widths)
    write("manifest",dict(seed=20261209,n_points=len(x),wavenumber=[200,1800],noise=.02,
                          center=centers.tolist(),width=widths.tolist(),height=heights.tolist(),methods=FAMILIES))


def branch(family):
    manifest=read("manifest")
    with np.load(OUT/"input.npz") as d:
        x,b,signal,raw,centers,widths=(d[k] for k in ("x","true","signal","raw","centers","widths"))
    fitter=Baseline(x_data=x,assume_sorted=True)
    raw_rough=np.linalg.norm(np.diff(raw,n=2))
    models={}
    estimates={}
    for name,kwargs in manifest["methods"][family].items():
        estimate,parameters=getattr(fitter,name)(raw,**kwargs)
        estimates[name]=estimate
        corrected=raw-estimate
        height_errors=[]
        area_errors=[]
        for center,width in zip(centers,widths):
            peak=abs(x-center)<=width
            window=abs(x-center)<=3*width
            h=np.max(signal[peak])
            height_errors.append(float(abs(np.max(corrected[peak])/h-1)))
            a=np.trapezoid(signal[window],x[window])
            area_errors.append(float(abs(np.trapezoid(corrected[window],x[window])/a-1)))
        convergence=parameters.get("tol_history")
        models[name]=dict(rmse=float(np.sqrt(np.mean((estimate-b)**2))),
                          roughness_ratio=float(np.linalg.norm(np.diff(estimate,n=2))/raw_rough),
                          area=float(np.trapezoid(corrected,x)),finite=bool(np.isfinite(estimate).all()),
                          height_errors=height_errors,area_errors=area_errors,
                          final_iteration_change=float(convergence[-1]) if convergence is not None and len(convergence) else None)
    write(family,models)
    np.savez(OUT/f"{family}.npz",**estimates)


def report():
    groups={family:read(family) for family in FAMILIES}
    best={family:min(methods,key=lambda k:methods[k]["rmse"]) for family,methods in groups.items()}
    checks=dict(whittaker_rmse=min(groups["whittaker"][m]["rmse"] for m in ("airpls","arpls"))<=.05,
                pspline_rmse=groups["morphology"]["pspline_asls"]["rmse"]<=.05)
    rows=[]
    for family,methods in groups.items():
        checks[f"{family}_peak_height"]=max(methods[best[family]]["height_errors"])<=.05
        for name,r in methods.items():
            checks[f"{name}_physical"]=r["finite"] and r["roughness_ratio"]<1 and r["area"]>0
            rows.append((family,name,r["rmse"],max(r["height_errors"]),max(r["area_errors"]),
                         r["roughness_ratio"],r["area"]))
    write("results",dict(groups=groups,best=best))
    write("validation",checks)
    with (OUT/"metrics.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["family","method","baseline_rmse","max_peak_height_error","max_peak_area_error","roughness_ratio","area"])
        w.writerows(sorted(rows,key=lambda r:r[2]))


def render():
    r=read("results")
    with np.load(OUT/"input.npz") as d:
        x,b,raw,centers=(d[k] for k in ("x","true","raw","centers"))
    colors=("#166a83","#a85727","#58844c")
    fig,ax=plt.subplots(figsize=(10,4),layout="constrained")
    ax.plot(x,raw,color="#909ba3",lw=.7,label="Raw spectrum")
    ax.plot(x,b,color="black",ls="--",label="True baseline")
    for color,(family,name) in zip(colors,r["best"].items()):
        with np.load(OUT/f"{family}.npz") as fits:
            ax.plot(x,fits[name],color=color,label=name)
    ax.scatter(centers,np.interp(centers,x,raw),marker="v",color="black",label="Planted peaks")
    ax.set(xlabel="Raman shift (cm⁻¹)",ylabel="Intensity")
    ax.legend(ncol=3)
    fig.savefig(OUT/"overlay.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(3,1,figsize=(9,6),layout="constrained",sharex=True,sharey=True)
    for ax,family in zip(axes,FAMILIES):
        with np.load(OUT/f"{family}.npz") as fits:
            for key in fits.files:
                ax.plot(x,fits[key]-b,label=key)
        ax.axhline(0,ls=":",color="gray")
        ax.set(ylabel="Baseline error",title=family.capitalize())
        ax.legend(ncol=3)
    axes[-1].set_xlabel("Raman shift (cm⁻¹)")
    fig.savefig(OUT/"residuals.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained",sharey=True)
    rows=sorted(((n,m) for group in r["groups"].values() for n,m in group.items()),key=lambda item:item[1]["rmse"])
    names=[n for n,_ in rows]
    axes[0].barh(names,[m["rmse"] for _,m in rows],color=colors[0])
    axes[1].barh(names,[100*max(m["height_errors"]) for _,m in rows],color=colors[1])
    axes[0].invert_yaxis()
    axes[0].set_xlabel("Baseline RMSE")
    axes[1].set_xlabel("Maximum peak-height error (%)")
    axes[1].axvline(5,color="gray",ls=":")
    fig.savefig(OUT/"ranking.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    key=sys.argv[1]
    if key in FAMILIES:
        branch(key)
    else:
        {f.__name__:f for f in (stage,report,render)}[key]()
