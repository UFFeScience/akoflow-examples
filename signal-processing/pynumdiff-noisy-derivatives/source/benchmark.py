"""Compare regularized numerical differentiation against analytical derivatives."""
import csv
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
from pynumdiff.finite_difference import finitediff
from pynumdiff.kalman_smooth import rtsdiff
from pynumdiff.polynomial_fit import savgoldiff
from pynumdiff.total_variation_regularization import iterative_velocity

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
NOISE=(.01,.05,.10,.20)
STEPS=(.01,.02)
METHODS=("finite","savitzky","kalman","tv")

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    rng=np.random.default_rng(42);z={}
    for dt in STEPS:
        t=np.arange(round(4/dt)+1)*dt
        a=2*np.pi*t
        x=np.exp(-.2*t)*np.sin(a)
        dx=np.exp(-.2*t)*(2*np.pi*np.cos(a)-.2*np.sin(a))
        n=rng.normal(size=t.size)
        for k,v in dict(t=t,x=x,dx=dx,noise=n).items():
            z[f"{k}-{dt}"]=v
    t=z["t-0.01"]
    z.update(poly=.5*t**3-1.5*t*t+2*t+1,dpoly=1.5*t*t-3*t+2)
    np.savez_compressed(OUT/"signals.npz",**z)
    save("manifest",dict(seed=42,steps=STEPS,noise_levels=NOISE,paired_noise_within_step=True,
        interior_s=[.2,3.8],savitzky_window_s=.21,kalman_order=2,kalman_log_qr=5,
        tv_iterations=12,tv_gamma=.025))

def scenario(dt,noise):
    with np.load(OUT/"signals.npz") as d:
        t,x,r,z=[d[f"{k}-{dt}"] for k in ("t","x","dx","noise")]
    return t,x,r,x+noise*z

def estimate(y,dt):
    n=max(5,int(round(.21/dt))|1)
    return dict(finite=finitediff(y,dt,order=1)[1],
        savitzky=savgoldiff(y,dt,degree=3,window_size=n,smoothing_win=1)[1],
        kalman=rtsdiff(y,dt,order=2,log_qr_ratio=5,forwardbackward=True)[1],
        tv=iterative_velocity(y,dt,num_iterations=12,gamma=.025,cg_maxiter=350)[1])

def scores(t,p,r):
    m=(t>=.2)&(t<=3.8)
    r=r[m];e=p[m]-r
    return dict(rmse=float(np.sqrt(np.mean(e**2))),mae=float(np.mean(abs(e))),
        r2=float(1-np.sum(e*e)/np.sum((r-r.mean())**2)))

def baseline():
    t,x,r,y=scenario(.01,.05)
    result=estimate(y,.01)
    np.savez_compressed(OUT/"baseline.npz",t=t,clean=x,observation=y,truth=r,**result)
    save("baseline",{k:scores(t,v,r) for k,v in result.items()})

def sweep():
    rows=[]
    for dt in STEPS:
        for noise in NOISE:
            t,_,r,y=scenario(dt,noise)
            for method,v in estimate(y,dt).items():
                rows.append(dict(dt=dt,noise=noise,method=method,**scores(t,v,r)))
    save("sweep",rows)

def polynomial():
    with np.load(OUT/"signals.npz") as d:
        t,x,y=(d[k] for k in ("t-0.01","poly","dpoly"))
    h=savgoldiff(x,.01,degree=3,window_size=21,smoothing_win=1)[1]
    np.savez_compressed(OUT/"polynomial.npz",t=t,truth=y,pred=h)
    save("polynomial",scores(t,h,y))

def report():
    a,b,c=map(read,("baseline","sweep","polynomial"))
    d={(r["dt"],r["noise"],r["method"]):r["rmse"] for r in b}
    checks=dict(baseline_advantage=all(a[k]["rmse"]<=.5*a["finite"]["rmse"] and
        a[k]["r2"]>=.9 for k in METHODS[1:]),
        noise_growth=all(d[dt,.2,k]>d[dt,.01,k] for dt in STEPS for k in METHODS),
        sweep_advantage=all(d[dt,n,k]<d[dt,n,"finite"] for dt in STEPS for n in NOISE for k in METHODS[1:]),
        cubic=c["rmse"]<=1e-6)
    save("validation",dict(checks=checks,baseline=a,sweep=b,polynomial=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(b[0]));w.writeheader();w.writerows(b)

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    fig,axs=plt.subplots(2,1,figsize=(10,7),sharex=True,layout="constrained")
    with np.load(OUT/"baseline.npz") as d:
        t=d["t"];axs[0].plot(t,d["observation"],alpha=.55,label="Noisy input");axs[0].plot(t,d["clean"],label="Clean input")
        axs[0].set_ylabel("Signal");axs[0].legend()
        axs[1].plot(t,d["truth"],"k--",label="Analytic derivative")
        for k in METHODS:axs[1].plot(t,d[k],lw=.85,alpha=.65,label=k)
        axs[1].set(xlabel="Time (s)",ylabel="Derivative");axs[1].legend(ncols=3)
    finish(fig,"derivatives")
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    b=read("sweep")
    for dt,ax in zip(STEPS,axs):
        for k in METHODS:
            ax.loglog(NOISE,[r["rmse"] for r in b if r["dt"]==dt and r["method"]==k],"o-",label=k)
        ax.set(title=f"Δt = {dt} s",xlabel="Input noise standard deviation",ylabel="Interior derivative RMSE")
    axs[-1].legend();finish(fig,"sweep")
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    with np.load(OUT/"polynomial.npz") as p:
        t=p["t"];axs[0].plot(t,p["truth"],label="Analytical");axs[0].plot(t,p["pred"],"--",label="Savitzky–Golay")
        axs[0].set(xlabel="Time (s)",ylabel="Cubic derivative");axs[0].legend()
        axs[1].plot(t,p["pred"]-p["truth"])
        axs[1].set(xlabel="Time (s)",ylabel="Numerical residual")
    finish(fig,"cubic")

if __name__=="__main__":
    {f.__name__:f for f in (stage,baseline,sweep,polynomial,report,render)}[sys.argv[1]]()
