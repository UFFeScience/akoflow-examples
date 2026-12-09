"""Sparse elliptic benchmarks with true residuals and hierarchy metrics."""
import csv
import json
from pathlib import Path
import sys
from time import perf_counter

import matplotlib.pyplot as plt
import numpy as np
import pyamg
from pyamg.gallery import diffusion_stencil_2d, linear_elasticity, poisson, stencil_grid
from scipy.sparse.linalg import cg

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
SIZES=(64,128,256)
TASKS=tuple(f"poisson{n}" for n in SIZES)+("diffusion","elasticity")


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def stage():
    write("manifest",dict(seed=42,pyamg=pyamg.__version__,poisson=list(SIZES),diffusion_grid=128,
                          elasticity_grid=64,epsilon=1e-3,theta=float(np.pi/6),rtol=1e-10))


def solve(a,b,tol,method=None):
    norm=np.linalg.norm(b)
    history=[1.]
    start=perf_counter()
    ml=method() if method else None
    setup=perf_counter()-start
    start=perf_counter()
    x,info=cg(a,b,rtol=tol,atol=0,maxiter=100 if ml else 500,
              M=ml.aspreconditioner(cycle="V") if ml else None,
              callback=lambda x: history.append(float(np.linalg.norm(b-a@x)/norm)))
    seconds=perf_counter()-start
    metrics=dict(residual=float(np.linalg.norm(b-a@x)/norm),iterations=len(history)-1,
                 info=int(info),setup_seconds=setup,solve_seconds=seconds,solution_norm=float(np.linalg.norm(x)),
                 operator_complexity=float(ml.operator_complexity()) if ml else None,
                 levels=[dict(unknowns=level.A.shape[0],nonzeros=level.A.nnz) for level in ml.levels] if ml else [],
                 history=history)
    return metrics,x


def branch(name):
    cfg=read("manifest")
    rng=np.random.default_rng(cfg["seed"])
    np.random.seed(cfg["seed"])
    if name.startswith("poisson"):
        n=int(name[7:])
        a=poisson((n,n),format="csr")
        methods={"SA-CG":lambda:pyamg.smoothed_aggregation_solver(a),"CG":None}
    elif name=="diffusion":
        n=cfg["diffusion_grid"]
        a=stencil_grid(diffusion_stencil_2d(cfg["epsilon"],cfg["theta"]),(n,n),format="csr")
        methods={"RS-CG":lambda:pyamg.ruge_stuben_solver(a),
                 "Evolution-SA-CG":lambda:pyamg.smoothed_aggregation_solver(a,strength="evolution")}
    else:
        n=cfg["elasticity_grid"]
        a,B=linear_elasticity((n,n),format="bsr")
        methods={"Rigid-mode SA-CG":lambda:pyamg.smoothed_aggregation_solver(a,B=B),
                 "Constant SA-CG":lambda:pyamg.smoothed_aggregation_solver(a,B=np.ones((a.shape[0],1)))}
    b=rng.normal(size=a.shape[0])
    results={}
    for idx,(label,method) in enumerate(methods.items()):
        results[label],x=solve(a,b,cfg["rtol"],method)
        if name=="elasticity" and idx==0:
            np.save(OUT/"displacement.npy",x.reshape(n,n,2))
    write(name,results)


def report():
    runs={name:read(name) for name in TASKS}
    checks={}
    for n in SIZES:
        r=runs[f"poisson{n}"]["SA-CG"]
        checks[f"poisson_{n}"]=r["residual"]<=1e-10 and r["iterations"]<=20
    last=runs["poisson256"]
    checks["poisson_mesh_independence"]=last["SA-CG"]["iterations"]-runs["poisson64"]["SA-CG"]["iterations"]<=4
    checks["poisson_iteration_ratio"]=last["CG"]["iterations"]>=5*last["SA-CG"]["iterations"]
    for label,r in runs["diffusion"].items():
        checks[label]=r["residual"]<=1e-10 and r["iterations"]<=25 and r["operator_complexity"]<=3.5
    e=runs["elasticity"]
    a,b=e["Rigid-mode SA-CG"],e["Constant SA-CG"]
    checks["elasticity_residual"]=a["residual"]<=1e-10 and a["iterations"]<=30
    checks["elasticity_iteration_reduction"]=a["iterations"]<=.7*b["iterations"]
    write("validation",checks)
    write("results",{k:{m:{a:b for a,b in r.items() if a!="history"} for m,r in v.items()} for k,v in runs.items()})
    with (OUT/"convergence.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["problem","solver","iteration","true_relative_residual"])
        for name,solvers in runs.items():
            for method,r in solvers.items():
                w.writerows((name,method,i,value) for i,value in enumerate(r["history"]))


def curves(ax,runs):
    for name,r in runs.items():
        ax.semilogy(r["history"],label=name)
    ax.axhline(1e-10,color="gray",ls=":",label="Target")
    ax.set(xlabel="CG iteration",ylabel="True relative residual")
    ax.legend()


def render():
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    runs=[read(f"poisson{n}") for n in SIZES]
    curves(axes[0],runs[-1])
    axes[0].set_title("256 × 256 Poisson")
    for method in ("SA-CG","CG"):
        axes[1].semilogy(SIZES,[r[method]["iterations"] for r in runs],"o-",label=method)
    axes[1].set(xlabel="Nodes per axis",ylabel="Iterations (CG capped at 500)")
    axes[1].legend()
    fig.savefig(OUT/"poisson.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    runs=read("diffusion")
    curves(axes[0],runs)
    axes[1].bar(list(runs),[r["operator_complexity"] for r in runs.values()])
    axes[1].axhline(3.5,color="gray",ls=":")
    axes[1].set_ylabel("Operator complexity")
    fig.savefig(OUT/"diffusion.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    curves(axes[0],read("elasticity"))
    image=axes[1].imshow(np.linalg.norm(np.load(OUT/"displacement.npy"),axis=-1),origin="lower",cmap="magma")
    axes[1].set(title="Displacement magnitude",xlabel="Grid column",ylabel="Grid row")
    fig.colorbar(image,ax=axes[1])
    fig.savefig(OUT/"elasticity.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    name=sys.argv[1]
    if name in TASKS:
        branch(name)
    else:
        {"stage":stage,"report":report,"render":render}[name]()
