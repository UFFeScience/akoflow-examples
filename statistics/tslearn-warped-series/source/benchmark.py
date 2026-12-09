"""Compare Euclidean and elastic prototypes on shifted synthetic waveforms."""
import csv
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
from tslearn.barycenters import dtw_barycenter_averaging,softdtw_barycenter
from tslearn.clustering import TimeSeriesKMeans,silhouette_score
from tslearn.metrics import dtw

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
SEED=20260401
X=np.arange(64.)
METRICS=("euclidean","dtw","softdtw")
LABELS=("Single pulse","Double pulse","Damped oscillation")
GAMMAS=(.1,1.,10.)

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def pulse(x,c,s):
    return np.exp(-.5*((x-c)/s)**2)

def shape(i,x):
    if i==0:return pulse(x,32,3)
    if i==1:return .90*pulse(x,24,2.6)+1.15*pulse(x,40,2.8)
    return 1.05*np.exp(-abs(x-32)/11)*np.cos((x-32)*np.pi/4)

def stage():
    rng=np.random.default_rng(SEED)
    labels=np.repeat(np.arange(3),30)
    shifts=rng.integers(-10,11,len(labels))
    y=np.asarray([shape(i,X-s)+rng.normal(0,.045,len(X)) for i,s in zip(labels,shifts)])
    family=np.asarray([shape(0,X-s)+rng.normal(0,.025,len(X)) for s in rng.integers(-10,11,30)])
    np.savez_compressed(OUT/"series.npz",series=y,labels=labels,family=family,
        null=rng.normal(size=y.shape),null_labels=rng.permutation(labels),template=shape(0,X))
    save("manifest",dict(seed=SEED,series=90,length=64,shift_steps=[-10,10],classes=LABELS,
        clustering_max_iter=12,clustering_barycentre_max_iter=8,softdtw_gamma=1))

def fit(data,k):
    kw={"gamma":1.} if k=="softdtw" else None
    return TimeSeriesKMeans(n_clusters=3,metric=k,metric_params=kw,random_state=42,
        n_init=1,max_iter=12,max_iter_barycenter=8,n_jobs=1).fit(data[:,:,None])

def clustering():
    with np.load(OUT/"series.npz") as d:y,t=d["series"],d["labels"]
    out={}; centres={}
    for k in METRICS:
        m=fit(y,k);p=m.labels_
        out[k]=dict(ari=float(adjusted_rand_score(t,p)),nmi=float(normalized_mutual_info_score(t,p)),
            silhouette=float(silhouette_score(y[:,:,None],p,metric=k,
                metric_params={"gamma":1.} if k=="softdtw" else None)),
            counts=np.bincount(p,minlength=3).tolist())
        centres[k]=m.cluster_centers_[:,:,0]
    save("clustering",out)
    np.savez_compressed(OUT/"clustering.npz",**centres)

def prototypes():
    with np.load(OUT/"series.npz") as d:x,t=d["family"],d["template"]
    x=x[:,:,None]
    curves={"mean":x.mean(axis=0).ravel(),
        "dba":dtw_barycenter_averaging(x,max_iter=20).ravel()}
    for gamma in GAMMAS:
        curves[f"soft-{gamma}"]=softdtw_barycenter(x,gamma=gamma,max_iter=30).ravel()
    save("prototypes",{k:dict(amplitude=float(v.max()),peak_error=float(abs(v.max()-t.max())),
        dtw_distance=float(dtw(v,t))) for k,v in curves.items()})
    np.savez_compressed(OUT/"prototypes.npz",**curves)

def controls():
    with np.load(OUT/"series.npz") as d:
        n,t=d["null"],d["null_labels"];x,y=d["series"][:2]
    p=fit(n,"dtw").labels_
    dist=dtw(x,y)
    save("controls",dict(null_ari=float(adjusted_rand_score(t,p)),identity=float(dtw(x,x)),
        symmetry=float(abs(dist-dtw(y,x))),scale=float(abs(2.5*dist-dtw(2.5*x,2.5*y))),
        offset=float(abs(dist-dtw(x+10,y+10)))))

def report():
    a,b,c=map(read,("clustering","prototypes","controls"))
    e=b["mean"];d=b["dba"]
    checks=dict(elastic_recovery=all(a[k]["ari"]>=.85 and a[k]["nmi"]>=.8 for k in ("dtw","softdtw")),
        dtw_gain=a["dtw"]["ari"]-a["euclidean"]["ari"]>=.25,
        dba_fidelity=d["amplitude"]>=1.25*e["amplitude"] and d["dtw_distance"]<e["dtw_distance"],
        soft_peak=all(b[f"soft-{g}"]["peak_error"]<e["peak_error"] for g in (.1,1.)),
        null=abs(c["null_ari"])<=.15,metrics=max(c["identity"],c["symmetry"])<=1e-12 and max(c["scale"],c["offset"])<=1e-10)
    save("validation",dict(checks=checks,clustering=a,prototypes=b,controls=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("method","metric","value"))
        for k,v in a.items():
            for j in ("ari","nmi","silhouette"):w.writerow((k,j,v[j]))
        for k,v in b.items():
            for j,x in v.items():w.writerow((k,j,x))

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    with np.load(OUT/"series.npz") as d:
        fig,axs=plt.subplots(1,3,figsize=(12,4),sharey=True,layout="constrained")
        for i,ax in enumerate(axs):
            ax.plot(X,d["series"][d["labels"]==i].T,color=f"C{i}",alpha=.23,lw=.8)
            ax.set(title=LABELS[i],xlabel="Time step")
        axs[0].set_ylabel("Amplitude");finish(fig,"inputs")
        fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
        ax.plot(X,d["template"],"k--",label="True pulse")
        with np.load(OUT/"prototypes.npz") as p:
            for k in p.files:ax.plot(X,p[k],label=k)
        ax.set(xlabel="Time step",ylabel="Amplitude");ax.legend(ncols=2);finish(fig,"prototypes")
    a=read("clustering")
    fig,axs=plt.subplots(2,3,figsize=(12,6),layout="constrained",gridspec_kw={"height_ratios":[2,1]})
    with np.load(OUT/"clustering.npz") as d:
        for j,k in enumerate(METRICS):
            axs[0,j].plot(X,d[k].T);axs[0,j].set(title=k,xlabel="Time step")
            axs[1,j].bar(["ARI","NMI","Silhouette"],[a[k][m] for m in ("ari","nmi","silhouette")]);axs[1,j].set_ylim(-.1,1)
    axs[0,0].set_ylabel("Learned centre amplitude")
    finish(fig,"clustering")

if __name__=="__main__":
    {f.__name__:f for f in (stage,clustering,prototypes,controls,report,render)}[sys.argv[1]]()
