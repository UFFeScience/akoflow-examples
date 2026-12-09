"""Persistence of noisy manifolds, time-delay embeddings, and sparse Rips."""
import csv
import json
from pathlib import Path
import sys
from time import perf_counter

import matplotlib.pyplot as plt
import numpy as np
from ripser import ripser
from scipy.sparse import coo_matrix
from scipy.spatial.distance import cdist

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
TASKS=("circle","torus","takens","sparse")


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def stage():
    rng=np.random.default_rng(42)
    def circle(n):
        theta=np.linspace(0,2*np.pi,n,endpoint=False)
        return np.column_stack([np.cos(theta),np.sin(theta)])+rng.normal(0,.05,(n,2))
    a,b=np.meshgrid(np.linspace(0,2*np.pi,20,endpoint=False),np.linspace(0,2*np.pi,20,endpoint=False))
    torus=np.column_stack([((2+.8*np.cos(b))*np.cos(a)).ravel(),
                           ((2+.8*np.cos(b))*np.sin(a)).ravel(),(.8*np.sin(b)).ravel()])
    torus+=rng.normal(0,.05,torus.shape)
    t=np.arange(315)/40
    q=np.sin(2*np.pi*t)+.55*np.sin(2*np.pi*np.sqrt(2)*t)
    n=rng.normal(0,np.std(q),len(q))
    def delay(x):
        return np.column_stack([x[5*k:5*k+300] for k in range(4)])
    np.savez_compressed(OUT/"clouds.npz",circle=circle(200),torus=torus,sparse=circle(400),
                        quasi=delay(q),noise=delay(n),time=t,quasi_raw=q,noise_raw=n)
    write("manifest",dict(seed=42,circle_n=200,torus_n=400,sparse_n=400,
                          noise_sigma=.05,embedding_length=300,embedding_dim=4,delay=5,eps=[.1,.25]))


def lives(dgm):
    v=dgm[np.isfinite(dgm[:,1])]
    return np.sort(v[:,1]-v[:,0])[::-1]


def rank(l,i):
    return float(l[i]) if len(l)>i else 0.


def ratio(a,b):
    return a/max(b,1e-12)


def diagram_stats(dgms):
    r={}
    for dim,d in enumerate(dgms):
        l=lives(d)
        r[f"H{dim}"]=dict(count=len(d),infinite=int(np.sum(np.isinf(d[:,1]))),
                           first=rank(l,0),second=rank(l,1),third=rank(l,2),
                           above_one=int(np.sum(l>=1.0)))
    return r


def manifold(name):
    with np.load(OUT/"clouds.npz") as d:
        x=d[name]
    start=perf_counter()
    r=ripser(x,maxdim=2)
    write(name,dict(dimensions=diagram_stats(r["dgms"]),seconds=perf_counter()-start,edges=int(r["num_edges"])))
    np.savez_compressed(OUT/f"{name}.npz",**{f"H{i}":a for i,a in enumerate(r["dgms"])})


def takens():
    with np.load(OUT/"clouds.npz") as d:
        q,n=d["quasi"],d["noise"]
    r={}
    arrays={}
    for k,x in (("quasi",q),("noise",n)):
        d=ripser(x,maxdim=1)["dgms"]
        r[k]=diagram_stats(d)
        arrays[k]=d[1]
    r["lifetime_ratio"]=ratio(r["quasi"]["H1"]["first"],r["noise"]["H1"]["first"])
    np.savez_compressed(OUT/"takens.npz",**arrays)
    write("takens",r)


def radii(dist):
    """Greedy farthest-first insertion radii, in original point order."""
    lam=np.zeros(len(dist))
    lam[0]=np.inf
    closest=dist[0].copy()
    for _ in range(1,len(dist)):
        i=int(np.argmax(closest))
        lam[i]=closest[i]
        closest=np.minimum(closest,dist[i])
    return lam


def sparse_distance(dist,lam,eps):
    """Prune and warp edges using the sparse filtration criterion."""
    i,j=np.triu_indices(len(dist),1)
    d=dist[i,j]
    lo=np.minimum(lam[i],lam[j])
    hi=np.maximum(lam[i],lam[j])
    e=(1+eps)/eps
    keep=d<=np.minimum(e*(2+eps)*lo,e*(lo+hi))
    d,lo=d[keep],lo[keep]
    warped=np.where(d<=2*e*lo,d,2*(d-e*lo))
    return coo_matrix((warped,(i[keep],j[keep])),shape=dist.shape).tocsr()


