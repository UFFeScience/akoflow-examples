"""Offline change-point benchmark on controlled synthetic signals."""
import csv
import json
import sys
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import ruptures as rpt
from ruptures.metrics import hausdorff, precision_recall, randindex

out=Path("outputs");out.mkdir(exist_ok=True)
truth=[200,450,700,850,1000]
sigmas=(.2,.5,1.)
pens=(1,3,10,30,100)
cost_pens={"l2":30.,"l1":30.,"rbf":10.}


def save(n,d):
    (out/f"{n}.json").write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")


def read(n):
    return json.loads((out/f"{n}.json").read_text())


def fig(f,n):
    f.savefig(out/f"{n}.png",dpi=145)
    plt.close(f)


def stage():
    levels=np.array([[0,0,0],[2.8,-1.,.7],[-.5,1.7,1.6],[1.6,2.,-.8],[-1.5,-.4,1.2]])
    clean=np.repeat(levels,np.diff([0,*truth]),axis=0)
    noise=np.random.default_rng(2026).normal(size=clean.shape)
    null=np.random.default_rng(2027).normal(size=clean.shape)
    signals=np.array([clean+s*noise for s in sigmas])
    np.savez_compressed(out/"signals.npz",signals=signals,clean=clean,null=null)
    save("reference",dict(breakpoints=truth,signal_seed=2026,null_seed=2027,noise_sd=sigmas,means=levels.tolist(),penalties=pens))
    f,axes=plt.subplots(3,1,sharex=True,figsize=(9,5.2),layout="constrained")
    for i,ax in enumerate(axes):
        ax.plot(signals[1,:,i],lw=.55,label="Noisy input")
        ax.plot(clean[:,i],c="black",lw=1.15,label="Injected mean")
        ax.set_ylabel(f"Channel {i+1}")
    axes[0].legend();axes[-1].set_xlabel("Sample")
    fig(f,"inputs")


def score(b):
    b=list(map(int,b))
    if len(b)>1:
        precision,recall=precision_recall(truth,b,margin=10)
        h=float(hausdorff(truth,b))
    else:
        precision=recall=0.
        h=None
    return dict(breakpoints=b,count=len(b)-1,hausdorff=h,rand=float(randindex(truth,b)),
        f1=float(2*precision*recall/(precision+recall)) if precision+recall else 0.)


def exact(d,cost):
    sig=d["signals"][1]
    k=dict(model=cost,min_size=20,jump=5)
    b1=rpt.Dynp(**k).fit(sig).predict(n_bkps=4)
    b2=rpt.Pelt(**k).fit(sig).predict(pen=cost_pens[cost])
    save(f"exact-{cost}",dict(penalty=cost_pens[cost],Dynp=score(b1),Pelt=score(b2)))


def approx(d):
    rows={}
    for i,sigma in enumerate(sigmas):
        x=d["signals"][i]
        args=dict(model="l2",min_size=20,jump=5)
        models={"Binseg":rpt.Binseg(**args),"BottomUp":rpt.BottomUp(**args),"Window":rpt.Window(width=80,**args)}
        rows[str(sigma)]={key:score(model.fit(x).predict(n_bkps=4)) for key,model in models.items()}
    save("approx",rows)


def penalty(d):
    rows={}
    for n,x in (("changes",d["signals"][1]),("null",d["null"])):
        model=rpt.Pelt(model="l2",min_size=20,jump=5).fit(x)
        rows[n]={str(p):list(map(int,model.predict(pen=p))) for p in pens}
    save("penalty",rows)


def report(d):
    x={c:read(f"exact-{c}") for c in ("l2","l1","rbf")}
    a=read("approx");p=read("penalty")
    def valid(d,exact=False):
        return d["count"]==4 and d["hausdorff"] is not None and d["hausdorff"]<=10 and d["rand"]>=.95 and (not exact or d["f1"]==1)
    means={n:float(np.mean([x["hausdorff"] for x in r.values() if x["hausdorff"] is not None])) for n,r in a.items()}
    checks=dict(exact_l2=all(valid(x["l2"][n],True) for n in ("Dynp","Pelt")),
        greedy_low_noise=all(valid(a["0.2"][n]) for n in ("Binseg","BottomUp")),
        endpoint_noise=means["0.2"]<=means["1.0"]+5,
        penalty_counts=all(all(len(q)>=len(r) for q,r in zip(list(z.values()),list(z.values())[1:])) for z in p.values()),
        null_at_30=len(p["null"]["30"])==1)
    save("validation",checks)
    save("results",dict(exact=x,approximate=a,penalty=p,mean_hausdorff=means))
    with (out/"benchmark.csv").open("w",newline="") as s:
        w=csv.writer(s);w.writerow(["group","setting","method","count","hausdorff","rand","f1"])
        for group,data in (("exact",x),("approximate",a)):
            for setting,rows in data.items():
                for method,row in rows.items():
                    if isinstance(row,dict):
                        w.writerow([group,setting,method,*[row[key] for key in ("count","hausdorff","rand","f1")]])
    f,axes=plt.subplots(3,1,sharex=True,figsize=(9,5.1),layout="constrained")
    y=d["signals"][1,:,0]
    for ax,(c,z) in zip(axes,x.items()):
        ax.plot(y,c=".55",lw=.55)
        for i,r in enumerate(truth[:-1]):ax.axvline(r,c="black",ls=":",label="Truth" if i==0 else None)
        for method,color,style in (("Dynp","tab:blue","--"),("Pelt","tab:orange","-.")):
            for i,r in enumerate(z[method]["breakpoints"][:-1]):ax.axvline(r,c=color,ls=style,label=method if i==0 else None)
        ax.set_ylabel(c);ax.legend(ncols=3,loc="upper right")
    axes[-1].set_xlabel("Sample, first channel shown")
    fig(f,"exact")
    f,axes=plt.subplots(1,2,figsize=(9,3.6),layout="constrained")
    for method in a["0.2"]:
        axes[0].plot(sigmas,[a[str(s)][method]["hausdorff"] for s in sigmas],"o-",label=method)
        axes[1].plot(sigmas,[a[str(s)][method]["rand"] for s in sigmas],"o-",label=method)
    axes[0].set(xlabel="Noise standard deviation",ylabel="Hausdorff distance (samples)")
    axes[1].set(xlabel="Noise standard deviation",ylabel="Rand index");axes[1].legend()
    fig(f,"noise")
    f,ax=plt.subplots(figsize=(7,3.8),layout="constrained")
    for n,z in p.items():ax.plot(pens,[len(q)-1 for q in z.values()],"o-",label=n)
    ax.set(xscale="log",xlabel="PELT L2 penalty",ylabel="Detected interior breakpoints");ax.legend()
    fig(f,"penalty")


mode=sys.argv[1]
if mode=="stage":stage()
else:
    with np.load(out/"signals.npz") as d:
        if mode=="exact":exact(d,sys.argv[2])
        elif mode=="approx":approx(d)
        elif mode=="penalty":penalty(d)
        elif mode=="report":report(d)
        else:raise ValueError(mode)
