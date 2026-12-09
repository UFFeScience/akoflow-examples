"""Recover known additive curves with pyGAM and test negative controls."""
import csv
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
from pygam import LinearGAM,PoissonGAM,s

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
GRID=np.logspace(-3,3,13)
TRAIN=480
N=600

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    a,b,c=(np.random.default_rng(j) for j in (42,43,44))
    x=a.random((N,3));y=np.sin(2*np.pi*x[:,0])+.5*x[:,1]**2-.8*x[:,2]+a.normal(0,.2,N)
    u=b.random((N,2));truth=np.exp(.5+.8*np.sin(np.pi*u[:,0])+.4*u[:,1]);counts=b.poisson(truth)
    m=b.random((N,1));z=np.log1p(4*m[:,0])+b.normal(0,.25,N)
    v=c.random((N,3));null=c.normal(size=N)
    np.savez_compressed(OUT/"data.npz",x=x,y=y,u=u,truth=truth,counts=counts,m=m,z=z,v=v,null=null)
    save("manifest",dict(seeds=[42,43,44],samples=N,train=TRAIN,lambda_grid=GRID.tolist(),gaussian_noise_sd=.2))

def terms(n):
    ans=s(0,n_splines=20)
    for j in range(1,n):ans+=s(j,n_splines=20)
    return ans

def r2(y,p):
    return float(1-np.sum((y-p)**2)/np.sum((y-y.mean())**2))

def gaussian():
    with np.load(OUT/"data.npz") as d:x,y=d["x"],d["y"]
    funcs=(lambda t:np.sin(2*np.pi*t),lambda t:.5*t**2,lambda t:-.8*t)
    default=LinearGAM(terms(3),lam=.6).fit(x[:TRAIN],y[:TRAIN])
    grid=LinearGAM(terms(3)).gridsearch(x[:TRAIN],y[:TRAIN],lam=GRID,progress=False,return_scores=True)
    best=min(grid,key=grid.get)
    curves=[]
    data={}
    h=np.linspace(0,1,240)
    for j,truth in enumerate(funcs):
        xx=np.full((len(h),3),.5);xx[:,j]=h
        pred,ci=best.partial_dependence(term=j,X=xx,width=.95)
        raw=truth(h)
        q=pred.mean()
        pred,ci,raw=pred-q,ci-q,raw-raw.mean()
        curves.append(float(np.sqrt(np.mean((pred-raw)**2))))
        for a,v in (("fit",pred),("low",ci[:,0]),("high",ci[:,1]),("truth",raw)):
            data[f"{a}{j}"]=v
    np.savez_compressed(OUT/"gaussian.npz",h=h,**data)
    scores=[dict(lam=float(g.lam[0][0]),gcv=float(score)) for g,score in grid.items()]
    save("gaussian",dict(r2=r2(y[TRAIN:],best.predict(x[TRAIN:])),
        default_r2=r2(y[TRAIN:],default.predict(x[TRAIN:])),gcv=float(grid[best]),
        weak_penalty_gcv=next(j["gcv"] for j in scores if np.isclose(j["lam"],.001)),
        selected_lambda=float(best.lam[0][0]),partial_rmse=curves,sweep=scores))

def counts():
    with np.load(OUT/"data.npz") as d:u,y,t,m,z=(d[k] for k in ("u","counts","truth","m","z"))
    g=PoissonGAM(terms(2)).fit(u[:TRAIN],y[:TRAIN])
    mu=g.predict(u[TRAIN:])
    p=LinearGAM(s(0,n_splines=20,constraints="monotonic_inc")).fit(m[:TRAIN],z[:TRAIN])
    q=LinearGAM(s(0,n_splines=20)).fit(m[:TRAIN],z[:TRAIN])
    h=np.linspace(0,1,240)[:,None]
    curve=p.predict(h)
    hold=t[TRAIN:]
    np.savez_compressed(OUT/"counts.npz",truth=hold,pred=mu,h=h.ravel(),
        constrained=curve,unconstrained=q.predict(h),mono_truth=np.log1p(4*h.ravel()))
    save("counts",dict(rate_correlation=float(np.corrcoef(hold,mu)[0,1]),
        rate_rmse=float(np.sqrt(np.mean((hold-mu)**2))),minimum_monotonic_delta=float(np.min(np.diff(curve))),
        heldout_deviance=float(g.distribution.deviance(y[TRAIN:],mu,scaled=False).mean())))

