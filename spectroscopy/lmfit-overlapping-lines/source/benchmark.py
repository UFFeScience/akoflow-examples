"""Fit overlapping synthetic spectroscopy peaks and evaluate model uncertainty."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from lmfit import conf_interval
from lmfit.models import GaussianModel, LinearModel, LorentzianModel, VoigtModel
from scipy.special import voigt_profile

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
CENTERS=(6.,9.2,13.5)
AMPLITUDES=(13.,10.,8.)
SIGMAS=(.63,.77,.57)
GAMMAS=(.49,.33,.58)
NOISE=.05
TYPES={"Voigt":VoigtModel,"Gaussian":GaussianModel,"Lorentzian":LorentzianModel}
SOLVERS=("leastsq","least_squares","nelder","powell")


def save(k,obj):
    (OUT/(k+".json")).write_text(json.dumps(obj,indent=2,allow_nan=False))


def read(k):
    return json.loads((OUT/(k+".json")).read_text())


def stage():
    rng=np.random.default_rng(42)
    x=np.linspace(0,20,400)
    base=.25+.025*x
    peaks=sum(a*voigt_profile(x-c,s,g) for c,a,s,g in zip(CENTERS,AMPLITUDES,SIGMAS,GAMMAS))
    pd.DataFrame(dict(x=x,signal=base+peaks+rng.normal(0,NOISE,len(x)),
                     noiseless=base+peaks,null=base+rng.normal(0,NOISE,len(x))
                     )).to_csv(OUT/"spectra.csv",index=False)
    save("truth",dict(centers=CENTERS,integrated_amplitudes=AMPLITUDES,
         sigmas=SIGMAS,gammas=GAMMAS,noise_sd=NOISE,baseline_intercept=.25,baseline_slope=.025))


def fit(d,name,method="leastsq",null=False,peaks=True):
    model=LinearModel(prefix="bg_")
    if peaks:
        for j in range(1 if null else 3):
            model+=TYPES[name](prefix=f"p{j}_")
    params=model.make_params(bg_intercept=.18,bg_slope=.03)
    if peaks:
        for j in range(1 if null else 3):
            key=f"p{j}_"
            center=10. if null else [5.8,9.4,13.3][j]
            params[key+"center"].set(value=center,min=center-1.,max=center+1.)
            params[key+"amplitude"].set(value=.08 if null else [11.,8.,9.][j],min=0,max=30.)
            params[key+"sigma"].set(value=.68,min=.2,max=2.0)
            if name=="Voigt":
                params[key+"gamma"].set(expr="",value=.48,min=.18,max=1.5)
    return model.fit(d["null" if null else "signal"].to_numpy(),params,x=d.x.to_numpy(),
           weights=np.full(len(d),1/NOISE),method=method,max_nfev=25000)


def stats(r):
    return dict(aic=float(r.aic),bic=float(r.bic),redchi=float(r.redchi),nfev=int(r.nfev),
                success=bool(r.success))


def select(d):
    rows={}
    for k in TYPES:
        r=fit(d,k); rows[k]=stats(r)
        if k=="Voigt":
            comp=r.eval_components(x=d.x.to_numpy())
            pd.DataFrame(dict(x=d.x,y=d.signal,total=r.best_fit,normalized_residual=r.residual,
                              **comp)).to_csv(OUT/"fit.csv",index=False)
    save("models",rows)


def solver(d):
    rows={}
    for key in SOLVERS:
        r=fit(d,"Voigt",key)
        centers=[r.params[f"p{i}_center"].value for i in range(3)]
        amplitudes=[r.params[f"p{i}_amplitude"].value for i in range(3)]
        rows[key]=dict(stats(r),centers=centers,amplitudes=amplitudes,
            sigmas=[r.params[f"p{i}_sigma"].value for i in range(3)],
            gammas=[r.params[f"p{i}_gamma"].value for i in range(3)],
            center_abs_max=float(np.max(abs(np.asarray(centers)-CENTERS))),
            amp_rel_max=float(np.max(abs(np.asarray(amplitudes)/AMPLITUDES-1))))
    save("solvers",rows)


def uncertainty(d):
    r=fit(d,"Voigt")
    names=[f"p{i}_center" for i in range(3)]
    intervals=conf_interval(r,r,p_names=names,sigmas=[1,2],maxiter=180)
    rows=[]
    for i,k in enumerate(names):
        vals=[float(v) if np.isfinite(v) else None for _,v in intervals[k]]
        assert len(vals)==5
        rows.append(dict(peak=i+1,truth=CENTERS[i],estimate=vals[2],se=float(r.params[k].stderr),
                         lower2=vals[0],lower1=vals[1],upper1=vals[3],upper2=vals[4]))
    l=fit(d,"Voigt",null=True,peaks=False)
    p=fit(d,"Voigt",null=True)
    pd.DataFrame(dict(x=d.x,y=d["null"],linear=l.best_fit,extra_peak=p.best_fit)).to_csv(OUT/"null.csv",index=False)
    pd.DataFrame(rows).to_csv(OUT/"intervals.csv",index=False)
    save("uncertainty",dict(intervals=rows,null_linear=stats(l),null_spurious=stats(p)))


def report():
    a,b,c=[read(s) for s in ("models","solvers","uncertainty")]
    v=a["Voigt"]; null=c["null_linear"]
    checks=dict(model_selection=all(a[m][x]-v[x]>=10 for m in ("Gaussian","Lorentzian") for x in ("aic","bic")),
      voigt_noise=.85<=v["redchi"]<=1.15,
      solver_recovery=all(b[k]["center_abs_max"]<=.05 and b[k]["amp_rel_max"]<=.05 for k in SOLVERS[:2]),
      solver_convergence=all(x["success"] for x in b.values()),
      profile_coverage=all(x["lower2"] is not None and x["upper2"] is not None and
                           x["lower2"]<=x["truth"]<=x["upper2"] for x in c["intervals"]),
      null_aic=null["aic"]<c["null_spurious"]["aic"] and .85<=null["redchi"]<=1.15)
    save("validation",dict(checks=checks,models=a,solvers=b,uncertainty=c))


def render():
    d=pd.read_csv(OUT/"fit.csv")
    fig,ax=plt.subplots(2,1,figsize=(9,6),sharex=True,layout="constrained")
    ax[0].scatter(d.x,d.y,s=5,alpha=.6,label="Synthetic observations")
    ax[0].plot(d.x,d.total,label="Composite fit",color="black")
    for k in ("p0_","p1_","p2_"): ax[0].plot(d.x,d[k],ls="--",label=k[:2].upper())
    ax[0].set(ylabel="Intensity");ax[0].legend(ncols=3)
    ax[1].axhline(0,color="black",lw=.8);ax[1].plot(d.x,d.normalized_residual,lw=.6)
    ax[1].set(xlabel="Spectral coordinate",ylabel="Residual / noise SD")
    fig.savefig(OUT/"fit.png",dpi=150);plt.close(fig)
    a,b,c=[read(s) for s in ("models","solvers","uncertainty")]
    fig,ax=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    t=np.arange(3)
    for j,stat in enumerate(("aic","bic")):
        ax[0].bar(t+.34*j,[v[stat]-a["Voigt"][stat] for v in a.values()],width=.32,label=stat.upper())
    ax[0].set(xticks=t+.17,xticklabels=list(a),ylabel="Difference from Voigt");ax[0].legend()
    ax[1].bar(list(b),[z["nfev"] for z in b.values()])
    ax[1].set(yscale="log",ylabel="Function evaluations",title="Solver effort")
    fig.savefig(OUT/"models-and-solvers.png",dpi=150);plt.close(fig)
    fig,ax=plt.subplots(1,2,figsize=(11,4),layout="constrained")
    for r in c["intervals"]:
        if r["lower2"] is not None and r["upper2"] is not None:
            ax[0].plot([r["lower2"]-r["truth"],r["upper2"]-r["truth"]],[r["peak"]]*2,color="#3868a5")
        ax[0].errorbar(r["estimate"]-r["truth"],r["peak"]+.13,xerr=2*r["se"],fmt=".",
                       color="#d48b2a")
    ax[0].axvline(0,color="gray",ls="--")
    ax[0].set(xlabel="Center estimate minus truth",ylabel="Peak",yticks=[1,2,3],
              title="Profile (blue) vs covariance (orange)")
    z=pd.read_csv(OUT/"null.csv")
    ax[1].scatter(z.x,z.y,s=5,alpha=.5);ax[1].plot(z.x,z.linear,label="Linear")
    ax[1].plot(z.x,z.extra_peak,ls="--",label="With extra peak")
    ax[1].set(xlabel="Spectral coordinate",ylabel="Intensity",title="No-peak control");ax[1].legend()
    fig.savefig(OUT/"uncertainty.png",dpi=150)


step=sys.argv[1]
if step in ("select","solver","uncertainty"):
    {"select":select,"solver":solver,"uncertainty":uncertainty}[step](pd.read_csv(OUT/"spectra.csv"))
else:
    {"stage":stage,"report":report,"render":render}[step]()
