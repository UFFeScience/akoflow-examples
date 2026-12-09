"""Synthetic diffraction, CMA-ES fitting, and seeded posterior sampling."""
import csv
import itertools
import json
from pathlib import Path
import sys

import corner
from deap import base, cma
import emcee
import matplotlib.pyplot as plt
import numpy as np
from cdsaxs.simulations.stacked_trapezoid import StackedTrapezoidSimulation

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
TRUTH=np.array([23.,39.,79.])
LOW=np.array([17.,31.,70.])
HIGH=np.array([28.,47.,86.])
NAMES=("Height (nm)","Bottom width (nm)","Sidewall angle (°)")
ETA=(.01,.05,.10)
BUDGETS=(30,60,100)
SEED=202607559
PITCH=100.
ORDERS=np.arange(1,7)
QZ=np.linspace(.024,.51,34)
SHAPE=(len(ORDERS),len(QZ))
QY=np.repeat(2*np.pi*ORDERS/PITCH,len(QZ))
SIM=StackedTrapezoidSimulation(qys=QY,qzs=np.tile(QZ,len(ORDERS)),use_gpu=False)


def model(theta,contrast=1.):
    h,w,angle=theta
    z=np.deg2rad(angle)
    return SIM.simulate_diffraction({"heights":[h],"langles":[z],"rangles":[z],"y_start":-w/2,
                                    "bot_cd":w,"dwx":.12,"dwz":.14,"i0":contrast**2,"bkg_cste":0.})


