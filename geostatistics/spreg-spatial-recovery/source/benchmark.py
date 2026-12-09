"""Assess spatial regression on known synthetic lattice processes."""
import csv
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from libpysal.weights import lat2W
from scipy.sparse import eye
from scipy.sparse.linalg import spsolve
from spreg import GM_Lag, ML_Error, ML_Lag, OLS

OUT=Path("outputs");OUT.mkdir(exist_ok=True)
SIDE=20
BETA=np.array([1.,2.,-1.5])
SPATIAL=.6
SEED=20260192
CASES=("lag","error","null")


def write(k,x):
    (OUT/(k+".json")).write_text(json.dumps(x,indent=2,allow_nan=False))


def read(k):
    return json.loads((OUT/(k+".json")).read_text())


def weights():
    w=lat2W(SIDE,SIDE,rook=False)
    w.transform="r"
    return w


def stage():
    rng=np.random.default_rng(SEED)
    w=weights()
    n=w.n
    x=rng.normal(size=(n,2))
    pred=BETA[0]+x@BETA[1:]
    e=rng.normal(size=(3,n))
    multiplier=eye(n,format="csr")-SPATIAL*w.sparse
    lag=spsolve(multiplier,pred+e[0])
    error=pred+spsolve(multiplier,e[1])
    null=pred+e[2]
    np.savez_compressed(OUT/"lattice.npz",x=x,lag=lag,error=error,null=null)
    write("manifest",dict(side=SIDE,seed=SEED,beta=BETA.tolist(),rho=SPATIAL,
                          lambda_error=SPATIAL,neighbors="Queen",weights="row-standardized"))


def moran(u,w):
    q=np.asarray(u).ravel()
    q=q-q.mean()
    return float(w.n/w.s0*(q@(w.sparse@q))/(q@q))


def model_stats(m,w,case):
    betas=np.asarray(m.betas).ravel()
    u=m.e_filtered if case=="ML_Error" else m.u
    return dict(beta=betas[:3].tolist(),standard_error=np.asarray(m.std_err).ravel().tolist(),
        spatial=float(betas[-1]) if len(betas)==4 else None,
        log_likelihood=float(m.logll) if hasattr(m,"logll") else None,
        innovation_moran=moran(u,w),
        beta_max_error=float(np.max(abs(betas[:3]-BETA))))


def branch(case):
    a=np.load(OUT/"lattice.npz");x=a["x"];y=a[case][:,None]
    w=weights()
    ols=OLS(y,x,w=w,spat_diag=True,moran=True)
    candidates={"OLS":ols}
    if case in ("lag","null"):
        candidates["ML_Lag"]=ML_Lag(y,x,w,method="full",spat_diag=False,spat_impacts=None)
    if case=="lag":
        candidates["GM_Lag"]=GM_Lag(y,x,w=w,w_lags=2,spat_diag=False,spat_impacts=None)
    if case in ("error","null"):
        candidates["ML_Error"]=ML_Error(y,x,w,method="full")
    diagnostics={k:dict(stat=float(getattr(ols,k)[0]),p=float(getattr(ols,k)[1]))
                 for k in ("lm_lag","lm_error","rlm_lag","rlm_error")}
    result={k:model_stats(m,w,k) for k,m in candidates.items()}
    write(case,dict(fits=result,diagnostics=diagnostics))
    np.savez_compressed(OUT/(case+"-residuals.npz"),
          **{name:(m.e_filtered if name=="ML_Error" else m.u).reshape(SIDE,SIDE)
             for name,m in candidates.items()})


