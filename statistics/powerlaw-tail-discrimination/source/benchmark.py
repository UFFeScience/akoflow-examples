"""Fit power-law tails on deterministic synthetic samples and controls."""
import csv
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
import powerlaw

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
KEYS=("pareto","lognormal","exponential")
MODELS=("exponential","lognormal","truncated_power_law")

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    rng=np.random.default_rng(2026)
    tail=10*(1+rng.pareto(1.5,4000))
    values=np.r_[rng.uniform(1,10,1000),tail]
    rng.shuffle(values)
    np.savez_compressed(OUT/"datasets.npz",pareto=values,scaled=10*values,
        lognormal=rng.lognormal(2,1.5,5000),exponential=rng.exponential(10,5000))
    save("manifest",dict(seed=2026,samples=5000,pareto_tail_samples=4000,alpha=2.5,xmin=10,
        comparison_floor=10,body="uniform [1, 10)",units="dimensionless"))

def fit(v,xmin=None):
    return powerlaw.Fit(v,xmin=xmin,verbose=0)

def parameters(f):
    p=f.power_law
    return dict(alpha=float(p.alpha),xmin=float(f.xmin),sigma=float(p.sigma),ks=float(p.D),tail_size=int(len(f.data)))

def recovery():
    with np.load(OUT/"datasets.npz") as x:
        f=fit(x["pareto"])
    save("recovery",parameters(f))
    d=f.xmin_fitting_results
    np.savez_compressed(OUT/"threshold.npz",x=d["xmins"],ks=d["distances"])

def comparisons():
    rows=[]
    with np.load(OUT/"datasets.npz") as x:
        for k in KEYS:
            f=fit(x[k],10.)
            for other in MODELS:
                llr,p=f.distribution_compare("power_law",other)
                rows.append(dict(dataset=k,alternative=other,log_likelihood_ratio=float(llr),p=float(p),
                    tail_size=int(len(f.data)),xmin=10.,nested=(other=="truncated_power_law")))
    save("comparisons",rows)

def invariance():
    with np.load(OUT/"datasets.npz") as x:
        a,b=(parameters(fit(x[k])) for k in ("pareto","scaled"))
    save("invariance",dict(original=a,scaled=b,alpha_delta=abs(a["alpha"]-b["alpha"]),
        xmin_ratio=b["xmin"]/(10*a["xmin"])))

def report():
    a,b,c=map(read,("recovery","comparisons","invariance"))
    lookup={(r["dataset"],r["alternative"]):r for r in b}
    w=lookup["pareto","exponential"]; e=lookup["exponential","exponential"]; l=lookup["lognormal","lognormal"]
    checks=dict(alpha=abs(a["alpha"]-2.5)<=.15,cutoff=abs(a["xmin"]-10)<=2.5,ks=a["ks"]<=.05,
        powerlaw_vs_exponential=w["log_likelihood_ratio"]>0 and w["p"]<.01,
        exponential_control=e["log_likelihood_ratio"]<0 and e["p"]<.01,
        lognormal_control=l["log_likelihood_ratio"]<=0 or l["p"]>=.05,
        scaling=c["alpha_delta"]<=1e-4 and abs(c["xmin_ratio"]-1)<=1e-4)
    save("validation",dict(checks=checks,recovery=a,comparisons=b,invariance=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        z=csv.DictWriter(f,fieldnames=list(b[0]));z.writeheader();z.writerows(b)

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    fig,axs=plt.subplots(1,3,figsize=(12,4),layout="constrained")
    with np.load(OUT/"datasets.npz") as data:
        for k,ax in zip(KEYS,axs):
            f=fit(data[k],10.)
            x,y=f.ccdf()
            ax.loglog(x,y,color="black",label="Empirical",lw=1.5)
            grid=np.geomspace(10,x[-1],200)
            for name,label in (("power_law","Power law"),("lognormal","Lognormal"),("exponential","Exponential")):
                v=getattr(f,name).ccdf(grid)
                ax.plot(grid,np.where(v>0,v,np.nan),label=label,lw=1)
            ax.set(title=k.capitalize(),xlabel="Value",ylabel="Tail CCDF",ylim=(max(1e-5,.5/len(x)),1.05))
    axs[0].legend()
    finish(fig,"ccdf")
    b=read("comparisons");llr=np.array([r["log_likelihood_ratio"] for r in b]).reshape(3,3)
    fig,ax=plt.subplots(figsize=(9,4),layout="constrained")
    ax.imshow(np.arcsinh(llr),cmap="RdBu",vmin=-7,vmax=7,aspect="auto")
    for i,j in np.ndindex(llr.shape):
        r=b[3*i+j]
        ax.text(j,i,f"R={llr[i,j]:.1f}\np={r['p']:.2g}",ha="center",va="center",
            color="white" if abs(np.arcsinh(llr[i,j]))>4 else "black")
    ax.set(xticks=range(3),xticklabels=["Exponential","Lognormal","Truncated power law"],
           yticks=range(3),yticklabels=KEYS,title="Power law versus each alternative (positive R favours power law)")
    finish(fig,"comparisons")
    a=read("recovery")
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    with np.load(OUT/"threshold.npz") as d:
        ax.semilogx(d["x"],d["ks"],lw=1,label="Candidate cutoffs")
    ax.axvline(a["xmin"],ls="--",label="Selected cutoff")
    ax.axvline(10,ls=":",c="black",label="True cutoff")
    ax.set(xlabel="Lower cutoff",ylabel="Kolmogorov–Smirnov distance")
    ax.legend();finish(fig,"cutoff")

if __name__=="__main__":
    {f.__name__:f for f in (stage,recovery,comparisons,invariance,report,render)}[sys.argv[1]]()
