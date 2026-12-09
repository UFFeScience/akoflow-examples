"""Analytical Bayesian regression and ArviZ diagnostic controls."""
import json
import sys
from pathlib import Path

import arviz as az
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from scipy.special import logsumexp
from scipy.stats import rankdata

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
N=120
SHAPE=(4,2000)
SEED=20261209


def write(name,obj):
    (OUT/(name+".json")).write_text(json.dumps(obj,indent=2,allow_nan=False))


def read(name):
    return json.loads((OUT/(name+".json")).read_text())


def load(name):
    with xr.open_datatree(OUT/(name+".nc"),engine="h5netcdf") as tree:
        return tree.load()


def stage():
    rng=np.random.default_rng(SEED)
    x=np.linspace(-2,2,N)
    y=.7+1.4*x+rng.normal(size=N)
    pd.DataFrame(dict(x=x,y=y)).to_csv(OUT/"observations.csv",index=False)
    analytical={}
    for name,design,sigma in [
        ("linear",np.stack([np.ones(N),x],axis=1),1.0),
        ("intercept",np.ones((N,1)),2.0),
    ]:
        labels=["intercept","slope"][:design.shape[1]]
        cov=np.linalg.inv(design.T@design/sigma**2+np.eye(len(labels))/25)
        mean=cov@(design.T@y/sigma**2)
        draw=rng.multivariate_normal(mean,cov,size=SHAPE)
        mu=draw@design.T
        ll=-.5*((y-mu)/sigma)**2-np.log(sigma*np.sqrt(2*np.pi))
        predictive=mu+rng.normal(0,sigma,mu.shape)
        posterior=xr.Dataset({k:(("chain","draw"),draw[:,:,i]) for i,k in enumerate(labels)})
        groups={"/posterior":posterior,
                "/observed_data":xr.Dataset({"y":("obs",y)}),
                "/log_likelihood":xr.Dataset({"y":(("chain","draw","obs"),ll)}),
                "/posterior_predictive":xr.Dataset({"y":(("chain","draw","obs"),predictive)})}
        xr.DataTree.from_dict(groups).to_netcdf(OUT/(name+".nc"),engine="h5netcdf")
        analytical[name]={k:dict(mean=float(mean[i]),sd=float(np.sqrt(cov[i,i])))
                          for i,k in enumerate(labels)}
        if name=="linear":
            bad=posterior.copy(deep=True)
            bad["slope"].values[-1]+=7*np.sqrt(cov[1,1])
            xr.DataTree.from_dict({"/posterior":bad}).to_netcdf(OUT/"shifted.nc",engine="h5netcdf")
    write("analytical",analytical)


def convergence():
    rows={}
    for name in ("linear","shifted"):
        posterior=load(name)["posterior"].dataset
        rows[name]={}
        for k in posterior.data_vars:
            vals=posterior[k].values
            rows[name][k]=dict(rhat=float(az.rhat(vals)),bulk_ess=float(az.ess(vals,method="bulk")),
                 tail_ess=float(az.ess(vals,method="tail",prob=(.05,.95))),mcse=float(az.mcse(vals)))
    write("convergence",rows)


def compare():
    dt={k:load(k) for k in ("linear","intercept")}
    loo={k:az.loo(v,pointwise=True,var_name="y",reff=1.0) for k,v in dt.items()}
    az.compare(loo,round_to="none").to_csv(OUT/"loo-comparison.csv")
    rows={}
    for k,t in dt.items():
        ll=t["log_likelihood"].dataset.y.values.reshape(-1,N)
        # WAIC on the ELPD scale: vectorized pointwise definition. ArviZ 1.x
        # exposes PSIS-LOO, but does not expose the legacy waic function.
        waic_i=logsumexp(ll,axis=0)-np.log(len(ll))-np.var(ll,axis=0)
        rows[k]=dict(loo=float(loo[k].elpd),waic=float(waic_i.sum()),
                     pareto=loo[k].pareto_k.values.tolist(),pointwise=loo[k].elpd_i.values.tolist())
    delta=np.array(rows["linear"]["pointwise"])-rows["intercept"]["pointwise"]
    write("comparison",dict(models=rows,delta=float(delta.sum()),delta_se=float(np.sqrt(N*np.var(delta)))))


