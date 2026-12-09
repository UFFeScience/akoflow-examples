"""Global and local spatial statistics on synthetic lattice fixtures."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import numpy as np
from esda import Geary, G_Local, Moran, Moran_Local
from libpysal.weights import lat2W, lag_spatial
from scipy.stats import spearmanr

out=Path("outputs")
out.mkdir(exist_ok=True)
size=16
perms=999


def save(n,d):
    (out/f"{n}.json").write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")


def table(n,a,h):
    np.savetxt(out/f"{n}.csv",a,delimiter=",",header=h,comments="")


def fig(f,n):
    f.savefig(out/f"{n}.png",dpi=145)
    plt.close(f)


def weights(rook=False):
    w=lat2W(size,size,rook=rook)
    w.transform="R"
    return w


def stage():
    rng=np.random.default_rng(42)
    hot=np.zeros((size,size),dtype=bool)
    cold=hot.copy()
    hot[2:8,2:8]=True
    cold[9:15,9:15]=True
    clustered=10+rng.normal(0,.65,(size,size))+7*hot-7*cold
    checker=(-1)**np.indices((size,size)).sum(axis=0)
    noise=rng.normal(size=(size,size))
    np.savez_compressed(out/"lattice.npz",clustered=clustered.ravel(),checker=checker.ravel(),
        noise=noise.ravel(),hot=hot.ravel(),cold=cold.ravel())
    save("manifest",dict(side=size,cells=size*size,seed=42,permutations=perms,primary_weights="queen"))
    f,axes=plt.subplots(1,3,figsize=(10,3.7),layout="constrained")
    for ax,x,title in zip(axes,(clustered,checker,noise),("Planted hot/cold blocks","Checkerboard","Independent noise")):
        im=ax.imshow(x,cmap="RdBu_r")
        ax.set(title=title,xticks=[],yticks=[])
        f.colorbar(im,ax=ax,shrink=.65)
    fig(f,"inputs")


def global_stats(d):
    np.random.seed(42)
    stats={}
    f,axes=plt.subplots(1,3,figsize=(11,3.5),layout="constrained")
    for n,ax in zip(("clustered","checker","noise"),axes):
        y=d[n]
        w=weights()
        m=Moran(y,w,permutations=perms); g=Geary(y,w,permutations=perms)
        stats[n]=dict(moran=float(m.I),p_sim=float(m.p_sim),geary=float(g.C))
        ax.scatter(m.z,lag_spatial(w,m.z),s=12,alpha=.55)
        ax.set(title=f"{n.title()} · I={m.I:.3f}",xlabel="Standardized value",ylabel="Queen spatial lag")
    m=Moran(d["checker"],weights(rook=True),permutations=perms)
    g=Geary(d["checker"],weights(rook=True),permutations=perms)
    stats["checker_rook"]=dict(moran=float(m.I),geary=float(g.C))
    save("global",stats)
    fig(f,"global")


def lisa(d):
    y=d["clustered"]
    w=weights()
    l=Moran_Local(y,w,permutations=perms,n_jobs=1,seed=42)
    m=Moran(y,w,permutations=0)
    significant=l.p_sim<.05
    hh=significant&(l.q==1);ll=significant&(l.q==3)
    precision=lambda pick,actual: float(np.sum(pick&actual)/pick.sum()) if pick.any() else 0.
    save("lisa",dict(hh_precision=precision(hh,d["hot"]),ll_precision=precision(ll,d["cold"]),
        hh_count=int(hh.sum()),ll_count=int(ll.sum()),mean_local_I=float(l.Is.mean()),global_I=float(m.I),
        mean_global_difference=float(abs(l.Is.mean()-m.I))))
    codes=1*hh+2*ll
    table("lisa",np.c_[np.arange(size*size),l.Is,l.p_sim,l.q,codes],"cell,local_I,p_sim,quadrant,detected")
    f,ax=plt.subplots(figsize=(5.2,4.6),layout="constrained")
    im=ax.imshow(codes.reshape(size,size),cmap=ListedColormap(["#e5e7eb","#b91c1c","#1d4ed8"]),vmin=-.5,vmax=2.5)
    bar=f.colorbar(im,ax=ax,ticks=[0,1,2]);bar.ax.set_yticklabels(["Other","High–High","Low–Low"])
    ax.set(title="Local Moran clusters, nominal p < 0.05",xlabel="Column",ylabel="Row")
    fig(f,"lisa")


def hotspots(d):
    y=d["clustered"]
    g=G_Local(y,lat2W(size,size,rook=False),transform="R",star=True,permutations=perms,n_jobs=1,seed=42)
    # Analytic z scores as proposed, plus permutation-standardized scores.
    z=g.Zs
    lag=lag_spatial(weights(),y)
    save("hotspots",dict(hot_mean_z=float(np.mean(z[d["hot"]])),cold_mean_z=float(np.mean(z[d["cold"]])),
        spearman_vs_lag=float(spearmanr(z,lag).statistic),hot_permutation_mean_z=float(np.mean(g.z_sim[d["hot"]])),
        cold_permutation_mean_z=float(np.mean(g.z_sim[d["cold"]]))))
    table("hotspots",np.c_[np.arange(size*size),z,g.z_sim,g.p_sim,lag],"cell,analytic_z,permutation_z,p_sim,neighbor_lag")
    f,axes=plt.subplots(1,2,figsize=(9,3.8),layout="constrained")
    for ax,a,label in zip(axes,(z,g.z_sim),("Analytic z score","Permutation-standardized score")):
        limit=max(abs(a))
        p=ax.imshow(a.reshape(size,size),cmap="RdBu_r",vmin=-limit,vmax=limit)
        ax.set(title=label,xlabel="Column",ylabel="Row")
        f.colorbar(p,ax=ax,shrink=.8)
    fig(f,"hotspots")


def report():
    result={n:json.loads((out/f"{n}.json").read_text()) for n in ("global","lisa","hotspots")}
    g,l,h=result.values(); c,q,n=(g[key] for key in ("clustered","checker","noise"))
    checks=dict(clustered_global=c["moran"]>=.65 and c["p_sim"]<=.005 and c["geary"]<.4,
        queen_checkerboard=q["moran"]<=-.5 and q["p_sim"]<=.005 and q["geary"]>1.5,
        independent_noise=abs(n["moran"])<=.15 and .85<=n["geary"]<=1.15,
        lisa_precision=min(l["hh_precision"],l["ll_precision"])>=.8,
        lisa_algebra=l["mean_global_difference"]<=1e-10,
        hotspot_z=h["hot_mean_z"]>=2 and h["cold_mean_z"]<=-2,
        hotspot_rank=h["spearman_vs_lag"]>=.85)
    save("results",result);save("validation",checks)


mode=sys.argv[1]
if mode=="stage":stage()
elif mode=="report":report()
else:
    with np.load(out/"lattice.npz") as d:
        {"global":global_stats,"lisa":lisa,"hotspots":hotspots}[mode](d)
