"""Synthetic StepMix estimator, missingness, and class-count benchmark."""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score, confusion_matrix
from stepmix.datasets import data_bakk_complete, data_bakk_response
from stepmix.stepmix import StepMix

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
SEED=42
SEPS=(.7,.8,.9)
MISSING=(0.,.15,.30)
TRUE_MEANS=np.array([-1.,1.,0.])

def artifact(name):
    direct=OUT/name
    if direct.exists():
        return direct
    found=sorted(Path("inputs").rglob(name))
    if len(found)!=1:
        raise ValueError(f"Expected one {name}: {found}")
    return found[0]

def load(name):
    with np.load(artifact(name)) as z:
        return dict(z)

def save(name,x,y,truth):
    np.savez_compressed(OUT/name,x=x,y=y,truth=truth)

def dump(name,value):
    (OUT/name).write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")

def prepare():
    save("canonical.npz",*data_bakk_response(2000,.8,random_state=SEED))
    cases={}
    for sep in SEPS:
        for missing in MISSING:
            x,y,t=data_bakk_complete(2000,sep,random_state=SEED,nan_ratio=missing)
            key=f"{sep:g}_{missing:g}"
            for part,val in (("x",x),("y",y[:,-1:]),("truth",t)):
                cases[f"{key}_{part}"]=val
    np.savez_compressed(OUT/"fiml.npz",**cases)
    rng=np.random.default_rng(SEED)
    np.savez_compressed(OUT/"null_input.npz",x=rng.binomial(1,[.24,.38,.47,.53,.61,.78],(2000,6)))

def train(x,y=None,k=3,**params):
    model=StepMix(n_components=k,n_init=10,max_iter=1000,abs_tol=1e-7,
                  random_state=SEED,progress_bar=0,**params)
    return model.fit(x,y)

def score(model,x,y,truth):
    predicted=model.predict(x)
    true_idx,fit_idx=linear_sum_assignment(-confusion_matrix(truth,predicted,labels=np.arange(3)))
    means=np.asarray(model.get_parameters()["structural"]["means"]).ravel()
    aligned=np.zeros(3)
    aligned[true_idx]=means[fit_idx]
    return dict(ari=float(adjusted_rand_score(truth,predicted)),
                rmse=float(np.sqrt(np.mean((aligned-TRUE_MEANS)**2))),
                aic=float(model.aic(x,y)),bic=float(model.bic(x,y)),log_likelihood=float(model.score(x,y)*len(x)),
                mean_0=float(aligned[0]),mean_1=float(aligned[1]),mean_2=float(aligned[2]),
                converged=bool(model.converged_))

def table(name,rows):
    with (OUT/name).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)

