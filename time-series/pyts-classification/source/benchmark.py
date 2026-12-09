"""Time-series images and shared-fold classification on synthetic CBF."""
import csv
import json
import sys
from pathlib import Path
from time import perf_counter

import matplotlib.pyplot as plt
import numpy as np
from pyts.classification import BOSSVS, KNeighborsClassifier, SAXVSM
from pyts.datasets import make_cylinder_bell_funnel
from pyts.image import GramianAngularField, MarkovTransitionField, RecurrencePlot
from pyts.transformation import ROCKET
from sklearn.linear_model import RidgeClassifierCV
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
CLASSES = ["Cylinder", "Bell", "Funnel"]
WAVES = ["Sine", "Chirp", "Damped", "Square"]
BRANCHES = ("encodings", "symbolic", "rocket", "elastic")


def write(name, obj):
    (OUT / f"{name}.json").write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def read(name):
    return json.loads((OUT / f"{name}.json").read_text())


def stage():
    x, y = make_cylinder_bell_funnel(n_samples=300, random_state=42)
    splitter = StratifiedKFold(5, shuffle=True, random_state=42)
    train, test = map(np.stack, zip(*splitter.split(x, y)))
    t = np.arange(x.shape[1]) / x.shape[1]
    waves = np.array([np.sin(2*np.pi*4*t), np.sin(2*np.pi*(t+6*t*t)),
                      np.exp(-4*t)*np.sin(2*np.pi*7*t), np.sign(np.sin(2*np.pi*3*t))])
    np.savez_compressed(OUT/"dataset.npz", x=x, y=y, train=train, test=test, waves=waves)
    write("manifest", dict(seed=42, shape=list(x.shape), classes=dict(zip(CLASSES,np.bincount(y).tolist())),
                           test_fold_sizes=[len(i) for i in test]))
    fig, axes = plt.subplots(1,3,figsize=(11,3),layout="constrained",sharey=True)
    for i,ax in enumerate(axes):
        panel=x[y==i]
        ax.plot(panel[:8].T, alpha=.3)
        ax.set(title=CLASSES[i],xlabel="Time index")
    axes[0].set_ylabel("Amplitude")
    fig.savefig(OUT/"dataset.png",dpi=150)
    plt.close(fig)


def encodings():
    with np.load(OUT/"dataset.npz") as d:
        waves=d["waves"]
    gasf=GramianAngularField(image_size=64,method="summation").fit_transform(waves)
    gadf=GramianAngularField(image_size=64,method="difference").fit_transform(waves)
    mtf=MarkovTransitionField(image_size=64,n_bins=8,strategy="uniform").fit_transform(waves)
    rp=RecurrencePlot(threshold=None).fit_transform(waves)
    def residual(z):
        return float(np.max(np.abs(z)))
    write("encodings", dict(gasf_symmetry=residual(gasf-gasf.swapaxes(-1,-2)),
          gasf_range_excess=max(0.,residual(gasf)-1),
          gadf_skew=residual(gadf+gadf.swapaxes(-1,-2)),gadf_diag=residual(np.diagonal(gadf,axis1=-2,axis2=-1)),
          mtf_min=float(mtf.min()),mtf_row_sum_residual=residual(mtf.sum(axis=-1)-1),
          rp_symmetry=residual(rp-rp.swapaxes(-1,-2)),rp_diagonal=residual(np.diagonal(rp,axis1=-2,axis2=-1))))
    fig, axes = plt.subplots(4,5,figsize=(11,8),layout="constrained")
    for i,row in enumerate(axes):
        row[0].plot(waves[i],color="#216e89")
        row[0].set_ylabel(WAVES[i])
        row[0].set_xticks([])
        for j,(arr,cmap) in enumerate(zip((gasf,gadf,mtf,rp),("coolwarm","coolwarm","viridis","magma")),1):
            row[j].imshow(arr[i],cmap=cmap, interpolation="nearest",
                          vmin=-1 if j < 3 else 0, vmax=1 if j < 4 else float(rp.max()))
            row[j].set(xticks=[],yticks=[])
    for ax,title in zip(axes[0],("Waveform","GASF","GADF","MTF","Recurrence")):
        ax.set_title(title)
    fig.savefig(OUT/"encodings.png",dpi=150)
    plt.close(fig)


