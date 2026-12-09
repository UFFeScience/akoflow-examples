"""Survival-analysis verification with fully synthetic event times."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from lifelines import CoxPHFitter, KaplanMeierFitter, LogLogisticAFTFitter, LogNormalAFTFitter, WeibullAFTFitter
from lifelines.statistics import logrank_test, proportional_hazard_test
from lifelines.utils import concordance_index

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
TASKS=("km","cox","aft","cv")
FEATURES=("x1","x2","x3")
SHAPE=1.5


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def frame(name):
    return pd.read_csv(OUT/f"{name}.csv")


def stage():
    rng=np.random.default_rng(42)
    n=2000
    arm=np.tile([0,1],n//2)
    rng.shuffle(arm)
    scale=10*np.where(arm==0,1.,1.6)
    event=scale*rng.weibull(SHAPE,n)
    censor=rng.exponential(31.,n)
    km=pd.DataFrame(dict(time=np.minimum(event,censor),event=(event<=censor).astype(int),arm=arm))
    km.to_csv(OUT/"arms.csv",index=False)
    x=rng.normal(size=(n,3))
    beta=np.array([.8,-.5,0.])
    event=10*rng.weibull(SHAPE,n)*np.exp(-x@beta/SHAPE)
    censor=rng.exponential(24.,n)
    model=pd.DataFrame(x,columns=FEATURES)
    model["time"]=np.minimum(event,censor)
    model["event"]=(event<=censor).astype(int)
    # Assign reproducible shuffled folds without leaking any event times.
    model["fold"]=rng.permutation(n)%5
    model.to_csv(OUT/"covariates.csv",index=False)
    write("manifest",dict(seed=42,n_per_cohort=n,shape=SHAPE,arm_scale=[10,16],beta=beta.tolist(),
                          km_censoring=float(1-km.event.mean()),ph_censoring=float(1-model.event.mean())))


def km():
    d=frame("arms")
    cfg=read("manifest")
    groups=[d[d.arm==i] for i in range(2)]
    end=float((16*(-np.log(.2))**(1/SHAPE)))
    ts=np.linspace(0,end,201)
    profiles=[]
    for group,scale in zip(groups,cfg["arm_scale"]):
        fit=KaplanMeierFitter().fit(group.time,group.event)
        sf=fit.survival_function_
        ci=fit.confidence_interval_
        indices=np.maximum(0,np.searchsorted(sf.index,ts,side="right")-1)
        curve=sf.to_numpy().ravel()[indices]
        lo,hi=ci.to_numpy()[indices].T
        truth=np.exp(-(ts/scale)**SHAPE)
        profiles.append(dict(estimate=curve.tolist(),truth=truth.tolist(),low=lo.tolist(),high=hi.tolist(),
                             at_risk=[int(np.sum(group.time>=t)) for t in ts[::40]],
                             max_error=float(np.max(abs(curve-truth))),
                             monotone=bool(np.all(np.diff(sf.to_numpy().ravel())<=1e-12)),
                             bounded=bool(np.min(curve)>=0 and np.max(curve)<=1 and curve[0]==1),
                             median=float(fit.median_survival_time_)))
    a,b=groups
    lr=logrank_test(a.time,b.time,event_observed_A=a.event,event_observed_B=b.event)
    write("km",dict(t=ts.tolist(),arms=profiles,logrank=float(lr.p_value)))


def cox():
    d=frame("covariates").drop(columns="fold")
    model=CoxPHFitter().fit(d,"time","event")
    ph=proportional_hazard_test(model,d,time_transform="rank").summary
    cfg=read("manifest")
    rows={}
    for i,key in enumerate(FEATURES):
        q=model.summary.loc[key]
        beta=float(q["coef"])
        lo,hi=float(q["coef lower 95%"]),float(q["coef upper 95%"])
        ref=cfg["beta"][i]
        rows[key]=dict(beta=beta,hazard_ratio=float(q["exp(coef)"]),lower=lo,upper=hi,
                       true=ref,covered=lo<=ref<=hi,p=float(q["p"]),ph_p=float(ph.loc[key,"p"]))
    write("cox",dict(coefficients=rows,c_index=float(model.concordance_index_)))


def aft():
    d=frame("covariates").drop(columns="fold")
    profiles=pd.DataFrame([[-1.,0.,0.],[0.,0.,0.],[1.,0.,0.]],columns=FEATURES)
    t=np.linspace(0,32,161)
    models={}
    for name,cls in (("Weibull",WeibullAFTFitter),("Log-normal",LogNormalAFTFitter),("Log-logistic",LogLogisticAFTFitter)):
        m=cls().fit(d,"time","event")
        model=dict(aic=float(m.AIC_),c_index=float(m.concordance_index_),
                   profiles=m.predict_survival_function(profiles,times=t).to_numpy().T.tolist())
        if name=="Weibull":
            model["shape"]=float(np.exp(m.params_.loc[("rho_","Intercept")]))
            model["alpha"]={k:float(m.params_.loc[("lambda_",k)]) for k in FEATURES}
        models[name]=model
    truth=np.exp(-np.exp(.8*profiles.x1.to_numpy()[:,None])*(t[None]/10)**SHAPE)
    write("aft",dict(t=t.tolist(),models=models,truth=truth.tolist()))


def cv():
    d=frame("covariates")
    scores=[]
    for i in range(5):
        train=d[d.fold!=i].drop(columns="fold")
        test=d[d.fold==i].drop(columns="fold")
        model=WeibullAFTFitter().fit(train,"time","event")
        scores.append(float(concordance_index(test.time,model.predict_median(test),test.event)))
    write("cv",dict(folds=scores,mean=float(np.mean(scores))))


def report():
    r={key:read(key) for key in TASKS}
    a,b,c,d=(r[key] for key in TASKS)
    w=c["models"]["Weibull"]
    checks=dict(km_error=max(z["max_error"] for z in a["arms"])<=.04,
                km_valid=all(z["bounded"] and z["monotone"] for z in a["arms"]),
                logrank=a["logrank"]<1e-6,median_order=a["arms"][0]["median"]<a["arms"][1]["median"],
                cox_error=max(abs(z["beta"]-z["true"]) for z in b["coefficients"].values())<=.12,
                cox_null=b["coefficients"]["x3"]["p"]>=.05,cox_concordance=b["c_index"]>=.70,
                aft_shape=abs(w["shape"]-SHAPE)<=.10,aft_aic=all(w["aic"]<z["aic"] for name,z in c["models"].items() if name!="Weibull"),
                aft_cv=d["mean"]>=.70)
    write("results",r)
    write("validation",checks)
    with (OUT/"metrics.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["check","passed"])
        w.writerows(checks.items())


def render():
    r=read("results")
    a,b,c=(r[k] for k in ("km","cox","aft"))
    t=a["t"]
    fig,ax=plt.subplots(figsize=(8,4.5),layout="constrained")
    for arm,name,color in zip(a["arms"],("Control","Treatment"),("#286b9b","#ad572c")):
        ax.step(t,arm["estimate"],where="post",color=color,label=f"{name} · KM")
        ax.fill_between(t,arm["low"],arm["high"],step="post",color=color,alpha=.16)
        ax.plot(t,arm["truth"],"--",color=color,lw=1,label=f"{name} · true")
    ax.set(xlabel="Synthetic time",ylabel="Survival probability",ylim=(0,1.02))
    ax.legend()
    fig.savefig(OUT/"km.png",dpi=150)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,3.5),layout="constrained")
    for i,(k,z) in enumerate(b["coefficients"].items()):
        ax.errorbar(z["beta"],i,xerr=[[z["beta"]-z["lower"]],[z["upper"]-z["beta"]]],fmt="o",color="#286b9b")
        ax.scatter(z["true"],i,marker="x",color="#ad572c",label="Generating coefficient" if i==0 else None)
    ax.axvline(0,color="gray",ls=":")
    ax.set(yticks=range(3),yticklabels=FEATURES,xlabel="Log hazard ratio (95% CI)")
    ax.legend()
    fig.savefig(OUT/"cox.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    axes[0].plot(c["t"],c["truth"][1],"k--",label="Generating curve")
    for name,z in c["models"].items():
        axes[0].plot(c["t"],z["profiles"][1],label=name)
    axes[0].set(xlabel="Synthetic time",ylabel="Survival at zero covariates")
    axes[0].legend()
    minimum=min(z["aic"] for z in c["models"].values())
    axes[1].bar(list(c["models"]),[z["aic"]-minimum for z in c["models"].values()])
    axes[1].set(ylabel="AIC difference from best")
    axes[1].tick_params(axis="x",rotation=20)
    fig.savefig(OUT/"aft.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    {f.__name__:f for f in (stage,km,cox,aft,cv,report,render)}[sys.argv[1]]()
