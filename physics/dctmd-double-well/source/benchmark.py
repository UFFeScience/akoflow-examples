"""Gaussian-work benchmark of the dcTMD cumulant estimator."""
import csv
import json
from pathlib import Path
import sys
import numpy as np
from scipy.constants import R

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
RT = R*300/1000
SPEEDS = (0.5, 1.0, 2.0)
SIZES = (50, 100, 200)

def emit(name, data):
    (OUT/name).write_text(json.dumps(data,indent=2)+"\n")

def stage():
    x = np.linspace(-1,1,201)
    u = 4*RT*(x*x-1)**2
    g = RT*(1.2+0.5*np.cos(np.pi*x))
    integ = RT*(1.2*(x+1)+0.5*np.sin(np.pi*x)/np.pi)
    rng = np.random.default_rng(20261209)
    pool = {}
    for v in SPEEDS:
        diss = v*integ
        z = rng.normal(size=(200,1))
        pool[str(v)] = u + diss + np.sqrt(2*RT*diss)*z
    np.savez_compressed(OUT/"ensembles.npz", x=x, u=u, gamma=g, **pool)

def fit(data, v, values):
    from dcTMD.dcTMD import WorkEstimator
    from dcTMD.storing import WorkSet
    w = WorkSet(velocity=float(v))
    w.work_ = values
    w.position_ = data["x"]+1
    w.time_ = w.position_/v
    w.names_ = np.asarray([f"trajectory-{k}" for k in range(len(values))])
    return WorkEstimator(temperature=300).fit(w)

def baseline():
    d = np.load(OUT/"ensembles.npz")
    e = fit(d,1,d["1.0"])
    e.estimate_free_energy_errors(120,mode="std",seed=20261209)
    np.savetxt(OUT/"profiles.csv",np.column_stack((d["x"],d["u"],e.W_mean_,e.dG_,
        e.W_diss_,d["gamma"],e.friction_,e.s_dG_)),delimiter=",",comments="",
        header="x_nm,exact_kj_mol,mean_work_kj_mol,dctmd_kj_mol,dissipation_kj_mol,gamma_true,gamma_est,bootstrap_sd")
    u=d["u"]
    mid=len(u)//2
    interior=slice(5,-5)
    before=abs(float(e.W_mean_[mid]-u[mid]))
    after=abs(float(e.dG_[mid]-u[mid]))
    emit("baseline.json",dict(mae_kbt=float(np.abs(e.dG_-u).mean()/RT),
        barrier_bias_reduced=float(1-after/before),
        friction_relative_mae=float(np.mean(np.abs(e.friction_[interior]-d["gamma"][interior])/d["gamma"][interior])),
        friction_min=float(e.friction_.min())))

def sweep():
    d=np.load(OUT/"ensembles.npz")
    with (OUT/"sweep.csv").open("w",newline="") as f:
        out=csv.writer(f);out.writerow(["speed_nm_ps","trajectories","rmse_kbt","median_bootstrap_sd_kbt"])
        for v in SPEEDS:
            for n in SIZES:
                e=fit(d,v,d[str(v)][:n])
                e.estimate_free_energy_errors(120,mode="std",seed=20261209)
                out.writerow([v,n,float(np.sqrt(np.mean((e.dG_-d["u"])**2))/RT),
                              float(np.median(e.s_dG_)/RT)])

def null():
    d=np.load(OUT/"ensembles.npz")
    e=fit(d,1,np.repeat(d["u"][None,:],50,axis=0))
    emit("null.json",dict(max_error_kbt=float(np.abs(e.dG_-d["u"]).max()/RT),
                          max_dissipation_kbt=float(np.abs(e.W_diss_).max()/RT)))

def report():
    b=json.loads((OUT/"baseline.json").read_text())
    z=json.loads((OUT/"null.json").read_text())
    s=np.genfromtxt(OUT/"sweep.csv",names=True,delimiter=",")
    r=s[s["speed_nm_ps"]==1]["rmse_kbt"]
    emit("validation.json",dict(checks=dict(
        free_energy=b["mae_kbt"]<=.5 and b["barrier_bias_reduced"]>=.3,
        friction=b["friction_min"]>=-1e-12 and b["friction_relative_mae"]<=.25,
        scaling=bool(np.all(np.diff(r)<=.05)),
        reversible=max(z.values())<=1e-6),baseline=b,null=z,rmse_speed_one=r.tolist()))

def render():
    import matplotlib.pyplot as plt
    d=np.load(OUT/"ensembles.npz")
    p=np.genfromtxt(OUT/"profiles.csv",names=True,delimiter=",")
    fig, ax=plt.subplots(figsize=(7,4),layout="constrained")
    for y in d["1.0"][:24]: ax.plot(d["x"],y/RT,color="#66879a",alpha=.35)
    ax.plot(d["x"],d["u"]/RT,color="#212c3d",lw=2,label="Equilibrium reference")
    ax.set(xlabel="Double-well coordinate (nm)",ylabel="Work / kBT",title="Synthetic work traces at 1 nm/ps")
    ax.legend()
    fig.savefig(OUT/"worklines.png",dpi=150)
    plt.close(fig)
    fig, axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    x=p["x_nm"]
    axes[0].plot(x,p["exact_kj_mol"]/RT,label="Exact")
    axes[0].plot(x,p["mean_work_kj_mol"]/RT,label="Mean work")
    g=p["dctmd_kj_mol"]/RT; sd=p["bootstrap_sd"]/RT
    axes[0].plot(x,g,label="dcTMD")
    axes[0].fill_between(x,g-sd,g+sd,alpha=.18,color="C2")
    axes[0].set(ylabel="Energy / kBT",title="Dissipation correction")
    axes[1].plot(x,p["gamma_true"],label="Exact")
    axes[1].plot(x,p["gamma_est"],label="dcTMD")
    axes[1].set(ylabel="Friction (kJ mol⁻¹ ps nm⁻²)",title="Position-dependent friction")
    for ax in axes:
        ax.legend()
        ax.set_xlabel("Coordinate (nm)")
    fig.savefig(OUT/"profiles.png",dpi=150)
    plt.close(fig)
    s=np.genfromtxt(OUT/"sweep.csv",names=True,delimiter=",")
    fig, axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    for v in SPEEDS:
        q=s[s["speed_nm_ps"]==v]
        for ax,col,label in zip(axes,("rmse_kbt","median_bootstrap_sd_kbt"),("RMSE / kBT","Median bootstrap SD / kBT")):
            ax.plot(q["trajectories"],q[col],marker="o",label=f"{v:g} nm/ps")
            ax.set(xlabel="Trajectory count",ylabel=label,xticks=SIZES)
    axes[0].legend()
    fig.savefig(OUT/"sweep.png",dpi=150)

if __name__=="__main__":
    globals()[sys.argv[1]]()
