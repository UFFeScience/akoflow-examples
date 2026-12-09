# SPDX-License-Identifier: GPL-3.0-only
"""Controlled bias, lag and baseline diagnostics for synthetic streamflow."""
from pathlib import Path
import csv
import json
import sys
import hydroeval as he
import matplotlib.pyplot as plt
import numpy as np

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
BIASES=(.8,.9,1.,1.1,1.2)
LAGS=(0,1,2,3,5,7)
TRANSFORMS=(None,"sqrt","inv")

def save(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False))

def read(name):
    return json.loads((OUT/f"{name}.json").read_text())

def stage():
    rng=np.random.default_rng(42)
    t=np.arange(1826)
    wet=(1+np.cos(2*np.pi*(t-50)/365.25))/2
    rain=(rng.random(t.size)<.04+.16*wet)*rng.gamma(1.5,24,t.size)
    storm=np.convolve(rain,np.exp(-np.arange(16)/2.8))[:t.size]
    obs=8+38*wet**2+storm
    np.savez_compressed(OUT/"flow.npz",obs=obs,day=t)
    save("manifest",dict(days=t.size,units="m³/s",synthetic=True,seed=42,bias_factors=BIASES,lags_days=LAGS))

def obs():
    with np.load(OUT/"flow.npz") as f:
        return f["obs"]

def score(sim,y,transform=None,*,constant=False):
    def evaluate(fn):
        return he.evaluator(fn,sim,y,transform=transform).reshape(-1)
    out=dict(nse=float(evaluate(he.nse)[0]),rmse=float(evaluate(he.rmse)[0]),
        pbias=float(evaluate(he.pbias)[0]))
    if not constant:
        k,r,a,b=evaluate(he.kge)
        kp,rp,g,bp=evaluate(he.kgeprime)
        out.update(kge=float(k),kgeprime=float(kp),r=float(r),alpha=float(a),beta=float(b),
            rprime=float(rp),gamma=float(g),betaprime=float(bp))
    return out

def bias():
    y=obs()
    save("bias",[dict(factor=b,**score(b*y,y)) for b in BIASES])

def lag():
    y=obs(); offset=max(LAGS)
    save("lag",[dict(days=d,transform=tr or "raw",
        **score(y[offset-d:y.size-d],y[offset:],tr)) for tr in TRANSFORMS for d in LAGS])

def baseline():
    y=obs()
    x=y*.9
    m=score(x,y)
    n=score(x*1000,y*1000)
    save("baseline",dict(perfect=score(y,y),constant=score(np.full_like(y,y.mean()),y,constant=True),
        unit_residuals={k:abs(m[k]-n[k]) for k in ("nse","kge","kgeprime","pbias")},
        rmse_ratio=n["rmse"]/m["rmse"]))

def report():
    a,b,c=map(read,("bias","lag","baseline"))
    p=c["perfect"]; raw=[m for m in b if m["transform"]=="raw"]
    checks=dict(perfect=all(abs(p[k]-1)<1e-12 for k in ("nse","kge","kgeprime")) and
        all(abs(p[k])<1e-12 for k in ("rmse","pbias")),
        mean_null=all(abs(c["constant"][k])<1e-12 for k in ("nse","pbias")),
        bias_components=all(abs(m["r"]-1)<1e-12 and abs(m["alpha"]-m["factor"])<1e-12
            and abs(m["beta"]-m["factor"])<1e-12 and abs(m["pbias"]-100*(1-m["factor"]))<1e-10 for m in a),
        lag_monotonic=all(all(x[k]>y[k] for x,y in zip(raw,raw[1:])) for k in ("nse","kge")),
        unit_scale=max(c["unit_residuals"].values())<1e-10 and abs(c["rmse_ratio"]-1000)<1e-10)
    save("validation",dict(checks=checks,bias=a,lag=b,baseline=c))
    for name,rows in (("bias",a),("lag",b)):
        with (OUT/f"{name}.csv").open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def render():
    y=obs();a,b=map(read,("bias","lag"))
    def finish(fig,name):
        fig.savefig(OUT/f"{name}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    fig,axs=plt.subplots(2,1,figsize=(10,6),layout="constrained")
    axs[0].plot(np.arange(y.size),y,lw=.65,c="#20698c")
    axs[0].set(xlabel="Day",ylabel="Flow (m³/s)",title="Five-year synthetic tropical hydrograph")
    t=np.arange(20,125)
    axs[1].plot(t,y[t],label="Reference")
    axs[1].plot(t,1.2*y[t],label="+20% volume")
    axs[1].plot(t,y[t-5],label="5-day delay",ls="--")
    axs[1].set(xlabel="Day",ylabel="Flow (m³/s)",title="Wet-season detail")
    axs[1].legend();finish(fig,"hydrograph")
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for k in ("nse","kge","kgeprime"):
        axs[0].plot(BIASES,[m[k] for m in a],"o-",label=k)
        axs[1].plot(LAGS,[m[k] for m in b if m["transform"]=="raw"],"o-",label=k)
    axs[0].set(xlabel="Flow multiplier",ylabel="Efficiency")
    axs[1].set(xlabel="Delay (days)",ylabel="Efficiency")
    axs[1].legend();finish(fig,"sensitivity")
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for tr in ("raw","sqrt","inv"):
        for ax,k in zip(axs,("nse","kge")):
            ax.plot(LAGS,[m[k] for m in b if m["transform"]==tr],"o-",label=tr)
            ax.set(xlabel="Delay (days)",ylabel=k.upper())
    axs[1].legend();finish(fig,"transforms")

if __name__=="__main__":
    {f.__name__:f for f in (stage,bias,lag,baseline,report,render)}[sys.argv[1]]()