if __name__=="__main__":
    phase=sys.argv[1]
    if phase=="prepare":
        prepare()
    elif phase=="baseline":
        d=load("canonical.npz")
        x,y,t=(d[k] for k in ("x","y","truth"))
        rows=[]
        for name,step,correction in (("one",1,None),("two",2,None),("naive",3,None),("bch",3,"BCH"),("ml",3,"ML")):
            model=train(x,y,n_steps=step,correction=correction)
            rows.append(dict(estimator=name,**score(model,x,y,t)))
        table("canonical.csv",rows)
    elif phase=="sweep":
        d=load("fiml.npz")
        rows=[]
        for sep in SEPS:
            for missing in MISSING:
                key=f"{sep:g}_{missing:g}"
                x,y,t=(d[f"{key}_{k}"] for k in ("x","y","truth"))
                model=train(x,y,measurement="binary_nan",structural="gaussian_unit_nan")
                rows.append(dict(separation=sep,missing=missing,**score(model,x,y,t)))
        table("sweep.csv",rows)
    elif phase=="null":
        x=load("null_input.npz")["x"]
        rows=[]
        for k in (1,2,3,4):
            model=train(x,k=k)
            rows.append(dict(classes=k,bic=float(model.bic(x)),aic=float(model.aic(x)),
                             log_likelihood=float(model.score(x)*len(x)),converged=bool(model.converged_)))
        table("null.csv",rows)
    elif phase in ("report","render"):
        def read_rows(name):
            with artifact(name).open() as f:
                return list(csv.DictReader(f))
        canonical=read_rows("canonical.csv")
        sweep=read_rows("sweep.csv")
        null=read_rows("null.csv")
        c={row["estimator"]:row for row in canonical}
        grid={(float(r["separation"]),float(r["missing"])):r for r in sweep}
        null_k=int(min(null,key=lambda r:float(r["bic"]))["classes"])
        if phase=="report":
            naive=float(c["naive"]["rmse"])
            ari=[float(grid[s,0.]["ari"]) for s in SEPS]
            checks=dict(corrected_rmse=all(float(c[k]["rmse"])<naive for k in ("two","bch","ml")),
                        canonical_ari=min(float(c[k]["ari"]) for k in ("two","bch","ml"))>=.70,
                        separation_monotonic=bool((np.diff(ari)>0).all()),
                        fiml_finite_and_recovered=all(np.isfinite(float(r["log_likelihood"])) for r in sweep)
                        and float(grid[.9,.3]["ari"])>=.50,
                        null_bic=null_k==1)
            dump("validation.json",dict(checks=checks,rmse={k:float(v["rmse"]) for k,v in c.items()},
                                        ari={k:float(v["ari"]) for k,v in c.items()},complete_data_ari=ari,
                                        high_missing_ari=float(grid[.9,.3]["ari"]),null_selected_classes=null_k))
        else:
            import matplotlib.pyplot as plt
            data=load("canonical.npz")
            fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
            for k in range(3):
                ys=data["y"][data["truth"]==k,0]
                axes[0].hist(ys,bins=np.linspace(-5,5,42),histtype="step",density=True,label=f"Class {k}")
                axes[1].plot(np.mean(data["x"][data["truth"]==k],axis=0),"o-",label=f"Class {k}")
            axes[0].set(title="Distal response distributions",xlabel="Response",ylabel="Density")
            axes[0].legend()
            axes[1].set(title="Measurement profiles",xlabel="Binary feature",ylabel="Probability")
            axes[1].legend()
            fig.savefig(OUT/"input.png",dpi=145)
            plt.close(fig)
            fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
            axes[0].bar(c.keys(),[float(r["rmse"]) for r in c.values()],color="#287b99")
            axes[0].set(title="Estimated response means",ylabel="RMSE against known means")
            for k in range(3):
                axes[1].plot(list(c),[float(r[f"mean_{k}"]) for r in c.values()],"o-",label=f"Class {k}")
                axes[1].axhline(TRUE_MEANS[k],ls=":",color=f"C{k}")
            axes[1].set(title="Aligned class means",ylabel="Response mean")
            axes[1].legend()
            fig.savefig(OUT/"estimators.png",dpi=145)
            plt.close(fig)
            fig,axes=plt.subplots(1,2,figsize=(8,4),layout="constrained")
            mat=np.array([[float(grid[s,m]["ari"]) for m in MISSING] for s in SEPS])
            image=axes[0].imshow(mat,vmin=0,vmax=1,cmap="viridis")
            for (i,j),a in np.ndenumerate(mat):
                axes[0].text(j,i,f"{a:.2f}",ha="center",va="center",color="black" if a>.65 else "white")
            axes[0].set(title="FIML class recovery (ARI)",xlabel="Missing fraction",ylabel="Separation",
                        xticks=range(3),yticks=range(3),xticklabels=MISSING,yticklabels=SEPS)
            fig.colorbar(image,ax=axes[0])
            bic=np.array([float(r["bic"]) for r in null])
            axes[1].plot([int(r["classes"]) for r in null],bic-bic.min(),"o-")
            axes[1].set(title="Homogeneous control",xlabel="Fitted classes",ylabel="BIC minus minimum",xticks=[1,2,3,4])
            fig.savefig(OUT/"sweep.png",dpi=145)
            plt.close(fig)
    else:
        raise ValueError(phase)