def write_json(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


def read_json(name):
    return json.loads((OUT/name).read_text())


def table(name,headers,rows):
    with (OUT/name).open("w",newline="") as f:
        out=csv.writer(f)
        out.writerow(headers)
        out.writerows(rows)


def read_table(name):
    return np.genfromtxt(OUT/name,delimiter=",",names=True)


def stage():
    exact=model(TRUTH)
    assert np.isfinite(exact).all() and (exact>=0).all()
    scale=exact+.025*exact.max()
    noise=np.random.default_rng(SEED).standard_normal(exact.size)
    table("input.csv",["order","q_inplane","q_vertical","noiseless","sigma_scale","standard_noise"],
          zip(np.repeat(ORDERS,len(QZ)),QY,np.tile(QZ,len(ORDERS)),exact,scale,noise))
    write_json("spec.json",{"height_nm":23.,"bottom_width_nm":39.,"sidewall_deg":79.,"pitch_nm":PITCH,
                           "seed":SEED,"orders":ORDERS.tolist(),"noise":list(ETA),"budgets":list(BUDGETS)})
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    im=ax.pcolormesh(QZ,ORDERS,np.log10(np.maximum(exact.reshape(SHAPE),.001)),cmap="magma",shading="auto")
    ax.set(xlabel="Vertical q (nm⁻¹)",ylabel="In-plane Bragg order",title="Synthetic input scattering pattern")
    fig.colorbar(im,ax=ax,label="log₁₀ intensity")
    fig.savefig(OUT/"input.png",dpi=145)


def observations(eta):
    d=read_table("input.csv")
    sigma=eta*d["sigma_scale"]
    return d["noiseless"]+sigma*d["standard_noise"],sigma


class Fitness(base.Fitness):
    weights=(-1.,)


class Individual(list):
    def __init__(self, vector):
        super().__init__(vector)
        self.fitness=Fitness()


def fit_path(y,sigma,budgets):
    np.random.seed(SEED+13)
    strategy=cma.Strategy(centroid=[.4,.55,.49],sigma=.16,lambda_=14)
    best=(float("inf"),None)
    results={}
    for step in range(1,max(budgets)+1):
        pop=strategy.generate(Individual)
        for p in pop:
            q=LOW+(HIGH-LOW)*np.asarray(p)
            chi=float(np.sum(((model(q)-y)/sigma)**2)) if np.all((q>=LOW)&(q<=HIGH)) else 1e16
            if np.isfinite(chi) and chi<best[0]:
                best=(chi,q.copy())
            p.fitness.values=(chi if np.isfinite(chi) else 1e16,)
        strategy.update(pop)
        if step in budgets:
            results[step]=best
    return results


def posterior(y,sigma,centre,budget):
    # Whiten the local parameters using a finite-difference information matrix.
    delta=np.eye(3)*.001
    deriv=np.column_stack([(model(centre+e)-model(centre-e))/(2*e[i])/sigma for i,e in enumerate(delta)])
    transform=np.linalg.cholesky(np.linalg.inv(deriv.T@deriv+np.eye(3)*1e-12))
    def logprob(z):
        x=centre+transform@z
        if np.any(x<LOW) or np.any(x>HIGH):
            return -np.inf
        v=-.5*np.sum(((model(x)-y)/sigma)**2)
        return v if np.isfinite(v) else -np.inf
    rng=np.random.RandomState(SEED+101)
    sampler=emcee.EnsembleSampler(16,3,logprob)
    sampler.random_state=rng.get_state()
    p0=rng.normal(size=(16,3))
    sampler.run_mcmc(p0,budget,progress=False)
    samples=centre+sampler.get_chain(discard=budget//3,flat=True)@transform.T
    return samples,float(np.mean(sampler.acceptance_fraction))


def baseline():
    y,sigma=observations(.01)
    chi,best=fit_path(y,sigma,[100])[100]
    samples,acc=posterior(y,sigma,best,220)
    q=np.quantile(samples,[.025,.5,.975],axis=0)
    write_json("baseline.json",{"optimum":best.tolist(),"posterior_interval_95":q.tolist(),
                               "reduced_chi_squared":chi/(y.size-3),"acceptance_fraction":acc,
                               "truth":TRUTH.tolist(),"truth_in_marginal_interval":bool(np.all((q[0]<=TRUTH)&(TRUTH<=q[2])))})
    table("posterior.csv",["height_nm","width_nm","angle_deg"],samples)
    table("fit.csv",["order","q_vertical","observed","sigma","fitted"],
          zip(np.repeat(ORDERS,len(QZ)),np.tile(QZ,len(ORDERS)),y,sigma,model(best)))


def sweep():
    rows=[]
    for eta in ETA:
        y,sigma=observations(eta)
        opt=fit_path(y,sigma,BUDGETS)
        for budget in BUDGETS:
            chi,best=opt[budget]
            samples,acc=posterior(y,sigma,best,budget)
            uncertainty=np.std(samples,axis=0,ddof=1)
            rmse=np.sqrt(np.mean(((np.median(samples,axis=0)-TRUTH)/TRUTH)**2))
            rows.append((eta,budget,chi/(y.size-3),rmse,*uncertainty,acc))
    table("sweep.csv",["noise","budget","reduced_chi_squared","relative_parameter_rmse","sd_height","sd_width","sd_angle","acceptance"],rows)


def null():
    signal=model(TRUTH,contrast=0.)
    write_json("null.json",{"max_absolute_intensity":float(np.max(np.abs(signal))),"grid_points":int(signal.size),
                          "contrast":0.,"background":0.})


def report():
    b,n=read_json("baseline.json"),read_json("null.json")
    s=read_table("sweep.csv")
    err=np.abs(np.array(b["optimum"])-TRUTH)
    chi=s["reduced_chi_squared"].reshape(3,3)
    monotone=all((np.diff(s[key].reshape(3,3),axis=0)>=0).all() for key in ("sd_height","sd_width","sd_angle"))
    checks={
        "height_width_within_3_percent_and_angle_within_1p5_deg":bool((err[:2]/TRUTH[:2]<=.03).all() and err[2]<=1.5),
        "truth_inside_all_three_marginal_95_percent_intervals":b["truth_in_marginal_interval"],
        "posterior_sd_increases_with_noise":bool(monotone),
        "fit_residual_nonincreasing_with_budget":bool((np.diff(chi,axis=1)<=1e-12).all()),
        "all_nine_sweep_cells_finite":len(s)==9 and bool(all(np.isfinite(s[key]).all() for key in s.dtype.names)),
        "zero_contrast_vanishes":n["max_absolute_intensity"]<=1e-12,
    }
    write_json("validation.json",{"checks":checks,"baseline":b,"null":n})


def polygon(p):
    h,w,angle=p
    edge=h/np.tan(np.deg2rad(angle))
    return [-w/2,w/2,w/2-edge,-w/2+edge,-w/2],[0,0,h,h,0]


def render():
    b=read_json("baseline.json")
    s=read_table("fit.csv")
    fig,ax=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for val,label,style in [(TRUTH,"True profile","-"),(b["optimum"],"CMA-ES fit","--")]:
        ax[0].plot(*polygon(val),style,label=label)
    ax[0].set(xlabel="In-plane coordinate (nm)",ylabel="Height (nm)",aspect="equal",title="Recovered trapezoid")
    ax[0].legend()
    for j in (1,2,4):
        r=s[s["order"]==j]
        line=ax[1].semilogy(r["q_vertical"],np.maximum(r["fitted"],.001),label=f"Order {j} fit")[0]
        ax[1].scatter(r["q_vertical"],np.where(r["observed"]>0,r["observed"],np.nan),s=8,color=line.get_color())
    ax[1].set(xlabel="Vertical q (nm⁻¹)",ylabel="Intensity",title="Observed points and fit")
    ax[1].legend()
    fig.savefig(OUT/"profile.png",dpi=145)
    p=read_table("posterior.csv")
    fig=corner.corner(np.column_stack([p[k] for k in p.dtype.names]),labels=NAMES,truths=TRUTH,
                      show_titles=True,quantiles=[.025,.5,.975],title_fmt=".3f")
    fig.savefig(OUT/"posterior.png",dpi=135)
    s=read_table("sweep.csv")
    fig,axs=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    for ax,field,label in zip(axs,["relative_parameter_rmse","sd_height"],["Relative parameter RMSE","Height posterior SD (nm)"]):
        vals=s[field].reshape(3,3)
        im=ax.imshow(vals,cmap="YlGnBu",alpha=.68)
        for i,j in itertools.product(range(3),repeat=2):
            ax.text(j,i,f"{vals[i,j]:.3g}",ha="center",va="center")
        ax.set(xticks=range(3),xticklabels=BUDGETS,yticks=range(3),yticklabels=["1%","5%","10%"],
               xlabel="CMA generations / posterior steps",ylabel="Relative noise",title=label)
        fig.colorbar(im,ax=ax)
    fig.savefig(OUT/"sweep.png",dpi=145)


if __name__=="__main__":
    {"stage":stage,"baseline":baseline,"sweep":sweep,"null":null,"report":report,"render":render}[sys.argv[1]]()
