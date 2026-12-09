"""Benchmark ASGL penalties with pinned upstream fixtures and a noise control."""
import csv
import json
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
from asgl import Regressor
from sklearn.metrics import log_loss,mean_pinball_loss,mean_squared_error
from sklearn.model_selection import KFold,StratifiedKFold,train_test_split

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
DATA=Path("/opt/asgl-reference/tests")
MODES=("lasso","gl","sgl","asgl")
TAUS=(.25,.5,.75)
LAMBDAS=(.001,.01,.1,.5,1.)
GROUP=np.array([1,2,2,3,3,3,4,5,5,5])

def dump(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")

def artifact(name):
    local=OUT/name
    if local.exists():
        return local
    found=sorted(Path("inputs").rglob(name))
    if len(found)!=1:
        raise ValueError(f"Expected one {name}: {found}")
    return found[0]

def rows(name,data):
    with (OUT/name).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)

def fixture(logit=False):
    data=np.loadtxt(DATA/("data_logit.csv" if logit else "data.csv"),delimiter=",")
    x,y=data[:,:-1],data[:,-1]
    return x,y.astype(int) if logit else y

def fit(x,y,group,model,penalty,lam,tau=.5):
    est=Regressor(model=model,penalization=penalty,lambda1=lam,quantile=tau,solver="CLARABEL")
    return est.fit(x,y,group) if penalty in ("gl","sgl","asgl") else est.fit(x,y)

def sparsity(model,group):
    beta=np.asarray(model.coef_).ravel()
    nonzero=abs(beta)>1e-6
    return int(nonzero.sum()),int(len(np.unique(group[nonzero]))),float(abs(beta).sum())

def score(model,x,y,kind,tau=.5):
    if kind=="logit":
        return float(log_loss(y,model.predict_proba(x),labels=[0,1]))
    yhat=model.predict(x)
    if kind=="qr":
        return float(mean_pinball_loss(y,yhat,alpha=tau))
    return float(mean_squared_error(y,yhat))