def sparse():
    with np.load(OUT/"clouds.npz") as d:
        x=d["sparse"]
    n=len(x)
    full_edges=n*(n-1)//2
    out={}
    arrays={}
    for label,eps in (("dense",None),("eps_0.10",.1),("eps_0.25",.25)):
        start=perf_counter()
        d=cdist(x,x)
        prepared=d if eps is None else sparse_distance(d,radii(d),eps)
        setup=perf_counter()-start
        r=ripser(prepared,distance_matrix=True,maxdim=1)
        seconds=perf_counter()-start
        h=r["dgms"][1]
        life=rank(lives(h),0)
        edges=full_edges if eps is None else prepared.nnz
        out[label]=dict(lifetime=life,edges=int(edges),seconds=seconds,preprocessing_seconds=setup,
                        edge_reduction=1-edges/full_edges,
                        lifetime_relative_error=abs(life/out["dense"]["lifetime"]-1) if eps else 0.)
        arrays[label]=h
    write("sparse",out)
    np.savez_compressed(OUT/"sparse.npz",**arrays)


def report():
    r={k:read(k) for k in TASKS}
    a,b,c,d=(r[k] for k in TASKS)
    s=a["dimensions"]["H1"]
    h1,h2=(b["dimensions"][k] for k in ("H1","H2"))
    e=d["eps_0.10"]
    checks=dict(circle_count=s["above_one"]==1,circle_gap=ratio(s["first"],s["second"])>=5,
                torus_two_loops=h1["second"]>=.8,torus_loop_gap=ratio(h1["second"],h1["third"])>=2.5,
                torus_void=h2["first"]>=.35,torus_void_gap=ratio(h2["first"],h2["second"])>=2,
                takens_ratio=c["lifetime_ratio"]>=3,sparse_lifetime=e["lifetime_relative_error"]<=.15,
                sparse_edges=e["edge_reduction"]>=.5)
    write("results",r)
    write("validation",checks)
    with (OUT/"metrics.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["filtration","dominant_h1","edges","seconds","setup_seconds","edge_reduction"])
        w.writerows((k,m["lifetime"],m["edges"],m["seconds"],m["preprocessing_seconds"],m["edge_reduction"])
                    for k,m in d.items())


def diagram(ax,rows):
    top=max((np.max(v[np.isfinite(v)]) for _,v in rows if v.size),default=1.)*1.08
    for name,v in rows:
        z=v[np.isfinite(v[:,1])]
        ax.scatter(*z.T,s=13,label=name)
    ax.plot([0,top],[0,top],":",color="gray")
    ax.set(xlabel="Birth",ylabel="Death",xlim=(0,top),ylim=(0,top))
    ax.legend()


def render():
    r=read("results")
    fig,axes=plt.subplots(1,2,figsize=(8,4),layout="constrained")
    for ax,key in zip(axes,("circle","torus")):
        with np.load(OUT/f"{key}.npz") as d:
            diagram(ax,[(k,d[k]) for k in d.files])
        ax.set_title(key.capitalize()+" · finite intervals")
    fig.savefig(OUT/"manifolds.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(2,3,figsize=(11,6),layout="constrained")
    with np.load(OUT/"clouds.npz") as d,np.load(OUT/"takens.npz") as ph:
        for row,k,title in zip(axes,("quasi","noise"),("Quasi-periodic","White noise")):
            row[0].plot(d["time"],d[k+"_raw"],lw=.8)
            row[0].set(title=title,xlabel="Time")
            row[1].scatter(*d[k][:,:2].T,s=9,alpha=.5)
            row[1].set(xlabel="First coordinate",ylabel="Delayed coordinate")
            diagram(row[2],[("H1",ph[k])])
    fig.savefig(OUT/"takens.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(10,3.5),layout="constrained")
    data=r["sparse"]
    for ax,key,label in zip(axes,("lifetime","edges","seconds"),("Dominant H1 lifetime","Stored edges","Runtime incl. setup (s)")):
        ax.bar(["Dense","ε=0.10","ε=0.25"],[v[key] for v in data.values()],color=["#166980","#c5753d","#695489"])
        ax.set_ylabel(label)
    fig.savefig(OUT/"sparse.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    key=sys.argv[1]
    if key in ("circle","torus"):
        manifold(key)
    else:
        {f.__name__:f for f in (stage,takens,sparse,report,render)}[key]()
