"""Compare HistFactory profile likelihood and asymptotic CLs on synthetic counts."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pyhf
from scipy.optimize import brentq

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
GRID=np.linspace(0,3,31)
SYSTEMATICS=(.02,.05,.10,.20)

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def spec(signal,bkg,*,unc=None,norm=None,kind="staterror"):
    mods=[]
    if unc is not None:
        mods.append(dict(name="background_stat",type=kind,data=unc))
    if norm is not None:
        mods.append(dict(name="background_norm",type="normsys",data=dict(lo=1-norm,hi=1+norm)))
    return dict(channels=[dict(name="spectrum",samples=[
        dict(name="signal",data=signal,modifiers=[dict(name="mu",type="normfactor",data=None)]),
        dict(name="background",data=bkg,modifiers=mods)])])

def stage():
    s,b=[12.,11.],[50.,52.]
    f=spec(s,b,unc=[3.,7.],kind="shapesys")
    g={str(u):spec([2.,10.,12.,3.],[42.,32.,24.,18.],unc=[3.,3.,2.5,2.],norm=u) for u in SYSTEMATICS}
    save("models",dict(counting=f,observed=[51.,48.],background=b,systematics=g,
        base=spec(s,b),extended=spec(s+[0.],b+[100.])))

def data(model,bins):
    return list(bins)+model.config.auxdata

def background(s):
    return s["channels"][0]["samples"][1]["data"]

def test(x,m,d):
    # At zero, the tested and background-only hypotheses coincide.
    if x==0:
        return 1.,[1.]*5
    obs,expected=pyhf.infer.hypotest(float(x),d,m,test_stat="qtilde",calctype="asymptotics",return_expected_set=True)
    return float(obs),[float(q) for q in expected]

def bound(m,d,expected=False):
    def f(x):
        o,e=test(x,m,d)
        return (e[2] if expected else o)-.05
    return float(brentq(f,.01,7.,xtol=1e-7))

def best(m,d):
    a,z=pyhf.infer.mle.fit(d,m,return_fitted_val=True)
    return float(a[m.config.poi_index]),float(np.asarray(z).item())

def scan():
    x=read("models");m=pyhf.Model(x["counting"],poi_name="mu");d=data(m,x["observed"])
    rows=[]
    for mu in GRID:
        o,e=test(mu,m,d)
        rows.append(dict(mu=float(mu),observed=o,expected=e))
    limit=bound(m,d)
    save("scan",dict(points=rows,observed_limit=limit,expected_limit=bound(m,d,True),
        cls_at_limit=test(limit,m,d)[0],best_fit_mu=best(m,d)[0]))

def systematic():
    out=[]
    for label,s in read("models")["systematics"].items():
        m=pyhf.Model(s,poi_name="mu");d=data(m,background(s));hat,nll=best(m,d)
        q=[]
        for mu in np.unique(np.r_[GRID,hat]):
            _,f=pyhf.infer.mle.fixed_poi_fit(float(mu),d,m,return_fitted_val=True)
            q.append([float(mu),float(np.asarray(f).item())-nll])
        out.append(dict(uncertainty=float(label),expected_limit=bound(m,d,True),
            best_fit_mu=hat,profile=q,minimum=min(z for _,z in q)))
    save("systematic",sorted(out,key=lambda v:v["uncertainty"]))

def controls():
    x=read("models");m=pyhf.Model(x["counting"],poi_name="mu");d=data(m,x["background"])
    vals=[test(mu,m,d) for mu in GRID]
    base=[]
    for k,b in (("base",x["observed"]),("extended",x["observed"]+[100.])):
        t=pyhf.Model(x[k],poi_name="mu"); dd=data(t,b)
        base.append(dict(mu=best(t,dd)[0],cls=test(1.,t,dd)[0]))
    save("controls",dict(asimov_mu=best(m,d)[0],
        max_asimov_difference=max(abs(o-e[2]) for o,e in vals),nuisance_free=base,
        decoupled_delta={k:abs(base[0][k]-base[1][k]) for k in base[0]}))

def report():
    a,b,c=map(read,("scan","systematic","controls"))
    rows=a["points"];limits=[x["expected_limit"] for x in b]
    checks=dict(scan_start=abs(rows[0]["observed"]-1)<=1e-6,
        scan_monotonic=all(x["observed"]>=y["observed"]-1e-10 for x,y in zip(rows,rows[1:])),
        limit_range=all(.5<a[k]<2.5 for k in ("observed_limit","expected_limit")),
        band_order=all(np.all(np.diff(x["expected"])>0) for x in rows[1:]),
        inversion=abs(a["cls_at_limit"]-.05)<=.005,
        uncertainty_monotonic=all(x<y for x,y in zip(limits,limits[1:])),
        profile_minimum=all(abs(v["minimum"])<=1e-6 and
            all(z>=-1e-6 for _,z in v["profile"]) and
            any(mu==v["best_fit_mu"] and abs(z)<=1e-6 for mu,z in v["profile"]) for v in b),
        asimov=abs(c["asimov_mu"])<=1e-4 and c["max_asimov_difference"]<=1e-5,
        decoupled_bin=max(c["decoupled_delta"].values())<=1e-6)
    save("validation",dict(checks=checks,scan=a,systematics=b,controls=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("scenario","observed_limit","expected_limit"))
        w.writerow(("counting",a["observed_limit"],a["expected_limit"]))
        for r in b:w.writerow((f"norm_uncertainty_{r['uncertainty']}",None,r["expected_limit"]))

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    x=read("models")
    fig,ax=plt.subplots(figsize=(7,4),layout="constrained")
    ax.bar([1,2],x["background"],alpha=.55,label="Nominal background")
    ax.bar([1,2],[12.,11.],bottom=x["background"],alpha=.7,label="Signal at μ=1")
    ax.scatter([1,2],x["observed"],c="black",label="Synthetic observed")
    ax.set(xticks=[1,2],xlabel="Counting bin",ylabel="Events");ax.legend();finish(fig,"inputs")
    a=read("scan"); z=np.array([v["expected"] for v in a["points"]])
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    ax.fill_between(GRID,z[:,0],z[:,4],color="gold",label="Expected ±2σ")
    ax.fill_between(GRID,z[:,1],z[:,3],color="limegreen",label="Expected ±1σ")
    ax.plot(GRID,z[:,2],"k--",label="Median expected")
    ax.plot(GRID,[v["observed"] for v in a["points"]],color="#124879",label="Observed")
    ax.axhline(.05,c="gray",ls=":")
    ax.set(xlabel="Signal strength μ",ylabel="CLs",yscale="log",ylim=(.001,1.1))
    ax.legend();finish(fig,"bands")
    b=read("systematic")
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    axs[0].plot([100*r["uncertainty"] for r in b],[r["expected_limit"] for r in b],"o-")
    axs[0].set(xlabel="Background normalization uncertainty (%)",ylabel="Median expected 95% upper limit")
    for r in b:
        mu,z=np.asarray(r["profile"]).T
        axs[1].plot(mu,z,label=f"{100*r['uncertainty']:.0f}%")
    axs[1].set(xlabel="Signal strength μ",ylabel="Profile likelihood statistic")
    axs[1].legend();finish(fig,"systematics")

if __name__=="__main__":
    {f.__name__:f for f in (stage,scan,systematic,controls,report,render)}[sys.argv[1]]()