def classify(branch, methods):
    with np.load(OUT/"dataset.npz") as d:
        x,y,train,test=(d[k] for k in ("x","y","train","test"))
    result={}
    for label,factory in methods.items():
        folds=[]
        cm=np.zeros((3,3),dtype=int)
        for i,(tr,te) in enumerate(zip(train,test),1):
            model=factory()
            start=perf_counter()
            model.fit(x[tr],y[tr])
            pred=model.predict(x[te])
            runtime=perf_counter()-start
            fold_cm=confusion_matrix(y[te],pred,labels=[0,1,2])
            cm+=fold_cm
            folds.append(dict(fold=i,accuracy=accuracy_score(y[te],pred),
                              macro_f1=f1_score(y[te],pred,average="macro"),seconds=runtime,
                              confusion=fold_cm.tolist()))
        result[label]=dict(folds=folds,confusion=cm.tolist())
    write(branch,result)


def symbolic():
    classify("symbolic",{"BOSSVS":lambda:BOSSVS(window_size=20,word_size=4),
                         "SAXVSM":lambda:SAXVSM(window_size=20,word_size=4)})


def rocket():
    classify("rocket",{"ROCKET":lambda:make_pipeline(ROCKET(n_kernels=2000,random_state=42),
                                                     StandardScaler(),RidgeClassifierCV())})


def elastic():
    classify("elastic",{"DTW-kNN":lambda:KNeighborsClassifier(n_neighbors=1,metric="dtw",n_jobs=1)})


def report():
    enc=read("encodings")
    checks={k: v<=1e-12 for k,v in enc.items() if k!="mtf_min"}
    checks["mtf_min"]=enc["mtf_min"]>=0.
    summary={}
    thresholds={"BOSSVS":.90,"SAXVSM":.85,"ROCKET":.95,"DTW-kNN":.93}
    for branch in BRANCHES[1:]:
        for name,rec in read(branch).items():
            scores={key:float(np.mean([f[key] for f in rec["folds"]])) for key in ("accuracy","macro_f1","seconds")}
            summary[name]=dict(scores,confusion=rec["confusion"])
            for key in ("accuracy","macro_f1"):
                checks[f"{name}_{key}"]=scores[key]>=thresholds[name]
    write("results",dict(models=summary,encodings=enc))
    write("validation",checks)
    with (OUT/"folds.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["model","fold","accuracy","macro_f1","seconds"])
        for branch in BRANCHES[1:]:
            for name,rec in read(branch).items():
                w.writerows((name,*(r[k] for k in ("fold","accuracy","macro_f1","seconds"))) for r in rec["folds"])


def render():
    results=read("results")["models"]
    names=list(results)
    pos=np.arange(len(names))
    fig,axes=plt.subplots(1,2,figsize=(10,3.5),layout="constrained")
    for i,(key,label) in enumerate((("accuracy","Accuracy"),("macro_f1","Macro F1"))):
        axes[0].bar(pos+(i-.5)*.32,[m[key] for m in results.values()],.32,label=label)
    axes[0].set(ylim=(0,1),xticks=pos,xticklabels=names)
    axes[0].legend()
    axes[1].bar(pos,[m["seconds"] for m in results.values()],color="#bb6329")
    axes[1].set(yscale="log",ylabel="Mean fit + predict seconds per fold",xticks=pos,xticklabels=names)
    fig.savefig(OUT/"accuracy.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(1,4,figsize=(11,3),layout="constrained",sharey=True)
    for ax,(name,m) in zip(axes,results.items()):
        cm=np.asarray(m["confusion"],dtype=float)
        cm /= cm.sum(axis=1,keepdims=True)
        ax.imshow(cm,vmin=0,vmax=1,cmap="Blues")
        for (r,c),v in np.ndenumerate(cm):
            ax.text(c,r,f"{v:.2f}",ha="center",va="center",color="white" if v>.6 else "black")
        ax.set(title=name,xticks=range(3),xticklabels=CLASSES,yticks=range(3),yticklabels=CLASSES)
        ax.tick_params(axis="x",rotation=40)
    axes[0].set_ylabel("True class")
    fig.supxlabel("Predicted class")
    fig.savefig(OUT/"confusion.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    {f.__name__: f for f in (stage,encodings,symbolic,rocket,elastic,report,render)}[sys.argv[1]]()
