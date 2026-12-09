"""Controlled inverse Laplace benchmarks with the NILT Python API."""
import csv
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
METHODS=("Stehfest","Talbot","DeHoog")
CASES=("diffusion","oscillation","delayed")
SETTINGS={"Stehfest":("N",10,20),"Talbot":("N",12,64),"DeHoog":("M",8,60)}

def emit(n,v):
    (OUT/n).write_text(json.dumps(v,indent=2,allow_nan=False)+"\n")

def exact(case,t):
    return {"diffusion":lambda:1/np.sqrt(np.pi*t),"oscillation":lambda:np.cos(2*t),
            "delayed":lambda:np.where(t<2,0.,np.where(t>2,1.,.5)),
            "zero":lambda:np.zeros_like(t),"unit":lambda:np.ones_like(t)}[case]()

def model(case):
    return {"diffusion":lambda s:1/np.sqrt(s),"oscillation":lambda s:s/(s*s+4),
            "delayed":lambda s:np.exp(-2*s)/s,"zero":lambda s:np.zeros_like(s),
            "unit":lambda s:1/s}[case]

def fit(case,t,method,order_name="default"):
    import nilt
    key,lo,hi=SETTINGS[method]
    algo=getattr(nilt,method)()
    if order_name!="default":setattr(algo,key,lo if order_name=="low" else hi)
    started=perf_counter()
    try:
        with np.errstate(all="ignore"):
            y=np.asarray(nilt.invert(model(case),t,method=algo),dtype=float)
        issue=""
    except (ArithmeticError,RuntimeError,ValueError) as exc:
        y=np.full_like(t,np.nan)
        issue=f"{type(exc).__name__}: {exc}"
    return y,perf_counter()-started,getattr(algo,key),issue

def stage():
    t=np.linspace(.05,20,100)
    np.savez_compressed(OUT/"grid.npz",t=t,dense=np.linspace(.05,20,1000),
                        **{c:exact(c,t) for c in CASES})

