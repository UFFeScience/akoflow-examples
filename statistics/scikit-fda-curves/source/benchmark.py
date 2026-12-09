"""Functional recovery benchmarks with synthetic, known targets."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import simpson
from skfda import FDataGrid
from skfda.misc.operators import LinearDifferentialOperator
from skfda.misc.regularization import L2Regularization
from skfda.preprocessing.dim_reduction import FPCA
from skfda.preprocessing.registration import FisherRaoElasticRegistration
from skfda.preprocessing.smoothing import BasisSmoother
from skfda.representation.basis import BSplineBasis, FourierBasis

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
BRANCHES=("smoothing","fpca","registration")


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def grid(y,t):
    return FDataGrid(data_matrix=y,grid_points=t)


def stage():
    rng=np.random.default_rng(42)
    t=np.linspace(0,1,101)
    m=np.sin(2*np.pi*t)+.35*np.cos(4*np.pi*t)
    truth=m+rng.normal(0,.15,(60,1))*np.sin(4*np.pi*t)
    noisy=truth+rng.normal(0,.25,truth.shape)
    modes=np.sqrt(2)*np.array([np.sin(2*np.pi*t),np.cos(2*np.pi*t),np.sin(4*np.pi*t)])
    scores=rng.normal(size=(200,3))*np.sqrt([4,1.5,.5])
    process=scores@modes+rng.normal(0,.1,(200,len(t)))
    def template(x):
        return np.exp(-.5*((x-.30)/.048)**2)+.66*np.exp(-.5*((x-.70)/.065)**2)
    warp=t[None]+rng.uniform(-.82,.82,(40,1))*np.sin(2*np.pi*t)/(2*np.pi)
    phased=rng.uniform(.85,1.15,(40,1))*template(warp)
    np.savez_compressed(OUT/"datasets.npz",t=t,truth=truth,noisy=noisy,modes=modes,process=process,
                        phased=phased,template=template(t),warps=warp)
    write("manifest",dict(seed=42,grid_length=len(t),smoothing_curves=60,fpca_curves=200,
                          registration_curves=40,mode_variances=[4,1.5,.5]))


def smoothing():
    with np.load(OUT/"datasets.npz") as d:
        t,truth,noisy=(d[k] for k in ("t","truth","noisy"))
    def stats(y):
        deriv=np.diff(y,n=2,axis=1)/(t[1]-t[0])**2
        return dict(rmse=float(np.sqrt(np.mean((truth-y)**2))),
                    roughness=float(np.mean(simpson(deriv**2,x=t[1:-1],axis=1))))
    data=dict(noisy=noisy,truth=truth,t=t)
    report={"raw":stats(noisy)}
    fd=grid(noisy,t)
    for name,basis in (("bspline",BSplineBasis(n_basis=15)),("fourier",FourierBasis(n_basis=15))):
        smoother=BasisSmoother(basis,smoothing_parameter=2e-5,
                              regularization=L2Regularization(LinearDifferentialOperator(2)),
                              return_basis=False)
        y=smoother.fit_transform(fd).data_matrix[...,0]
        data[name]=y
        report[name]=stats(y)
    np.savez(OUT/"smoothing.npz",**data)
    write("smoothing",report)


def fpca():
    with np.load(OUT/"datasets.npz") as d:
        t,modes,x=(d[k] for k in ("t","modes","process"))
    fit=FPCA(n_components=3).fit(grid(x,t))
    v=fit.components_.data_matrix[...,0].copy()
    prod=lambda a,b: simpson(a[:,None,:]*b[None,:,:],x=t,axis=-1)
    alignment=prod(v,modes)
    v*=np.where(np.diag(alignment)>=0,1,-1)[:,None]
    gram=prod(v,v)
    values=fit.explained_variance_
    ratios=fit.explained_variance_ratio_
    np.savez(OUT/"fpca.npz",t=t,modes=modes,estimated=v,ratios=ratios)
    write("fpca",dict(eigenvalues=values.tolist(),ratios=ratios.tolist(),cumulative=float(sum(ratios)),
                      gram=gram.tolist(),gram_max_error=float(np.max(abs(gram-np.eye(3)))),
                      minimum_subspace_overlap=float(np.linalg.svd(alignment,compute_uv=False)[-1])))


def registration():
    with np.load(OUT/"datasets.npz") as d:
        t,x,truth=(d[k] for k in ("t","phased","template"))
    # The template is learned from the input curves, not supplied by the generator.
    fit=FisherRaoElasticRegistration(grid_dim=7)
    y=fit.fit_transform(grid(x,t)).data_matrix[...,0]
    def peak_variance(z):
        regions=(t<=.5,t>=.5)
        return avg([np.var(t[mask][np.argmax(z[:,mask],axis=1)],ddof=1) for mask in regions])
    def mean_error(z):
        return float(np.sqrt(simpson((z.mean(axis=0)-truth)**2,x=t)))
    def avg(values):
        return float(np.mean(values))
    a,b=peak_variance(x),peak_variance(y)
    e,f=mean_error(x),mean_error(y)
    np.savez(OUT/"registration.npz",t=t,raw=x,aligned=y,truth=truth)
    write("registration",dict(peak_variance_raw=a,peak_variance_aligned=b,peak_reduction=1-b/a,
                              mean_rmse_raw=e,mean_rmse_aligned=f,mean_error_ratio=f/e))


def report():
    r={k:read(k) for k in BRANCHES}
    a,b,c=(r[k] for k in BRANCHES)
    checks={}
    for key in ("bspline","fourier"):
        checks[f"{key}_rmse"]=a[key]["rmse"]<=.6*a["raw"]["rmse"]
        checks[f"{key}_roughness"]=a[key]["roughness"]<a["raw"]["roughness"]
    vals=b["eigenvalues"]
    checks.update(fpca_explained=b["cumulative"]>=.95,fpca_ordering=vals[0]>vals[1]>vals[2]>0,
                  fpca_gram=b["gram_max_error"]<=1e-6,registration_peak=c["peak_reduction"]>=.8,
                  registration_mean=c["mean_error_ratio"]<=.5)
    write("results",r)
    write("validation",checks)
    with (OUT/"metrics.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["check","passed"])
        w.writerows(checks.items())


def render():
    with np.load(OUT/"smoothing.npz") as d:
        fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
        for ax,k in zip(axes,("bspline","fourier")):
            ax.scatter(d["t"],d["noisy"][0],color="gray",s=9,alpha=.5,label="Noisy samples")
            ax.plot(d["t"],d["truth"][0],label="Truth")
            ax.plot(d["t"],d[k][0],ls="--",label="Smoothed")
            ax.set(title=k.capitalize(),xlabel="Functional time")
            ax.legend()
        fig.savefig(OUT/"smoothing.png",dpi=150)
        plt.close(fig)
    with np.load(OUT/"fpca.npz") as d:
        fig,axes=plt.subplots(1,4,figsize=(11,3),layout="constrained")
        for j,ax in enumerate(axes[:3]):
            ax.plot(d["t"],d["modes"][j],label="True")
            ax.plot(d["t"],d["estimated"][j],ls="--",label="Estimated")
            ax.set(title=f"Mode {j+1}",xlabel="Functional time")
        axes[0].legend()
        axes[3].bar([1,2,3],d["ratios"])
        axes[3].set(xlabel="Mode",ylabel="Explained variance ratio",xticks=[1,2,3])
        fig.savefig(OUT/"fpca.png",dpi=150)
        plt.close(fig)
    with np.load(OUT/"registration.npz") as d:
        fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained",sharey=True)
        for ax,k in zip(axes,("raw","aligned")):
            ax.plot(d["t"],d[k].T,color="#6599ac",alpha=.2)
            ax.plot(d["t"],d["truth"],color="#14465c",lw=2,label="True template")
            ax.plot(d["t"],d[k].mean(axis=0),color="#c0682b",ls="--",lw=2,label="Mean")
            ax.set(title=k.capitalize(),xlabel="Functional time")
            ax.legend()
        fig.savefig(OUT/"registration.png",dpi=150)
        plt.close(fig)


if __name__=="__main__":
    {f.__name__:f for f in (stage,smoothing,fpca,registration,report,render)}[sys.argv[1]]()
