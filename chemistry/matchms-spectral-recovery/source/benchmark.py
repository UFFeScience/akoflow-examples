"""Compare three spectral similarities on controlled synthetic peak lists."""
import csv
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matchms import Spectrum
from matchms.filtering import normalize_intensities, require_minimum_number_of_peaks, select_by_mz
from matchms.similarity import CosineGreedy, ModifiedCosine, NeutralLossesCosine
from sklearn.metrics import roc_auc_score, roc_curve

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
N=20
SHIFT=14.01565
VARIANTS=("clean","replicate","shifted")
METRICS={"greedy":CosineGreedy,"modified":ModifiedCosine,"losses":NeutralLossesCosine}


def write(name,obj):
    (OUT/(name+".json")).write_text(json.dumps(obj,indent=2,allow_nan=False))


def read(name):
    return json.loads((OUT/(name+".json")).read_text())


def stage():
    rng=np.random.default_rng(42)
    rows=[]
    for family in range(N):
        precursor=float(rng.uniform(350,800))
        mz=np.sort(rng.uniform(50,precursor-35,int(rng.integers(12,20))))
        strength=rng.uniform(.18,1.,len(mz))
        for key in VARIANTS:
            analog=SHIFT if key=="shifted" else 0.
            jitter=rng.uniform(-.005,.005,len(mz)) if key=="replicate" else np.zeros(len(mz))
            mass=np.r_[mz+analog+jitter,rng.uniform(25,precursor-20,5),7.,1050.]
            intensities=np.r_[strength*rng.uniform(.92,1.08,len(mz)) if key=="replicate" else strength,
                              rng.uniform(.002,.035,5),.02,.03]
            order=mass.argsort()
            rows.append(dict(family=family,variant=key,mz=mass[order].tolist(),
                             intensity=intensities[order].tolist(),precursor_mz=precursor+analog))
    write("raw-spectra",rows)


def as_spectrum(x):
    return Spectrum(mz=np.asarray(x["mz"]),intensities=np.asarray(x["intensity"]),
                    metadata={"precursor_mz":x["precursor_mz"],"charge":1})


def filter_spectra():
    raw=read("raw-spectra")
    cleaned=[]
    for x in raw:
        spectrum=require_minimum_number_of_peaks(normalize_intensities(select_by_mz(
            as_spectrum(x),mz_from=10.,mz_to=1000.)),n_required=5)
        if spectrum is None:
            raise ValueError("The synthetic library unexpectedly lost a spectrum")
        mz=spectrum.peaks.mz
        intensity=spectrum.peaks.intensities
        cleaned.append(dict(family=x["family"],variant=x["variant"],precursor_mz=x["precursor_mz"],
                       mz=mz.tolist(),intensity=intensity.tolist(),
                       neutral_loss_mz=(x["precursor_mz"]-mz).tolist()))
    write("filtered-spectra",cleaned)
    valid=all(len(x["mz"])>=5 and min(x["mz"])>=10 and max(x["mz"])<=1000 and
              min(x["intensity"])>=0 and abs(max(x["intensity"])-1)<1e-12 for x in cleaned)
    write("filtering",dict(integrity=valid and len(cleaned)==len(raw)==60,
        removed_peaks=sum(len(a["mz"])-len(b["mz"]) for a,b in zip(raw,cleaned))))


def matrix(name):
    rows=read("filtered-spectra")
    spectra=[as_spectrum(row) for row in rows]
    method=METRICS[name](tolerance=.01)
    score=np.zeros((len(rows),len(rows)))
    count=np.zeros_like(score,dtype=int)
    for i,a in enumerate(spectra):
        for j,b in enumerate(spectra):
            got=method.pair(a,b)
            if isinstance(got,tuple):
                score[i,j],count[i,j]=got
            else:
                score[i,j],count[i,j]=got["score"],got["matches"]
    np.savez_compressed(OUT/(name+".npz"),score=score,matches=count)


