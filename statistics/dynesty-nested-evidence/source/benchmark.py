"""Validate static and dynamic nested sampling on known Bayesian targets."""
import csv
import json
from pathlib import Path
import sys
import dynesty
import matplotlib.pyplot as plt
import numpy as np
from scipy.special import logsumexp, ndtr

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
SEED=42
NLIVE=400
MEAN=np.array([.5,-.5,.25])
COV=.25*(np.eye(3)*.4+.6)
MEANS=np.array([[-2.,-2.],[2.,2.]])
SIGMA=.4
SHIFT=10.

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    # Gaussian cube mass differs from unity by at most the sum of marginal tail masses.
    gaussian_loss=float(np.sum(ndtr((-5-MEAN)/.5)+ndtr((MEAN-5)/.5)))
    mix_mass=float(np.mean(np.prod(ndtr((5-MEANS)/SIGMA)-ndtr((-5-MEANS)/SIGMA),axis=1)))
    save("spec",dict(seed=SEED,nlive=NLIVE,dlogz=.05,prior=[-5,5],shift=SHIFT,
        gaussian=dict(mean=MEAN.tolist(),cov=COV.tolist(),logz=float(-3*np.log(10)),max_truncation_loss=gaussian_loss),
        mixture=dict(means=MEANS.tolist(),sigma=SIGMA,logz=float(np.log(mix_mass)-2*np.log(10))),
        flat=dict(logz=0)))

def sample(target,mode="static",shift=0):
    spec=read("spec")
    d=2 if target in ("mixture","flat") else 3
    lo,hi=spec["prior"]
    if target=="gaussian":
        mu=np.array(spec[target]["mean"])
        cov=np.array(spec[target]["cov"])
        inv=np.linalg.inv(cov)
        norm=d*np.log(2*np.pi)+np.linalg.slogdet(cov)[1]
        def ll(x):
            dif=x-mu
            return float(-.5*(dif@inv@dif+norm)+shift)
    elif target=="mixture":
        means=np.array(spec[target]["means"])
        sigma=spec[target]["sigma"]
        def ll(x):
            log_a=-.5*np.sum(((x-means)/sigma)**2,axis=1)-d*np.log(sigma*np.sqrt(2*np.pi))
            return float(np.logaddexp(*log_a)-np.log(2)+shift)
    else:
        def ll(x):
            return float(shift)
    def prior(u): return lo+(hi-lo)*u
    kind=dynesty.NestedSampler if mode=="static" else dynesty.DynamicNestedSampler
    s=kind(ll,prior,d,nlive=spec["nlive"],rstate=np.random.default_rng(spec["seed"]),
        bound="multi",sample="rwalk")
    if mode=="static":
        s.run_nested(dlogz=spec["dlogz"],print_progress=False)
    else:
        s.run_nested(dlogz_init=spec["dlogz"],nlive_batch=NLIVE,maxbatch=2,print_progress=False)
    res=s.results
    w=np.exp(res.logwt-logsumexp(res.logwt))
    x=res.samples
    mu=w@x
    std=np.sqrt(w@((x-mu)**2))
    val=float(res.logz[-1]); truth=spec[target]["logz"]+shift
    info=dict(logz=val,error=float(res.logzerr[-1]),reference=truth,
        absolute_error=abs(val-truth),ess=float(1/(w@w)),calls=int(np.sum(res.ncall)),
        mean=mu.tolist(),std=std.tolist())
    if target=="mixture":
        info["positive_mode_weight"]=float(w[np.sum(x,axis=1)>0].sum())
    return info,x,w

def static():
    a,x,w=sample("gaussian")
    save("static",a)
    np.savez_compressed(OUT/"static.npz",samples=x,weights=w)

def dynamic():
    a,x,w=sample("gaussian","dynamic")
    b,y,v=sample("mixture","dynamic")
    save("dynamic",dict(gaussian=a,mixture=b))
    np.savez_compressed(OUT/"dynamic.npz",gaussian=x,gaussian_weights=w,mixture=y,mixture_weights=v)

def controls():
    flat,_,_=sample("flat")
    a,_,_=sample("gaussian")
    b,_,_=sample("gaussian",shift=SHIFT)
    save("controls",dict(flat=flat,unshifted=a,shifted=b,shift_delta=b["logz"]-a["logz"]))

def report():
    a,d,c=map(read,("static","dynamic","controls"))
    g,m=d["gaussian"],d["mixture"]
    checks=dict(gaussian_evidence=all(x["absolute_error"]<=max(.15,3*x["error"]) for x in (a,g)),
        gaussian_moments=all(np.all(np.abs(x["mean"]-MEAN)<=.05) and
            np.all(np.abs(np.array(x["std"])-.5)<=.05) for x in (a,g)),
        bimodal_weight=.42<=m["positive_mode_weight"]<=.58,
        bimodal_evidence=m["absolute_error"]<=.15,
        flat=abs(c["flat"]["logz"])<=.05,shift=abs(c["shift_delta"]-SHIFT)<=.02)
    save("validation",dict(checks=checks,static=a,dynamic=d,controls=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        fields=("logz","error","reference","absolute_error","ess","calls")
        w=csv.writer(f);w.writerow(("case",*fields))
        for k,x in (("static_gaussian",a),("dynamic_gaussian",g),("dynamic_mixture",m),
                    ("flat",c["flat"]),("shifted",c["shifted"])):
            w.writerow((k,*(x[j] for j in fields)))

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    r=read("validation")
    a,g,m=r["static"],r["dynamic"]["gaussian"],r["dynamic"]["mixture"]
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for ax,rs,labels,title in zip(axs,((a,g),(m,)),(("Static","Dynamic"),("Dynamic",)),("Correlated Gaussian","Bimodal mixture")):
        ax.errorbar(range(len(rs)),[x["logz"] for x in rs],yerr=[x["error"] for x in rs],fmt="o",capsize=5,label="Estimate ± 1 reported σ")
        ax.axhline(rs[0]["reference"],ls="--",color=".35",label="Analytic")
        ax.set(xticks=range(len(labels)),xticklabels=labels,ylabel="Log evidence",title=title)
        ax.legend()
    finish(fig,"evidence")
    with np.load(OUT/"dynamic.npz") as d:
        x=d["mixture"];w=d["mixture_weights"]
    fig,ax=plt.subplots(figsize=(6,5),layout="constrained")
    h=ax.hist2d(x[:,0],x[:,1],weights=w,bins=55,range=[[-4,4],[-4,4]],cmap="magma")
    ax.scatter(MEANS[:,0],MEANS[:,1],marker="+",c="cyan",label="Analytic mode centres")
    ax.set(xlabel="Parameter 1",ylabel="Parameter 2",aspect="equal",title="Dynamic nested sampling posterior")
    ax.legend();fig.colorbar(h[3],ax=ax,label="Posterior mass per bin");finish(fig,"bimodal")
    fig,axs=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    for ax,k,label in zip(axs,("ess","calls"),("Effective sample size","Likelihood calls")):
        ax.bar(["Static","Dynamic"],[a[k],g[k]])
        ax.set(ylabel=label,title="Correlated Gaussian")
    finish(fig,"sampling")

if __name__=="__main__":
    {f.__name__:f for f in (stage,static,dynamic,controls,report,render)}[sys.argv[1]]()