def predict():
    dt=load("linear")
    post=dt["posterior"].dataset
    rows={}
    ref=read("analytical")["linear"]
    for k in post.data_vars:
        a=post[k].values
        interval=az.hdi(post[k],prob=.94).values
        rows[k]=dict(mean=float(a.mean()),sd=float(a.std()),hdi=interval.tolist(),
                     mean_error=float(abs(a.mean()-ref[k]["mean"])),
                     sd_error=float(abs(a.std()-ref[k]["sd"])))
    intervals=az.hdi(dt["posterior_predictive"].dataset.y,prob=.94).transpose("obs",...).values
    y=dt["observed_data"].dataset.y.values
    inside=(intervals[:,0]<=y)&(y<=intervals[:,1])
    write("prediction",dict(parameters=rows,coverage=float(inside.mean()),
         lower=intervals[:,0].tolist(),upper=intervals[:,1].tolist()))


def report():
    c,r,p=[read(s) for s in ("convergence","comparison","prediction")]
    full=r["models"]["linear"]; null=r["models"]["intercept"]
    checks=dict(converged=all(v["rhat"]<=1.01 and v["bulk_ess"]>=1000 for v in c["linear"].values()),
        negative_control=c["shifted"]["slope"]["rhat"]>=1.20,
        loo_separation=r["delta"]>=10 and r["delta"]/r["delta_se"]>=2,
        stable_pareto=np.mean(np.asarray(full["pareto"])<.7)>=.98,
        waic_agrees=full["waic"]>null["waic"],
        moments=all(max(x["mean_error"],x["sd_error"])<=.02 for x in p["parameters"].values()),
        coverage=.88<=p["coverage"]<=.98)
    write("validation",dict(checks={k:bool(v) for k,v in checks.items()},
        good_rhat=c["linear"]["slope"]["rhat"],shifted_rhat=c["shifted"]["slope"]["rhat"],
        loo_delta=r["delta"],loo_delta_se=r["delta_se"],coverage=p["coverage"]))


def render():
    pred=read("prediction"); cmp=read("comparison")
    obs=pd.read_csv(OUT/"observations.csv")
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    ax.fill_between(obs.x,pred["lower"],pred["upper"],alpha=.25,label="94% predictive HDI")
    ax.scatter(obs.x,obs.y,s=10,label="Synthetic observations")
    ax.set(xlabel="Predictor x",ylabel="Observed response",title="Observed data and posterior predictions")
    ax.legend();fig.savefig(OUT/"predictive.png",dpi=150);plt.close(fig)
    fig,ax=plt.subplots(2,2,figsize=(10,5.5),layout="constrained")
    for j,k in enumerate(("linear","shifted")):
        v=load(k)["posterior"].dataset.slope.values
        ranks=rankdata(v.ravel()).reshape(v.shape)
        for i in range(4):
            ax[0,j].plot(v[i,:180],alpha=.7,lw=.8)
            ax[1,j].hist(ranks[i],bins=np.linspace(1,v.size+1,21),histtype="step")
        ax[0,j].set(title=k.capitalize()+" slope chains",xlabel="Draw")
        ax[1,j].set(xlabel="Rank across chains",ylabel="Count")
    fig.savefig(OUT/"convergence.png",dpi=150);plt.close(fig)
    fig,ax=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for k,v in cmp["models"].items():
        ax[0].scatter(range(N),v["pareto"],s=9,label=k)
    ax[0].axhline(.7,ls="--",color="black");ax[0].set(xlabel="Observation",ylabel="Pareto k")
    ax[0].legend()
    delta=np.asarray(cmp["models"]["linear"]["pointwise"])-cmp["models"]["intercept"]["pointwise"]
    ax[1].scatter(obs.x,delta,s=10);ax[1].axhline(0,color="black",lw=.8)
    ax[1].set(xlabel="Predictor x",ylabel="Linear − intercept ELPD")
    fig.savefig(OUT/"model-comparison.png",dpi=150)


{"stage":stage,"convergence":convergence,"compare":compare,"predict":predict,
 "report":report,"render":render}[sys.argv[1]]()
