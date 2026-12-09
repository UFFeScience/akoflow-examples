"""Six harmonic ensembles with analytical reduced free energies."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from pymbar import MBAR, other_estimators

out=Path("outputs")
out.mkdir(exist_ok=True)
centers=np.arange(6)*.5
spring=np.array([1,1.2,1.5,1.8,2.2,2.5])
exact=.5*np.log(spring)
counts=np.full(6,2000)


def save(n,d):
    (out/f"{n}.json").write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")


def fig(f,n):
    f.savefig(out/f"{n}.png",dpi=145)
    plt.close(f)


def stage():
    rng=np.random.default_rng(2026)
    x=rng.normal(centers[:,None],spring[:,None]**-.5,(len(centers),counts[0]))
    u=.5*spring[:,None]*(x.ravel()-centers[:,None])**2
    np.savez_compressed(out/"samples.npz",x=x.ravel(),u=u)
    save("reference",dict(seed=2026,centers=centers.tolist(),spring=spring.tolist(),relative_f=exact.tolist(),counts=counts.tolist()))
    f,ax=plt.subplots(figsize=(8,3.6),layout="constrained")
    for i,xx in enumerate(x):
        ax.hist(xx,bins=np.linspace(-4,5,72),density=True,histtype="step",label=f"State {i}")
    ax.set(xlabel="Position",ylabel="Density",title="Independent synthetic harmonic samples");ax.legend(ncols=3)
    fig(f,"inputs")


def free(m):
    result=m.compute_free_energy_differences()
    df=result["Delta_f"][0]
    sigma=result["dDelta_f"][0]
    overlap=m.compute_overlap()["matrix"]
    err=abs(df-exact)
    save("free",dict(max_error=float(err.max()),max_standardized_error=float(np.max(err[1:]/sigma[1:])),
        overlap_row_error=float(np.max(abs(overlap.sum(axis=1)-1))),min_adjacent_overlap=float(np.diag(overlap,1).min())))
    np.savetxt(out/"overlap.csv",overlap,delimiter=",")
    f,axes=plt.subplots(1,2,figsize=(9,3.7),layout="constrained")
    i=np.arange(len(exact))
    axes[0].plot(i,exact,"k.",label="Analytic")
    axes[0].errorbar(i,df,yerr=sigma,fmt="x",label="MBAR")
    axes[0].set(xlabel="State",ylabel="Reduced free energy relative to 0");axes[0].legend()
    im=axes[1].imshow(overlap,vmin=0)
    axes[1].set(xlabel="State j",ylabel="State i",title="Overlap matrix");f.colorbar(im,ax=axes[1])
    fig(f,"free")


def estimators(m,u):
    df=[]
    for i in range(len(counts)-1):
        d=u[i+1]-u[i]
        w_f=d[counts[0]*i:counts[0]*(i+1)]
        w_r=-d[counts[0]*(i+1):counts[0]*(i+2)]
        df.append((m.f_k[i+1]-m.f_k[i],other_estimators.bar(w_f,w_r)["Delta_f"],other_estimators.exp(w_f)["Delta_f"]))
    df=np.array(df); truth=np.diff(exact)
    rmse=np.sqrt(np.mean((df-truth[:,None])**2,axis=0))
    save("estimators",dict(rmse_mbar=float(rmse[0]),rmse_bar=float(rmse[1]),rmse_exp=float(rmse[2]),mbar_bar_max_diff=float(np.max(abs(df[:,0]-df[:,1])))))
    np.savetxt(out/"estimators.csv",np.c_[truth,df],delimiter=",",header="exact,mbar,bar,forward_exp",comments="")
    f,ax=plt.subplots(figsize=(7,3.7),layout="constrained")
    for d,label in zip(df.T,("MBAR","BAR","Forward EXP")):
        ax.plot(np.arange(5),d-truth,"o-",label=label)
    ax.axhline(0,c="black",ls=":");ax.set(xlabel="Starting state of adjacent pair",ylabel="Estimate − exact");ax.legend()
    fig(f,"estimators")


def moments(m,x):
    w=m.W_nk
    first=x@w
    second=(x*x)@w
    # Histogram-based state-0 potential of mean force using normalized MBAR weights.
    bins=np.linspace(-3.5,3.5,57)
    p,_=np.histogram(x,bins=bins,weights=w[:,0])
    centers_bin=(bins[1:]+bins[:-1])/2
    valid=p>0
    y=-np.log(p[valid]);y-=y.min()
    bx=centers_bin[valid]
    # The raw histogram maximum is reported without fitting to the known potential.
    save("moments",dict(mean_max_error=float(np.max(abs(first-centers))),
        second_max_error=float(np.max(abs(second-centers**2-1/spring))),pmf_min_x=float(bx[np.argmin(y)])))
    np.savetxt(out/"pmf.csv",np.c_[bx,y,.5*bx*bx],delimiter=",",header="position,mbar_pmf,exact_potential",comments="")
    f,ax=plt.subplots(figsize=(7,3.7),layout="constrained")
    ax.plot(bx,y,".-",label="MBAR-weighted histogram")
    ax.plot(bx,.5*bx*bx,"--",label="Analytic")
    ax.set(xlabel="Position",ylabel="Reduced PMF relative to minimum",title="Reweighted state 0 density");ax.legend()
    fig(f,"pmf")


def report():
    d={n:json.loads((out/f"{n}.json").read_text()) for n in ("free","estimators","moments")}
    f,e,m=d.values()
    save("results",d)
    save("validation",dict(free_energy=f["max_error"]<=.08,standardized_residual=f["max_standardized_error"]<=3.5,
         overlap_rows=f["overlap_row_error"]<=1e-10,adjacent_overlap=f["min_adjacent_overlap"]>=.15,
         mbar_vs_exp=e["rmse_mbar"]<=e["rmse_exp"],bar_vs_exp=e["rmse_bar"]<=e["rmse_exp"],
         mbar_bar_agreement=e["mbar_bar_max_diff"]<=.05,reweighted_mean=m["mean_max_error"]<=.08,
         reweighted_second=m["second_max_error"]<=.20,pmf_minimum=abs(m["pmf_min_x"])<=.25))


mode=sys.argv[1]
if mode=="stage":stage()
elif mode=="report":report()
else:
    with np.load(out/"samples.npz") as d:
        u,x=d["u"],d["x"]
    m=MBAR(u,counts)
    if mode=="free":free(m)
    elif mode=="estimators":estimators(m,u)
    elif mode=="moments":moments(m,x)
    else:raise ValueError(mode)