def baseline():
    d=np.load(OUT/"grid.npz");t=d["t"]
    with (OUT/"profiles.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("case","method","time","exact","estimate","issue"))
        for c in CASES:
            for m in METHODS:
                y,_,_,issue=fit(c,t,m)
                w.writerows((c,m,x,z,q,issue) for x,z,q in zip(t,d[c],y))

def sweep():
    d=np.load(OUT/"grid.npz");t=d["dense"]
    with (OUT/"sweep.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("case","method","setting","order","seconds_per_1000","nonfinite","rmse","max_absolute_error","issue"))
        for c in CASES[:2]:
            for m in METHODS:
                for o in ("low","default","high"):
                    y,elapsed,order,issue=fit(c,t,m,o)
                    err=y-exact(c,t)
                    finite=np.isfinite(err)
                    rmse=float(np.sqrt(np.mean(err**2))) if finite.all() else ""
                    mx=float(np.max(np.abs(err))) if finite.all() else ""
                    w.writerow((c,m,o,order,elapsed,int((~finite).sum()),rmse,mx,issue))

def null():
    t=np.load(OUT/"grid.npz")["t"]
    results={}
    for m in METHODS:
        results[m]={}
        for c in ("zero","unit"):
            y,_,_,issue=fit(c,t,m)
            e=np.abs(y-exact(c,t))
            results[m][c]=dict(max_error=float(e.max()) if np.isfinite(e).all() else None,
                               nonfinite=int((~np.isfinite(e)).sum()),issue=issue)
    emit("null.json",results)

def rows(n):
    with (OUT/n).open() as f:return list(csv.DictReader(f))

def report():
    p=rows("profiles.csv");s=rows("sweep.csv");z=json.loads((OUT/"null.json").read_text())
    def baseline_error(c,m,pred=lambda _:True,relative=False):
        e=np.array([abs(float(r["estimate"])-float(r["exact"]))/(abs(float(r["exact"])) if relative else 1)
               for r in p if r["case"]==c and r["method"]==m and pred(float(r["time"]))])
        return float(e.max()) if np.isfinite(e).all() else None
    diff={m:baseline_error("diffusion",m,relative=True) for m in METHODS}
    osc={m:baseline_error("oscillation",m,lambda t:t<=10) for m in METHODS}
    step={m:baseline_error("delayed",m,lambda t:abs(t-2)>=.25) for m in METHODS}
    lut={(r["method"],r["setting"]):float(r["rmse"]) if r["rmse"] else None
          for r in s if r["case"]=="oscillation"}
    checks=dict(diffusion=all(v is not None and v<=1e-4 for v in diff.values()),
        oscillation=all(osc[m] is not None and osc[m]<=1e-4 for m in METHODS[1:])
            and osc["Stehfest"] is not None and osc["Stehfest"]>=10*(osc["DeHoog"] or 0),
        delayed=step["DeHoog"] is not None and step["DeHoog"]<=.01 and
            step["Stehfest"] is not None and step["DeHoog"]<step["Stehfest"],
        sweep=all(None not in (lut[m,"low"],lut[m,"default"]) and lut[m,"default"]<lut[m,"low"]
                  for m in METHODS[1:]),
        null=all(z[m][c]["max_error"] is not None and z[m][c]["max_error"]<=tol
                 for m in METHODS for c,tol in (("zero",1e-12),("unit",1e-6))))
    emit("validation.json",dict(checks=checks,diffusion_relative=diff,oscillation_abs=osc,
                               delayed_abs_away_from_jump=step,null=z,nonfinite_sweep_count=sum(int(r["nonfinite"]) for r in s)))

def render():
    import matplotlib.pyplot as plt
    p=rows("profiles.csv");s=rows("sweep.csv")
    fig,axes=plt.subplots(1,3,figsize=(12,4),layout="constrained")
    for a,c in zip(axes,CASES):
        r=[r for r in p if r["case"]==c and r["method"]==METHODS[0]]
        t=np.array([float(x["time"]) for x in r]);e=np.array([float(x["exact"]) for x in r])
        a.plot(t,e,"k",lw=2,label="Exact")
        for m in METHODS:
            y=np.array([float(x["estimate"]) for x in p if x["case"]==c and x["method"]==m])
            a.plot(t,np.where(np.abs(y)<50,y,np.nan),label=m)
        a.set(title=c.capitalize(),xlabel="Time")
        if c=="delayed":a.set(xlim=(0,8),ylim=(-.4,1.6))
    axes[0].legend();fig.savefig(OUT/"inversions.png",dpi=145);plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(12,4),layout="constrained")
    for a,c in zip(axes,CASES):
        for m in METHODS:
            r=[r for r in p if r["case"]==c and r["method"]==m]
            t=[float(x["time"]) for x in r]
            e=[max(abs(float(x["estimate"])-float(x["exact"])),1e-16) for x in r]
            a.semilogy(t,e,label=m)
        a.set(title=c.capitalize(),xlabel="Time",ylabel="Absolute error")
    axes[0].legend();fig.savefig(OUT/"errors.png",dpi=145);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(9,4.5),layout="constrained")
    for a,c in zip(axes,CASES[:2]):
        for m in METHODS:
            r=[r for r in s if r["case"]==c and r["method"]==m and r["rmse"]]
            a.loglog([float(x["seconds_per_1000"])*1000 for x in r],
                     [max(float(x["rmse"]),1e-16) for x in r],"o-",label=m)
            for x in r:a.annotate(x["order"],(float(x["seconds_per_1000"])*1000,max(float(x["rmse"]),1e-16)),
                                  xytext=(3,4),textcoords="offset points",fontsize=7)
        a.set(title=c.capitalize(),xlabel="Milliseconds per 1,000 points",ylabel="RMSE")
    axes[0].legend();fig.savefig(OUT/"cost.png",dpi=145)

if __name__=="__main__":globals()[sys.argv[1]]()
