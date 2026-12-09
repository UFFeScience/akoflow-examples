"""Compare temporal-network geometry with an order-destroying null."""
import csv
import json
from pathlib import Path
import sys
import numpy as np
import matplotlib.pyplot as plt
from pyunicorn.timeseries import RecurrenceNetwork, VisibilityGraph, Surrogates
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
N=800
KEYS=("periodic","lorenz","noise")
TAU=5

def save(k,v):
    (OUT/f"{k}.json").write_text(json.dumps(v,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    def f(v):
        x,y,z=v
        return np.array([10*(y-x),x*(28-z)-y,x*y-8*z/3])
    v=np.ones(3)
    xx=[]
    h=.02
    for i in range(2000+N):
        a=f(v); b=f(v+h*a/2); c=f(v+h*b/2); d=f(v+h*c)
        v+=h*(a+2*b+2*c+d)/6
        if i>=2000:
            xx.append(v[0])
    np.savez_compressed(OUT/"series.npz",periodic=np.sin(2*np.pi*np.arange(N)/25),
        lorenz=xx,noise=np.random.default_rng(42).normal(size=N))
    save("manifest",dict(samples=N,dt=h,lorenz_transient=2000,seed=42,embedding_dimension=3,lag_samples=TAU))

def rn(v):
    return RecurrenceNetwork(v,dim=3,tau=TAU,recurrence_rate=.05,silence_level=2)

def recurrence():
    matrices={}
    data={}
    with np.load(OUT/"series.npz") as x:
        for k in KEYS:
            g=rn(x[k]); a=np.asarray(g.adjacency)
            matrices[k]=a
            denom=a.shape[0]*(a.shape[0]-1)
            ass=float(g.assortativity())
            data[k]=dict(transitivity=float(g.transitivity()),edge_density=float(a.sum()/denom),
                average_path_length=float(g.average_path_length()),assortativity=ass if np.isfinite(ass) else None)
    np.savez_compressed(OUT/"recurrence.npz",**matrices)
    save("recurrence",data)

def visibility():
    degrees={}
    data={}
    with np.load(OUT/"series.npz") as x:
        for k in KEYS:
            g=VisibilityGraph(x[k],silence_level=2)
            d=np.asarray(g.degree())
            degrees[k]=d
            n,l=connected_components(csr_matrix(g.adjacency),directed=False)
            data[k]=dict(mean_degree=float(d.mean()),degree_variance=float(d.var()),
                degree_p95=float(np.quantile(d,.95)),largest_component=float(np.bincount(l).max()/len(l)),
                components=int(n),clustering=float(g.global_clustering()))
    np.savez_compressed(OUT/"visibility.npz",**degrees)
    save("visibility",data)

def null():
    with np.load(OUT/"series.npz") as x:
        v=x["lorenz"]
    np.random.seed(42)
    s=Surrogates(v[None,:],silence_level=2)
    shuffled=np.array([rn(s.white_noise_surrogates()[0]).transitivity() for _ in range(20)])
    observed=float(rn(v).transitivity())
    sd=float(shuffled.std(ddof=1))
    save("null",dict(observed=observed,shuffled=shuffled.tolist(),
        z=float((observed-shuffled.mean())/sd) if sd else None,
        empirical_p=float((1+np.count_nonzero(shuffled>=observed))/(1+len(shuffled)))))

def report():
    a,b,c=map(read,("recurrence","visibility","null"))
    t=[a[k]["transitivity"] for k in KEYS]
    checks=dict(recurrence_order=t[0]>t[1]>t[2],recurrence_gap=t[1]-t[2]>=.15,
        density=all(abs(a[k]["edge_density"]-.05)<=.01 for k in KEYS),
        visibility_connected=all(b[k]["components"]==1 for k in KEYS),
        periodic_degree_variance=b["periodic"]["degree_variance"]<min(b[k]["degree_variance"] for k in KEYS[1:]),
        surrogate_signal=c["z"] is not None and c["z"]>=3 and c["empirical_p"]<=.05)
    save("validation",dict(checks=checks,recurrence=a,visibility=b,null=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("regime","transitivity","edge_density","degree_variance","clustering"))
        for k in KEYS:
            w.writerow((k,a[k]["transitivity"],a[k]["edge_density"],b[k]["degree_variance"],b[k]["clustering"]))

def render():
    def finish(fig,name):
        fig.savefig(OUT/f"{name}.png",dpi=150,bbox_inches="tight",facecolor="white")
        plt.close(fig)
    fig,axs=plt.subplots(2,3,figsize=(12,6),layout="constrained",gridspec_kw={"height_ratios":[1,3]})
    with np.load(OUT/"series.npz") as v,np.load(OUT/"recurrence.npz") as a:
        for j,k in enumerate(KEYS):
            axs[0,j].plot(v[k],lw=.75);axs[0,j].set_title(k.capitalize())
            axs[1,j].imshow(a[k],cmap="binary",interpolation="nearest",origin="lower")
            axs[1,j].set(xlabel="Embedded sample",ylabel="Embedded sample")
    finish(fig,"recurrence")
    fig,ax=plt.subplots(figsize=(8,4))
    with np.load(OUT/"visibility.npz") as a:
        for k in KEYS:
            d,n=np.unique(a[k],return_counts=True)
            ax.step(d,np.cumsum(n[::-1])[::-1]/a[k].size,where="post",label=k.capitalize())
    ax.set(yscale="log",xlabel="Natural visibility degree",ylabel="Fraction with degree at least x")
    ax.legend();finish(fig,"visibility")
    z=read("null")
    fig,ax=plt.subplots(figsize=(8,4))
    ax.hist(z["shuffled"],bins=8,label="Shuffled Lorenz-63")
    ax.axvline(z["observed"],color="#a42",label="Observed Lorenz-63")
    ax.set(xlabel="Embedded recurrence-network transitivity",ylabel="Surrogates")
    ax.legend();finish(fig,"surrogate")

if __name__=="__main__":
    {f.__name__:f for f in (stage,recurrence,visibility,null,report,render)}[sys.argv[1]]()