def controls():
    with np.load(OUT/"data.npz") as d:x,y,u,v=(d[k] for k in ("v","null","x","y"))
    a=LinearGAM(terms(3),lam=.001).fit(x[:TRAIN],y[:TRAIN])
    b=LinearGAM(terms(3),lam=.001).fit(x[:TRAIN],2*y[:TRAIN])
    z=b.predict(x[TRAIN:])-2*a.predict(x[TRAIN:])
    g=LinearGAM(terms(3)).gridsearch(x[:TRAIN],y[:TRAIN],lam=GRID,progress=False)
    weak=LinearGAM(terms(3),lam=.001).fit(x[:TRAIN],y[:TRAIN])
    save("controls",dict(null_r2=r2(y[TRAIN:],g.predict(x[TRAIN:])),selected_lambda=float(g.lam[0][0]),
        null_edof=float(g.statistics_["edof"]),weak_edof=float(weak.statistics_["edof"]),
        scale_max_error=float(np.max(abs(z))),scale_residual=z.tolist()))

def report():
    a,b,c=map(read,("gaussian","counts","controls"))
    checks=dict(gaussian_r2=a["r2"]>=.85,gcv=a["gcv"]<=a["weak_penalty_gcv"],
        poisson_rate=b["rate_correlation"]>=.90,monotonic=b["minimum_monotonic_delta"]>=-1e-8,
        null=c["null_r2"]<=.05,scale=c["scale_max_error"]<=1e-6)
    save("validation",dict(checks=checks,gaussian=a,counts=b,controls=c))
    rows=(("gaussian","heldout_r2",a["r2"]),("counts","rate_correlation",b["rate_correlation"]),
          ("counts","minimum_monotonic_delta",b["minimum_monotonic_delta"]),
          ("null","heldout_r2",c["null_r2"]),("scaling","residual_max",c["scale_max_error"]))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("branch","metric","value"));w.writerows(rows)

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    fig,axs=plt.subplots(1,3,figsize=(12,4),layout="constrained")
    with np.load(OUT/"gaussian.npz") as d:
        h=d["h"]
        for j,ax in enumerate(axs):
            ax.plot(h,d[f"truth{j}"],ls="--",color="black",label="Known component")
            ax.plot(h,d[f"fit{j}"],label="Estimated smooth")
            ax.fill_between(h,d[f"low{j}"],d[f"high{j}"],alpha=.23,label="Pointwise 95% interval")
            ax.set(xlabel=f"Feature {j}",ylabel="Centred effect")
    axs[0].legend();finish(fig,"gaussian")
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    with np.load(OUT/"counts.npz") as d:
        x,y=d["truth"],d["pred"]
        axs[0].scatter(x,y,s=9,alpha=.55);bounds=[min(x.min(),y.min()),max(x.max(),y.max())]
        axs[0].plot(bounds,bounds,ls=":",color="gray")
        axs[0].set(xlabel="True held-out count rate",ylabel="Predicted count rate")
        for k in ("constrained","unconstrained","mono_truth"):
            axs[1].plot(d["h"],d[k],label=k.replace("_"," "))
        axs[1].set(xlabel="Feature",ylabel="Estimated response");axs[1].legend()
    finish(fig,"counts")
    a,c=map(read,("gaussian","controls"))
    fig,axs=plt.subplots(1,3,figsize=(11,4),layout="constrained")
    axs[0].semilogx([t["lam"] for t in a["sweep"]],[t["gcv"] for t in a["sweep"]],"o-")
    axs[0].set(xlabel="Penalty λ",ylabel="Gaussian GCV")
    axs[1].bar(["Weak penalty","Tuned"],[c["weak_edof"],c["null_edof"]]);axs[1].set_ylabel("Null effective degrees of freedom")
    axs[2].plot(c["scale_residual"],lw=.85);axs[2].set(xlabel="Held-out index",ylabel="Prediction at 2y minus 2 × prediction")
    finish(fig,"controls")

if __name__=="__main__":
    {f.__name__:f for f in (stage,gaussian,counts,controls,report,render)}[sys.argv[1]]()