def report():
    a,b,c=[read(k) for k in CASES]
    lag=a["fits"];err=b["fits"];null=c["fits"]
    la,lb=(a["diagnostics"][k] for k in ("rlm_lag","rlm_error"))
    ea,eb=(b["diagnostics"][k] for k in ("rlm_error","rlm_lag"))
    delta=max(np.max(abs(np.array(null[k]["beta"])-null["OLS"]["beta"])) for k in ("ML_Lag","ML_Error"))
    checks=dict(lag_recovery=all(.50<=lag[k]["spatial"]<=.70 and lag[k]["beta_max_error"]<=.2
                                  for k in ("ML_Lag","GM_Lag")),
        lag_likelihood=lag["ML_Lag"]["log_likelihood"]-lag["OLS"]["log_likelihood"]>20,
        lag_diagnostic=la["stat"]>lb["stat"] and la["p"]<.01,
        error_recovery=.50<=err["ML_Error"]["spatial"]<=.70 and err["ML_Error"]["beta_max_error"]<=.2,
        error_likelihood=err["ML_Error"]["log_likelihood"]-err["OLS"]["log_likelihood"]>20,
        error_diagnostic=ea["stat"]>eb["stat"] and ea["p"]<.01,
        null_specificity=all(abs(null[k]["spatial"])<.15 for k in ("ML_Lag","ML_Error"))
            and all(c["diagnostics"][k]["p"]>.01 for k in ("lm_lag","lm_error")) and delta<.05)
    write("validation",dict(checks={k:bool(v) for k,v in checks.items()},
                           lag=a,error=b,null=c,null_beta_difference=float(delta)))
    with (OUT/"summary.csv").open("w",newline="") as f:
        q=csv.writer(f);q.writerow(["process","model","intercept","beta1","beta2","spatial","log_likelihood","innovation_moran"])
        for case,stats in zip(CASES,(a,b,c)):
            for model,v in stats["fits"].items():
                q.writerow([case,model,*v["beta"],v["spatial"],v["log_likelihood"],v["innovation_moran"]])


def render():
    data=np.load(OUT/"lattice.npz")
    fig,ax=plt.subplots(1,3,figsize=(10,4),layout="constrained")
    mm=max(np.max(abs(data[k])) for k in CASES)
    for axis,k in zip(ax,CASES):
        im=axis.imshow(data[k].reshape(SIDE,SIDE),cmap="RdBu_r",vmin=-mm,vmax=mm)
        axis.set(title=k.capitalize(),xlabel="Column",ylabel="Row")
    fig.colorbar(im,ax=ax,shrink=.72,label="Response")
    fig.savefig(OUT/"lattice.png",dpi=150);plt.close(fig)
    allstats=[read(k) for k in CASES]
    fig,axes=plt.subplots(1,3,figsize=(12,3.8),layout="constrained")
    for a,case,z in zip(axes,CASES,allstats):
        fs=z["fits"];xx=np.arange(3)
        for j,(key,v) in enumerate(fs.items()):
            a.errorbar(xx+.08*j,v["beta"],yerr=1.96*np.array(v["standard_error"][:3]),
                       fmt="o",label=key,capsize=2)
        a.scatter(xx,BETA,marker="x",color="black",label="truth")
        a.set(xticks=xx,xticklabels=["Intercept","β1","β2"],title=case.capitalize())
    axes[0].legend(fontsize=7)
    fig.savefig(OUT/"recovery.png",dpi=150);plt.close(fig)
    fig,axes=plt.subplots(2,3,figsize=(11,6.5),layout="constrained")
    for j,(k,r) in enumerate(zip(CASES,allstats)):
        zz=np.load(OUT/(k+"-residuals.npz"));model="ML_Error" if k=="error" else "ML_Lag"
        axes[0,j].imshow(zz["OLS"],cmap="RdBu_r")
        axes[0,j].set(title=f"{k}: OLS residuals");axes[0,j].axis("off")
        axes[1,j].imshow(zz[model],cmap="RdBu_r")
        axes[1,j].set(title=f"{model}: innovations");axes[1,j].axis("off")
    fig.savefig(OUT/"residuals.png",dpi=150)


step=sys.argv[1]
if step in CASES:
    branch(step)
else:
    {"stage":stage,"report":report,"render":render}[step]()
