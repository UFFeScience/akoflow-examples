"""Ensemble spatial interpolation on synthetic anisotropic and white-noise fields."""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from scipy.stats import spearmanr
from spatialize.gs.esi import esi_nongriddata

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
SEED=20260601
PARTITIONS=(25,100,250)
COUNTS=(100,250,500)

def file(name):
    direct=OUT/name
    if direct.exists():
        return direct
    found=sorted(Path("inputs").rglob(name))
    if len(found)!=1:
        raise ValueError(f"Expected one {name}: {found}")
    return found[0]

def read(name):
    return json.loads(file(name).read_text())

def dump(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")

def load(name):
    with np.load(file(name)) as z:
        return dict(z)

def smooth(points):
    x,y=points.T/100
    u=.8*(x-.54)+.6*(y-.48)
    v=-.6*(x-.54)+.8*(y-.48)
    return (1.8*np.exp(-((u/.33)**2+(v/.10)**2))
            -.9*np.exp(-(((x-.25)/.17)**2+((y-.72)/.24)**2))
            +.35*np.sin(2*np.pi*(x+.4*y)))

def prepare():
    rng=np.random.default_rng(SEED)
    x=np.linspace(0,100,64)
    target=np.stack(np.meshgrid(x,x,indexing="xy"),axis=-1).reshape(-1,2)
    training=rng.uniform(0,100,(500,2))
    np.savez_compressed(OUT/"benchmark.npz",target=target,train=training,
                        truth=smooth(target),observed=smooth(training),
                        null_truth=rng.normal(size=len(target)),null_observed=rng.normal(size=len(training)))
    dump("design.json",dict(seed=SEED,dimensions=[64,64],ensemble_sizes=PARTITIONS,sample_sizes=COUNTS,
                            local_interpolator="idw",process="mondrian",alpha=.84,exponent=2))

def evaluate(data,n,k,is_null=False):
    t=data["target"]
    s=data["train"][:n]
    vals=data["null_observed" if is_null else "observed"][:n]
    truth=data["null_truth" if is_null else "truth"]
    result=esi_nongriddata(s,vals,t,local_interpolator="idw",p_process="mondrian",
                           n_partitions=k,alpha=.84,exponent=2.,seed=SEED,
                           callback=lambda _:None)
    mean=np.asarray(result.estimation()).reshape(-1)
    samples=np.asarray(result.esi_samples())
    if samples.shape!=(len(t),k):
        raise ValueError(samples.shape)
    prediction_ok=np.isfinite(mean)
    valid=prediction_ok & np.isfinite(samples).any(axis=1)
    low=np.full(len(t),np.nan)
    high=low.copy()
    spread=low.copy()
    low[valid],high[valid]=np.nanquantile(samples[valid],[.05,.95],axis=1)
    spread[valid]=np.nanstd(samples[valid],axis=1)
    distance=cKDTree(s).query(t)[0]
    err=mean[valid]-truth[valid]
    var=float(np.var(truth[valid]))
    score=spearmanr(distance[valid],spread[valid]).statistic
    metrics=dict(samples=n,partitions=k,valid=int(valid.sum()),points=len(t),
                 rmse=float(np.sqrt(np.mean(err**2))),mae=float(np.mean(abs(err))),
                 r2=float(1-np.mean(err**2)/var),truth_std=float(np.sqrt(var)),
                 coverage=float(np.mean((truth[valid]>=low[valid]) & (truth[valid]<=high[valid]))),
                 distance_spread=float(score) if np.isfinite(score) else None,
                 mean_spread=float(np.mean(spread[valid])))
    return metrics,dict(mean=mean,low=low,high=high,spread=spread,distance=distance)

if __name__=="__main__":
    phase=sys.argv[1]
    if phase=="prepare":
        prepare()
    elif phase in ("baseline","null","sweep"):
        data=load("benchmark.npz")
        if phase=="sweep":
            rows=[evaluate(data,n,k)[0] for n in COUNTS for k in PARTITIONS]
            with (OUT/"sweep.csv").open("w",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
        else:
            metrics,fields=evaluate(data,250,250,phase=="null")
            dump(phase+".json",metrics)
            np.savez_compressed(OUT/(phase+"_fields.npz"),**fields)
    elif phase in ("report","render"):
        baseline=read("baseline.json")
        null=read("null.json")
        with file("sweep.csv").open() as f:
            rows=list(csv.DictReader(f))
        table={(int(r["samples"]),int(r["partitions"])):float(r["rmse"]) for r in rows}
        reduction=1-table[500,250]/table[100,250]
        ratio=max(table[n,250]/table[n,25] for n in COUNTS)
        checks=dict(reconstruction=baseline["r2"]>=.85 and baseline["rmse"]<=.35*baseline["truth_std"],
                    calibration=.75<=baseline["coverage"]<=.98 and (baseline["distance_spread"] or 0)>=.25,
                    sweep=reduction>=.20 and ratio<=1.05,
                    white_noise=null["r2"]<=.10 and null["rmse"]>=.90*null["truth_std"])
        if phase=="report":
            dump("validation.json",dict(checks=checks,baseline=baseline,null=null,
                                        sweep_rmse_reduction=reduction,max_partition_rmse_ratio=ratio))
        else:
            import matplotlib.pyplot as plt
            data=load("benchmark.npz")
            base=load("baseline_fields.npz")
            neg=load("null_fields.npz")
            def panel(ax,arr,title,cmap,limit=None):
                image=ax.imshow(arr.reshape(64,64),extent=[0,100,0,100],origin="lower",
                                cmap=cmap, vmin=None if limit is None else limit[0],
                                vmax=None if limit is None else limit[1])
                ax.set(title=title,xlabel="x",ylabel="y")
                return image
            fig,axes=plt.subplots(1,3,figsize=(12,4),layout="constrained")
            limits=(np.min(data["truth"]),np.max(data["truth"]))
            im=panel(axes[0],data["truth"],"Held-out synthetic truth","viridis",limits)
            axes[0].scatter(*data["train"][:250].T,s=4,c="white",alpha=.6)
            panel(axes[1],base["mean"],"Ensemble prediction","viridis",limits)
            fig.colorbar(im,ax=axes[:2])
            fig.colorbar(panel(axes[2],base["mean"]-data["truth"],"Signed error","coolwarm"),ax=axes[2])
            fig.savefig(OUT/"reconstruction.png",dpi=145)
            plt.close(fig)
            fig,axes=plt.subplots(1,3,figsize=(12,4),layout="constrained")
            fig.colorbar(panel(axes[0],base["high"]-base["low"],"Empirical 90% interval width","magma"),ax=axes[0])
            fig.colorbar(panel(axes[1],base["distance"],"Distance to nearest sample","viridis"),ax=axes[1])
            fig.colorbar(panel(axes[2],neg["mean"],"Prediction on white noise","coolwarm"),ax=axes[2])
            fig.savefig(OUT/"uncertainty.png",dpi=145)
            plt.close(fig)
            fig,ax=plt.subplots(figsize=(6,4),layout="constrained")
            for k in PARTITIONS:
                ax.plot(COUNTS,[table[n,k] for n in COUNTS],marker="o",label=f"{k} partitions")
            ax.legend()
            ax.set(title="Sampling density and ensemble size",xlabel="Sample points",ylabel="Held-out RMSE")
            fig.savefig(OUT/"sweep.png",dpi=145)
            plt.close(fig)
    else:
        raise ValueError(phase)