if __name__=="__main__":
    phase=sys.argv[1]
    if phase=="prepare":
        rng=np.random.default_rng(42)
        x=rng.normal(size=(200,40));y=rng.normal(size=200)
        np.savez_compressed(OUT/"noise.npz",x=x,y=y,group=np.repeat(np.arange(8),5))
        dump("design.json",dict(seed=42,fixture_rows=[len(fixture()[1]),len(fixture(True)[1])],
                                quantiles=TAUS,lambdas=LAMBDAS,penalties=MODES,folds=5))
    elif phase=="baseline":
        rr=[]
        for kind in ("lm","qr","logit"):
            x,y=fixture(kind=="logit")
            cv=StratifiedKFold(5,shuffle=True,random_state=42) if kind=="logit" else KFold(5,shuffle=True,random_state=42)
            for pen in MODES:
                for j,(a,b) in enumerate(cv.split(x,y)):
                    model=fit(x[a],y[a],GROUP,kind,pen,.1)
                    nf,ng,norm=sparsity(model,GROUP)
                    rr.append(dict(model=kind,penalty=pen,fold=j+1,loss=score(model,x[b],y[b],kind),
                                   active_features=nf,active_groups=ng,l1=norm))
        rows("canonical.csv",rr)
    elif phase=="sweep":
        x,y=fixture()
        a,b,c,d=train_test_split(x,y,test_size=.3,random_state=42)
        rr=[]
        for pen in MODES:
            for lam in LAMBDAS:
                fitted=[fit(a,c,GROUP,"qr",pen,lam,tau) for tau in TAUS]
                predictions=np.vstack([m.predict(b) for m in fitted])
                crossings=float(np.mean((np.diff(predictions,axis=0)<-1e-8).any(axis=0)))
                for tau,m in zip(TAUS,fitted):
                    nf,ng,norm=sparsity(m,GROUP)
                    rr.append(dict(penalty=pen,lam=lam,tau=tau,pinball=score(m,b,d,"qr",tau),l1=norm,
                                   active_features=nf,active_groups=ng,crossing_fraction=crossings))
        rows("sweep.csv",rr)
    elif phase=="null":
        with np.load(artifact("noise.npz")) as data:
            x,y,group=(data[k] for k in ("x","y","group"))
        rr=[]
        for pen in MODES:
            m=fit(x,y,group,"lm",pen,1.)
            nf,ng,norm=sparsity(m,group)
            rr.append(dict(penalty=pen,active_features=nf,active_groups=ng,l1=norm,zero_fraction=1-nf/len(group)))
        xml=Path("/tmp/asgl-junit.xml")
        with (OUT/"upstream-tests.log").open("w") as log:
            result=subprocess.run([sys.executable,"-m","pytest","-q","-p","no:cacheprovider",
                                   f"--junitxml={xml}",str(DATA/"test_skmodels.py"),str(DATA/"test_leakage.py")],
                                  stdout=log,stderr=subprocess.STDOUT)
        suites=ElementTree.parse(xml).findall(".//testsuite") if xml.exists() else []
        counts={k:sum(int(s.get(k,0)) for s in suites) for k in ("tests","failures","errors","skipped")}
        dump("null.json",dict(noise=rr,tests=counts,pytest_exit=result.returncode))
    elif phase in ("report","render"):
        def read(name):
            with artifact(name).open() as f:
                return list(csv.DictReader(f))
        canonical,sweep=read("canonical.csv"),read("sweep.csv")
        null=json.loads(artifact("null.json").read_text())
        losses={kind:{p:float(np.mean([float(r["loss"]) for r in canonical if r["model"]==kind and r["penalty"]==p]))
                     for p in MODES} for kind in ("lm","qr","logit")}
        active={kind:{p:float(np.mean([float(r["active_features"]) for r in canonical if r["model"]==kind and r["penalty"]==p]))
                     for p in MODES} for kind in ("lm","qr","logit")}
        median={p:[float(r["l1"]) for r in sweep if r["penalty"]==p and float(r["tau"])==.5] for p in MODES}
        if phase=="report":
            checks=dict(canonical_finite=len(canonical)==60 and all(np.isfinite(float(r["loss"])) for r in canonical),
                        asgl_sparse=all(0<active[k]["asgl"]<10 for k in ("lm","qr","logit")),
                        comparable_error=all(losses[k]["asgl"]<=1.05*losses[k]["lasso"] for k in ("lm","qr")),
                        monotonic_l1=all(bool((np.diff(v)<=1e-5).all()) for v in median.values()),
                        noise_shrunken=min(r["zero_fraction"] for r in null["noise"])>=.9,
                        upstream_tests=null["pytest_exit"]==0 and null["tests"]["tests"]>0)
            dump("validation.json",dict(checks=checks,losses=losses,active=active,noise=null["noise"],
                                        upstream_tests=null["tests"],median_l1=median))
        else:
            import matplotlib.pyplot as plt
            x,y=fixture()
            fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
            z=(x-x.mean(axis=0))/np.maximum(x.std(axis=0),1e-12)
            im=axes[0].imshow(z,aspect="auto",cmap="coolwarm")
            fig.colorbar(im,ax=axes[0])
            axes[0].set(title="Standardized continuous fixture predictors",xlabel="Feature",ylabel="Row")
            axes[1].plot(np.sort(y))
            axes[1].set(title="Continuous fixture response",xlabel="Sorted row",ylabel="Response")
            fig.savefig(OUT/"input.png",dpi=145)
            plt.close(fig)
            fig,axes=plt.subplots(1,3,figsize=(11,4),layout="constrained")
            for ax,kind,title in zip(axes,losses,("Linear MSE","Median pinball loss","Logistic log loss")):
                ax.scatter([active[kind][p] for p in MODES],[losses[kind][p] for p in MODES])
                for p in MODES:
                    ax.annotate(p,(active[kind][p],losses[kind][p]),xytext=(3,3),textcoords="offset points")
                ax.set(title=title,xlabel="Average active features",ylabel="5-fold held-out loss")
            fig.savefig(OUT/"canonical.png",dpi=145)
            plt.close(fig)
            fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
            for p in MODES:
                axes[0].semilogx(LAMBDAS,median[p],"o-",label=p)
                axes[1].semilogx(LAMBDAS,[float(r["crossing_fraction"]) for r in sweep if r["penalty"]==p and float(r["tau"])==.5],"o-",label=p)
            axes[0].set(title="Median regression regularization path",xlabel="Penalty strength",ylabel="L1 coefficient norm")
            axes[0].legend()
            axes[1].set(title="Quantile crossing",xlabel="Penalty strength",ylabel="Fraction of held-out cases")
            fig.savefig(OUT/"sweep.png",dpi=145)
            plt.close(fig)
    else:
        raise ValueError(phase)