def evaluate():
    raw=read("filtered-spectra")
    idx=np.arange(N)*3
    labels=np.eye(N,dtype=bool).ravel()
    summary={}
    with (OUT/"pairwise.csv").open("w",newline="") as f:
        writer=csv.writer(f);writer.writerow(["method","reference","query","score","matches"])
        for key in METRICS:
            data=np.load(OUT/(key+".npz"));s=data["score"];m=data["matches"]
            a=s[np.ix_(idx,idx+2)].ravel()
            for i,j in np.ndindex(s.shape):
                if i<=j:
                    writer.writerow([key,f"{raw[i]['family']}-{raw[i]['variant']}",
                        f"{raw[j]['family']}-{raw[j]['variant']}",s[i,j],m[i,j]])
            summary[key]=dict(diagonal_error=float(np.max(abs(np.diag(s)-1))),
                symmetry_error=float(np.max(abs(s-s.T))),finite=bool(np.isfinite(s).all()),
                replicate_mean=float(s[idx,idx+1].mean()),replicate_matches=float(m[idx,idx+1].mean()),
                shifted_mean=float(a[labels].mean()),unrelated_mean=float(a[~labels].mean()),
                auc=float(roc_auc_score(labels,a)))
    g=summary["greedy"];m=summary["modified"]
    checks=dict(filtering=read("filtering")["integrity"],
        self_and_symmetry=all(v["finite"] and max(v["diagonal_error"],v["symmetry_error"])<=1e-12
                              for v in summary.values()),
        replicates=g["replicate_mean"]>=.90 and g["replicate_matches"]>=8,
        shifted_analogs=m["shifted_mean"]>=.85 and m["auc"]>=.95 and m["shifted_mean"]-g["shifted_mean"]>=.30)
    write("validation",dict(checks=checks,methods=summary))


def render():
    data=read("filtered-spectra")
    fig,ax=plt.subplots(figsize=(9,4),layout="constrained")
    for sign,x,lab in [(1,data[0],"Reference"),(-1,data[2],"Mass-shifted surrogate")]:
        ax.vlines(x["mz"],0,sign*np.asarray(x["intensity"]),label=lab,alpha=.8,
                  color="#336aa2" if sign==1 else "#d18832")
    ax.axhline(0,color="black",lw=.7);ax.legend()
    ax.set(xlabel="Fragment m/z (Da)",ylabel="Mirrored relative intensity")
    fig.savefig(OUT/"mirror.png",dpi=150);plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(11,4),layout="constrained")
    for ax,name in zip(axes,METRICS):
        s=np.load(OUT/(name+".npz"))["score"]
        im=ax.imshow(s,vmin=0,vmax=1,cmap="magma",interpolation="none")
        ax.set(title=name.capitalize(),xlabel="Spectrum index",ylabel="Spectrum index")
    fig.colorbar(im,ax=axes,label="Similarity",shrink=.8)
    fig.savefig(OUT/"heatmaps.png",dpi=150);plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,4),layout="constrained")
    idx=3*np.arange(N);labels=np.eye(N,dtype=bool).ravel()
    for key in METRICS:
        s=np.load(OUT/(key+".npz"))["score"][np.ix_(idx,idx+2)].ravel()
        fpr,tpr,_=roc_curve(labels,s)
        ax.step(fpr,tpr,where="post",label=f"{key} (AUC {roc_auc_score(labels,s):.3f})")
    ax.plot([0,1],[0,1],color="grey",ls="--",lw=.7)
    ax.set(xlabel="False positive rate",ylabel="True positive rate",title="Shifted analog retrieval")
    ax.legend();fig.savefig(OUT/"retrieval.png",dpi=150)


step=sys.argv[1]
if step in METRICS:
    matrix(step)
else:
    {"stage":stage,"filter":filter_spectra,"evaluate":evaluate,"render":render}[step]()
