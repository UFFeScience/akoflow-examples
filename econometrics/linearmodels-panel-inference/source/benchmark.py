"""Compare panel and instrumental-variable estimators on known generators."""
import csv
import json
from pathlib import Path
import sys

from linearmodels.iv import IV2SLS
from linearmodels.panel import PanelOLS, RandomEffects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import chi2

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
BETA=np.array([2.5,-1.2])
IV_BETA=1.8
N=200
T=12

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    rng=np.random.default_rng(42)
    v={}
    for k in ("correlated","orthogonal"):
        a=rng.normal(0,1.6,N)
        x=rng.normal(size=(N,T,2))
        if k=="correlated":
            x[:,:,0]=.62*x[:,:,0]+.85*a[:,None]
        y=x@BETA+a[:,None]+rng.normal(0,.8,(N,T))
        v[k]=np.column_stack((y.ravel(),x.reshape(-1,2)))
    z,u,w=rng.normal(size=(3,N*T))
    endog=1.25*z+u
    response=IV_BETA*endog+1.5*u+.6*w
    v["iv"]=np.column_stack((response,endog,z))
    np.savez_compressed(OUT/"panel.npz",**v)
    save("manifest",dict(seed=42,entities=N,periods=T,panel_slopes=BETA.tolist(),iv_slope=IV_BETA))

def frame(name):
    with np.load(OUT/"panel.npz") as d:
        t=pd.DataFrame(d[name], columns=("y","x1","x2") if name!="iv" else ("y","x","z"))
    if name!="iv":
        t.index=pd.MultiIndex.from_product([range(N),range(T)],names=["entity","period"])
    t["const"]=1.
    return t

def panel(df):
    x=df[["const","x1","x2"]]
    fe=PanelOLS(df.y,x,entity_effects=True).fit(cov_type="unadjusted")
    re=RandomEffects(df.y,x).fit(cov_type="unadjusted")
    names=["x1","x2"]
    d=fe.params[names].to_numpy()-re.params[names].to_numpy()
    # Classical common-variance comparison for these homoskedastic fixtures.
    v=fe.cov.loc[names,names].to_numpy()-re.cov.loc[names,names].to_numpy()*fe.s2/re.s2
    v=(v+v.T)/2
    eig=np.linalg.eigvalsh(v)
    estimable=bool(np.all(eig>1e-14))
    h=float(d@np.linalg.solve(v,d)) if estimable else None
    return dict(fe=fe.params[names].tolist(),re=re.params[names].tolist(),
        fe_se=fe.std_errors[names].tolist(),re_se=re.std_errors[names].tolist(),
        hausman=dict(estimable=estimable,stat=h,p=float(chi2.sf(h,len(names))) if estimable else None,
                     minimum_covariance_eigenvalue=float(eig.min())))

def correlated():
    save("correlated",panel(frame("correlated")))

def orthogonal():
    df=frame("orthogonal")
    a=panel(df);b=panel(df.sample(frac=1,random_state=42))
    ds={}
    for m in ("fe","re"):
        ds[m]=float(np.max(abs(np.asarray(a[m])-b[m])))
    h,j=(v["hausman"]["stat"] for v in (a,b))
    ds["hausman"]=abs(h-j) if h is not None and j is not None else None
    a["permutation_deltas"]=ds
    save("orthogonal",a)

def iv():
    d=frame("iv")
    ols=IV2SLS(d.y,d[["const","x"]],None,None).fit(cov_type="robust")
    model=IV2SLS(d.y,d[["const"]],d[["x"]],d[["z"]])
    fit=model.fit(cov_type="robust")
    # Unadjusted single-instrument first-stage statistic has the F reference law.
    fst=model.fit(cov_type="unadjusted").first_stage.diagnostics.loc["x"]
    wu=fit.wu_hausman()
    save("iv",dict(ols=float(ols.params["x"]),iv=float(fit.params["x"]),
        ols_se=float(ols.std_errors["x"]),iv_se=float(fit.std_errors["x"]),
        first_stage_f=float(fst["f.stat"]),first_stage_dist=str(fst["f.dist"]),
        first_stage_partial_r2=float(fst["partial.rsquared"]),wu_hausman_p=float(wu.pval)))

def report():
    a,b,c=map(read,("correlated","iv","orthogonal"))
    pa=a["hausman"]["p"];pc=c["hausman"]["p"]
    checks=dict(fe_recovery=bool(np.max(abs(np.asarray(a["fe"])-BETA))<=.06),
        correlated_re_bias=abs(a["re"][0]-2.5)>=.25,
        correlated_hausman=pa is not None and pa<1e-4,
        iv_recovery=abs(b["iv"]-IV_BETA)<=.08 and abs(b["ols"]-IV_BETA)>=.35 and b["first_stage_f"]>=50,
        null_coefficients=max(abs(c["fe"][0]-2.5),abs(c["re"][0]-2.5))<=.06,
        null_efficiency=c["re_se"][0]<c["fe_se"][0],
        null_hausman=pc is not None and pc>.05,
        permutation=all(x is not None and x<=1e-10 for x in c["permutation_deltas"].values()))
    save("validation",dict(checks=checks,correlated=a,iv=b,orthogonal=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("scenario","method","coefficient","estimate","standard_error","true"))
        for name,r in (("correlated",a),("orthogonal",c)):
            for method in ("fe","re"):
                for i,k in enumerate(("x1","x2")):w.writerow((name,method,k,r[method][i],r[method+"_se"][i],BETA[i]))
        for m in ("ols","iv"):w.writerow(("endogeneity",m,"x",b[m],b[m+"_se"],IV_BETA))

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    r=read("validation")
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for ax,k in zip(axs,("correlated","orthogonal")):
        v=r[k]
        for j,m in enumerate(("fe","re")):
            ax.errorbar(np.arange(2)+(j-.5)*.18,v[m],yerr=1.96*np.asarray(v[m+"_se"]),fmt="o",capsize=4,label=m.upper())
        ax.scatter(range(2),BETA,marker="_",s=150,c="black",label="True slope")
        ax.set(xticks=[0,1],xticklabels=["x₁","x₂"],title=k.capitalize(),ylabel="Coefficient")
    axs[-1].legend();finish(fig,"panel")
    v=r["iv"]
    fig,ax=plt.subplots(figsize=(7,4),layout="constrained")
    ax.errorbar([0,1],[v["ols"],v["iv"]],yerr=1.96*np.array([v["ols_se"],v["iv_se"]]),fmt="o",capsize=5)
    ax.axhline(IV_BETA,ls="--",c="black",label="True slope")
    ax.set(xticks=[0,1],xticklabels=["Naive OLS","IV2SLS"],ylabel="Treatment coefficient");ax.legend()
    finish(fig,"iv")
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for ax,k in zip(axs,("correlated","orthogonal")):
        d=frame(k);g=d.groupby(level=0).mean()
        ax.scatter(g.x1,g.y-BETA[0]*g.x1-BETA[1]*g.x2,s=12,alpha=.6)
        ax.set(xlabel="Entity mean x₁",ylabel="Entity mean structural residual",title=k.capitalize())
    finish(fig,"inputs")

if __name__=="__main__":
    {f.__name__:f for f in (stage,correlated,iv,orthogonal,report,render)}[sys.argv[1]]()
