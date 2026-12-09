"""Controlled persistence diagram perturbations and image representations."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from persim import PersistenceImager,bottleneck,heat,sliced_wasserstein,wasserstein
from scipy.stats import spearmanr
from sklearn.metrics import silhouette_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import NearestCentroid

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
LEVELS=np.array([0.,.02,.05,.10,.20])
CLASSES=["single","double","null"]


def write(k,obj):
    (OUT/(k+".json")).write_text(json.dumps(obj,indent=2,allow_nan=False))


def read(k):
    return json.loads((OUT/(k+".json")).read_text())


def stage():
    rng=np.random.default_rng(42)
    groups=[]
    for n in (1,2,0):
        for _ in range(30):
            birth=rng.uniform(.04,.8,8)
            life=rng.uniform(.005,.035,8)
            if n:
                birth[0]=rng.normal(.20,.025);life[0]=rng.normal(.57,.035)
            if n==2:
                birth[1]=rng.normal(.62,.025);life[1]=rng.normal(.34,.025)
            groups.append(np.stack([birth,birth+life],axis=1))
    base=np.asarray(groups[:10])
    # Perturb each diagram in a fixed direction with bounded coordinate changes.
    jitter=rng.uniform(-1,1,base.shape)
    variants=base[:,None]+LEVELS[None,:,None,None]*jitter[:,None]
    variants[...,0]=np.maximum(variants[...,0],0)
    variants[...,1]=np.maximum(variants[...,1],variants[...,0])
    np.savez_compressed(OUT/"diagrams.npz",diagrams=groups,base=base,variants=variants,
                        labels=np.repeat(np.arange(3),30),levels=LEVELS)
    write("manifest",dict(seed=42,per_class=30,points_per_diagram=8,
          perturbation_levels=LEVELS.tolist(),base_count=len(base),projections=50))


def distances(kind):
    a=np.load(OUT/"diagrams.npz")
    methods=({"bottleneck":bottleneck,"wasserstein":wasserstein} if kind=="exact"
             else {"sliced":sliced_wasserstein,"heat":heat})
    rows=[]
    meta={}
    for key,fn in methods.items():
        meta[key]=dict(self_max=float(max(abs(fn(d,d)) for d in a["diagrams"])),
                       symmetry_max=0.,triangle_violation=0.)
        for i,(x,variants) in enumerate(zip(a["base"],a["variants"])):
            for level,y in zip(LEVELS,variants):
                xy=float(fn(x,y));yx=float(fn(y,x))
                meta[key]["symmetry_max"]=max(meta[key]["symmetry_max"],abs(xy-yx))
                rows.append(dict(method=key,diagram=i,sigma=level,distance=xy,
                                 perturbation_bound=float(np.max(abs(x-y)))))
            u,v,w=variants[[0,2,4]]
            meta[key]["triangle_violation"]=max(meta[key]["triangle_violation"],
                        float(fn(u,w)-fn(u,v)-fn(v,w)))
    pd.DataFrame(rows).to_csv(OUT/(kind+".csv"),index=False)
    write(kind,meta)


def images():
    a=np.load(OUT/"diagrams.npz")
    target=a["labels"]
    imager=PersistenceImager(birth_range=(0,1),pers_range=(0,1),pixel_size=.05,
                            kernel_params={"sigma":[[.05**2,0],[0,.05**2]]})
    img=np.array(imager.transform(list(a["diagrams"]),skew=True))
    assert img.shape==(90,20,20)
    flat=img.reshape(len(img),-1)
    train,test=train_test_split(np.arange(len(flat)),test_size=.30,stratify=target,random_state=42)
    nearest=NearestCentroid().fit(flat[train],target[train])
    pred=nearest.predict(flat[test])
    norms=np.linalg.norm(flat,axis=1)
    np.savez_compressed(OUT/"images.npz",images=img,labels=target,holdout=test,predictions=pred)
    write("images",dict(accuracy=float(np.mean(pred==target[test])),
        silhouette=float(silhouette_score(flat,target)),null_ratio=float(norms[target==2].mean()/norms[target!=2].mean())))


def report():
    exact=pd.read_csv(OUT/"exact.csv")
    approx=pd.read_csv(OUT/"approx.csv")
    b=exact[exact.method=="bottleneck"]
    w=exact[exact.method=="wasserstein"]
    s=approx[approx.method=="sliced"]
    xy=w.merge(s,on=["diagram","sigma"],suffixes=("_exact","_sliced"))
    rho=spearmanr(xy.distance_exact,xy.distance_sliced).statistic
    means=b.groupby("sigma").distance.mean()
    ex,ap,im=[read(k) for k in ("exact","approx","images")]
    checks=dict(axioms=all(v["self_max"]<=1e-12 and v["symmetry_max"]<=1e-10 and v["triangle_violation"]<=1e-10 for v in ex.values()),
      stability=bool(np.all(np.diff(means)>0) and (b.distance<=b.perturbation_bound+1e-12).all()),
      sliced_fidelity=bool(rho>=.95),heat_axioms=max(ap["heat"]["self_max"],ap["heat"]["symmetry_max"])<=1e-10,
      image_classification=im["accuracy"]>=.90,low_null_norm=im["null_ratio"]<.25)
    write("validation",dict(checks=checks,rank_correlation=float(rho),images=im,exact=ex,approx=ap))


def render():
    data=np.load(OUT/"diagrams.npz")
    fig,ax=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for j,name in enumerate(CLASSES):
        z=data["diagrams"][30*j]
        ax[0].scatter(z[:,0],z[:,1],label=name)
    ax[0].plot([0,1],[0,1],ls="--",color="grey")
    ax[0].set(xlabel="Birth",ylabel="Death",title="Synthetic diagram inputs");ax[0].legend()
    exact=pd.read_csv(OUT/"exact.csv");approx=pd.read_csv(OUT/"approx.csv")
    for key,g in exact.groupby("method"):
        m=g.groupby("sigma").distance.mean();ax[1].plot(m.index,m,marker="o",label=key)
    ax[1].set(xlabel="Perturbation scale",ylabel="Mean distance");ax[1].legend()
    fig.savefig(OUT/"stability.png",dpi=150);plt.close(fig)
    w=exact[exact.method=="wasserstein"];s=approx[approx.method=="sliced"]
    xy=w.merge(s,on=["diagram","sigma"],suffixes=("_exact","_sliced"))
    fig,ax=plt.subplots(figsize=(6,4),layout="constrained")
    pict=ax.scatter(xy.distance_exact,xy.distance_sliced,c=xy.sigma,cmap="viridis")
    fig.colorbar(pict,ax=ax,label="Perturbation scale")
    ax.set(xlabel="Exact Wasserstein",ylabel="Sliced Wasserstein (50 projections)")
    fig.savefig(OUT/"sliced.png",dpi=150);plt.close(fig)
    data=np.load(OUT/"images.npz")
    means=[data["images"][data["labels"]==k].mean(axis=0).T for k in range(3)]
    vmax=max(float(a.max()) for a in means)
    fig,ax=plt.subplots(1,3,figsize=(10,3.5),layout="constrained")
    for k,axis in enumerate(ax):
        im=axis.imshow(means[k],extent=(0,1,0,1),origin="lower",vmin=0,vmax=vmax)
        axis.set(title=CLASSES[k],xlabel="Birth",ylabel="Persistence")
    fig.colorbar(im,ax=ax,label="Mean image mass")
    fig.savefig(OUT/"images.png",dpi=150)


step=sys.argv[1]
if step in ("exact","approx"):
    distances(step)
else:
    {"stage":stage,"images":images,"report":report,"render":render}[step]()
