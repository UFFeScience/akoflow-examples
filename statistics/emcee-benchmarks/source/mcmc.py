"""Seeded ensemble-MCMC method benchmark on three synthetic targets."""
import csv
import json
import sys
from pathlib import Path

import emcee
import matplotlib.pyplot as plt
import numpy as np

out=Path("outputs")
out.mkdir(exist_ok=True)
truth=np.array([-.9594,4.294,np.log(.534)])
cov=.1*np.eye(5)+.9*np.ones((5,5))
inv=np.linalg.inv(cov)
seed=20261209


def save(name, data):
    (out/f"{name}.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


def figsave(f,name):
    f.savefig(out/f"{name}.png",dpi=140)
    plt.close(f)


def stage():
    rng=np.random.default_rng(seed)
    x=np.sort(rng.uniform(0,10,50))
    yerr=rng.uniform(.1,.6,50)
    m,b,lf=truth
    model=m*x+b
    y=model+rng.normal(size=len(x))*np.sqrt(yerr*yerr+model**2*np.exp(2*lf))
    np.savez_compressed(out/"targets.npz",x=x,y=y,yerr=yerr,truth=truth,cov=cov,means=[[-3,0],[3,0]])
    save("manifest",dict(synthetic=True,seed=seed,linear_truth=truth.tolist(),gaussian_rho=.9,mixture_means=[[-3,0],[3,0]],walkers=32,burn_in=500))
    f,ax=plt.subplots(figsize=(7,3.6),layout="constrained")
    ax.errorbar(x,y,yerr,fmt=".",label="Synthetic observation, reported error")
    ax.plot(x,model,label="True mean")
    ax.set(xlabel="x",ylabel="y",title="Synthetic regression data with unreported extra scatter")
    ax.legend();figsave(f,"inputs")


def sample(logp,start,steps,moves,offset):
    s=emcee.EnsembleSampler(32,start.shape[1],logp,moves=moves)
    s.random_state=np.random.RandomState(seed+offset).get_state()
    s.run_mcmc(start,steps)
    tau=s.get_autocorr_time(discard=500,quiet=True)
    metrics=dict(acceptance=float(np.mean(s.acceptance_fraction)),
                 tau=[float(t) if np.isfinite(t) else None for t in tau])
    return s.get_chain(discard=500),metrics


def linear(data):
    x,y,yerr=(data[k] for k in ("x","y","yerr"))
    def target(theta):
        m,b,l=theta
        if not(-5<m<2 and -5<b<12 and -5<l<1):
            return -np.inf
        fit=m*x+b
        var=yerr*yerr+fit*fit*np.exp(2*l)
        return -.5*np.sum((y-fit)**2/var+np.log(var))
    rng=np.random.default_rng(seed+1)
    start=truth+rng.normal(0,.1,(32,3))
    chains,d=sample(target,start,3000,emcee.moves.StretchMove(),1)
    flat=chains.reshape(-1,3)
    median=np.median(flat,axis=0)
    d.update(median=median.tolist(),posterior_std=np.std(flat,axis=0).tolist(),
             truth_error_std=(np.abs(median-truth)/np.std(flat,axis=0)).tolist())
    save("linear",d)
    f,ax=plt.subplots(figsize=(7,3.6),layout="constrained")
    for m,b,_ in flat[::400]:
        ax.plot(x,m*x+b,c="steelblue",alpha=.08)
    ax.errorbar(x,y,yerr,fmt=".",c="black",label="Synthetic data")
    ax.plot(x,truth[0]*x+truth[1],ls="--",label="True mean")
    ax.plot(x,median[0]*x+median[1],label="Posterior median")
    ax.set(xlabel="x",ylabel="y",title="Regression posterior mean functions");ax.legend()
    figsave(f,"linear")


def gaussian(name):
    rng=np.random.default_rng(seed+2)
    start=rng.multivariate_normal(np.zeros(5),cov,size=32)
    moves=emcee.moves.DEMove() if name.endswith("-de") else emcee.moves.StretchMove()
    chains,d=sample(lambda z:-.5*z@inv@z,start,4000,moves,2)
    flat=chains.reshape(-1,5)
    mean=np.mean(flat,axis=0)
    est=np.cov(flat,rowvar=False)
    d.update(mean=mean.tolist(),covariance=est.tolist(),max_mean_error=float(np.max(abs(mean))),
             max_cov_error=float(np.max(abs(est-cov))))
    save(name,d)


def mixture(name):
    rng=np.random.default_rng(seed+3)
    means=np.array([[-3,0],[3,0]])
    start=means[np.repeat([0,1],16)]+rng.normal(0,1,(32,2))
    moves=[(emcee.moves.DEMove(),.8),(emcee.moves.DESnookerMove(),.2)] if name.endswith("mixed") else emcee.moves.StretchMove()
    def target(z):
        a,b=-.5*np.sum((z-means)**2,axis=1)
        return np.logaddexp(a,b)
    chain,d=sample(target,start,4000,moves,3)
    left=chain[:,:,0]<0
    d.update(left_weight=float(left.mean()),sign_crossings=int(np.count_nonzero(left[1:]!=left[:-1])),
             walkers_switching=int(np.count_nonzero(np.any(left[1:]!=left[:-1],axis=0))))
    save(name,d)
    np.savez_compressed(out/f"{name}.npz",trace=chain[::10,:,0])


def report():
    names=["linear","gaussian-stretch","gaussian-de","mixture-stretch","mixture-mixed"]
    values={n:json.loads((out/f"{n}.json").read_text()) for n in names}
    l, gs, gd, ms, mm=(values[n] for n in names)
    checks=dict(linear_recovery=max(l["truth_error_std"])<=2.5,linear_acceptance=.2<=l["acceptance"]<=.7,
                linear_tau=all(t is not None and t<200 for t in l["tau"]),
                gaussian_recovery=all(d["max_mean_error"]<=.12 and d["max_cov_error"]<=.20 for d in (gs,gd)),
                gaussian_acceptance=all(.15<=d["acceptance"]<=.75 for d in (gs,gd)),
                mixture_weight=abs(mm["left_weight"]-.5)<=.1,
                mixture_tau=all(t is not None for t in mm["tau"]))
    save("validation",checks)
    save("results",values)
    with (out/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["check","passed"]);w.writerows(checks.items())
    f,axes=plt.subplots(1,3,figsize=(10,3.4),layout="constrained")
    for ax,d,title in zip(axes,[cov,gs["covariance"],gd["covariance"]],["Analytic","StretchMove","DEMove"]):
        im=ax.imshow(d,vmin=0,vmax=1.1);ax.set_title(title)
    f.colorbar(im,ax=axes,label="Covariance");figsave(f,"gaussian")
    f,axes=plt.subplots(1,2,figsize=(10,3.8),layout="constrained",sharex=True,sharey=True)
    for ax,name,title in zip(axes,names[3:],["StretchMove","DEMove + DESnookerMove"]):
        with np.load(out/f"{name}.npz") as z:trace=z["trace"]
        ax.plot(500+10*np.arange(len(trace)),trace[:,:6],lw=.6,alpha=.65)
        ax.axhline(0,c="black",ls=":",lw=.7)
        ax.set(title=f"{title}\nLeft occupancy: {values[name]['left_weight']:.1%}",xlabel="Sampler step")
    axes[0].set_ylabel("First coordinate, six walkers")
    figsave(f,"mixture")


mode=sys.argv[1]
if mode=="stage": stage()
elif mode=="report": report()
elif mode=="linear":
    with np.load(out/"targets.npz") as data:linear(data)
elif mode.startswith("gaussian-"):gaussian(mode)
elif mode.startswith("mixture-"):mixture(mode)
else: raise ValueError(mode)
