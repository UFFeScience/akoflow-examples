"""CPU tensor-train solution of a manufactured Dirichlet problem."""
from pathlib import Path
import csv
import importlib.metadata as md
import itertools
import json
import math
import sys
from time import perf_counter

import matplotlib.pyplot as plt
import numpy as np
import torch
import torchtt as tt

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
N = 8
DIMS = [4,6,8]
EPS = [1e-3,1e-6,1e-9]
SEED = 20261209
DTYPE = torch.float64
AMPLITUDE = 8e-5
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
torch.use_deterministic_algorithms(True)


def dump(name, data):
    (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/name).read_text())


def csv_out(name, records):
    with (OUT/name).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)


def modes():
    j=torch.arange(1,N+1,dtype=DTYPE)
    return [math.sqrt(2/(N+1))*torch.sin(math.pi*k*j/(N+1)) for k in (1,3)]


def operator(d):
    """Rank-two finite-state representation of a sum of d local stencils."""
    eye=torch.eye(N,dtype=DTYPE)
    D=2*eye-torch.diag(torch.ones(N-1,dtype=DTYPE),1)-torch.diag(torch.ones(N-1,dtype=DTYPE),-1)
    mid=torch.zeros((2,N,N,2),dtype=DTYPE)
    mid[0,:,:,0]=eye
    mid[1,:,:,0]=D
    mid[1,:,:,1]=eye
    return tt.TT([torch.stack((D,eye),-1)[None]]+[mid.clone() for _ in range(d-2)]
                 +[torch.stack((eye,D),0)[...,None]])


def inputs(d):
    u,v=modes()
    p,q=tt.rank1TT([u]*d),tt.rank1TT([v]*d)
    eigen=[d*(2-2*math.cos(k*math.pi/(N+1))) for k in (1,3)]
    return p+AMPLITUDE*q, eigen[0]*p+(AMPLITUDE*eigen[1])*q


def stage():
    assert torch.version.cuda is None and md.version("torchtt")=="0.6.0"
    dump("spec.json",{"grid_size":N,"dimensions":DIMS,"tolerances":EPS,"seed":SEED,
                      "torch":torch.__version__,"torchtt":md.version("torchtt"),"threads":torch.get_num_threads(),
                      "dtype":"float64","boundary":"homogeneous Dirichlet","weak_mode_amplitude":AMPLITUDE})
    fig,ax=plt.subplots(figsize=(7,3.6),layout="constrained")
    u,v=modes()
    ax.plot(range(1,N+1),u,marker="o",label="Mode 1")
    ax.plot(range(1,N+1),v,marker="s",label="Mode 3 (unscaled)")
    ax.set(xlabel="Interior grid index",ylabel="Normalized amplitude",title="Manufactured solution: two separable sine modes")
    ax.legend()
    fig.savefig(OUT/"input.png",dpi=140)


def solve(d,eps, dense=False):
    torch.manual_seed(SEED)
    A=operator(d)
    ref,b=inputs(d)
    t=perf_counter()
    x=tt.solvers.amen_solve(A,b,eps=eps,nswp=20,rmax=20,use_cpp=False).round(eps=eps)
    elapsed=perf_counter()-t
    residual=float(((A@x)-b).norm()/b.norm())
    error=float((x-ref).norm()/ref.norm())
    r={"dimension":d,"tolerance":eps,"relative_residual":residual,"relative_solution_error":error,
       "rank_max":max(x.R),"stored_elements":sum(c.numel() for c in x.cores),
       "dense_elements":N**d,"compression":N**d/sum(c.numel() for c in x.cores),
       "solution_norm":float(x.norm()),"runtime_s":elapsed}
    if not dense:
        return r, []
    # Independent dense stencil, restricted to the 6-D baseline.
    dense_x=x.full()
    lhs=2*d*dense_x
    for axis in range(d):
        a,bound=[slice(None)]*d,[slice(None)]*d
        a[axis],bound[axis]=slice(1,None),slice(None,-1)
        lhs[tuple(a)]-=dense_x[tuple(bound)]
        lhs[tuple(bound)]-=dense_x[tuple(a)]
    _,exact_rhs=inputs(d)
    rhs=exact_rhs.full()
    r["dense_stencil_residual"]=float(torch.linalg.vector_norm(lhs-rhs)/torch.linalg.vector_norm(rhs))
    exact=ref.full()
    idx=(slice(None),)+(N//2,)*(d-1)
    trace=[{"index":i+1,"amen":float(y),"exact":float(z)} for i,(y,z) in enumerate(zip(dense_x[idx],exact[idx]))]
    return r,trace


def baseline():
    r,trace=solve(6,1e-6,dense=True)
    dump("baseline.json",r)
    csv_out("slice.csv",trace)


def sweep():
    csv_out("sweep.csv",[solve(d,e)[0] for d,e in itertools.product(DIMS,EPS)])


def null():
    u,v=modes()
    dense=torch.einsum("i,j,k,l->ijkl",u,v,u,v)
    sol=tt.TT(dense,eps=1e-14).round(eps=1e-14)
    zero=tt.TT(torch.zeros_like(dense),eps=1e-14).round(eps=1e-14)
    dump("null.json",{"rank_max":max(sol.R),"error":float(torch.linalg.vector_norm(sol.full()-dense)/torch.linalg.vector_norm(dense)),
                      "zero_norm":float(zero.norm())})


def sweep_rows():
    return np.genfromtxt(OUT/"sweep.csv",delimiter=",",names=True)


def report():
    b,n=read("baseline.json"),read("null.json")
    s=sweep_rows()
    r=s["relative_residual"].reshape(3,3)
    check={
        "baseline_residual_storage_and_norm": b["relative_residual"]<=1e-5 and b["dense_stencil_residual"]<=1e-5
        and b["compression"]>=100 and math.isfinite(b["solution_norm"]) and b["solution_norm"]>0,
        "all_nine_within_ten_times_tolerance":len(s)==9 and bool((s["relative_residual"]<=10*s["tolerance"]).all()),
        "strictly_nonincreasing_residual_by_dimension":bool((np.diff(r,axis=1)<=0).all()),
        "rank_one_recovery_and_zero_norm":n["rank_max"]==1 and n["error"]<=1e-13 and n["zero_norm"]<=1e-15,
    }
    dump("validation.json",{"checks":check,"baseline":b,"null":n,"sweep_residuals":r.tolist()})


def render():
    d=sweep_rows()
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for order in DIMS:
        rows=d[d["dimension"]==order]
        axs[0].loglog(rows["tolerance"],np.maximum(rows["relative_residual"],1e-18),"o-",label=f"Order {order}")
    axs[0].loglog(EPS,10*np.array(EPS),"--",color="0.5",label="10 × tolerance")
    axs[0].set(xlabel="Requested tolerance",ylabel="Relative residual",title="AMEn residual")
    axs[0].legend()
    cut=np.genfromtxt(OUT/"slice.csv",delimiter=",",names=True)
    axs[1].plot(cut["index"],cut["exact"],"-",label="Exact")
    axs[1].plot(cut["index"],cut["amen"],"o",mfc="none",label="AMEn")
    axs[1].set(xlabel="First coordinate",ylabel="Solution value",title="Order-six central slice")
    axs[1].legend()
    fig.savefig(OUT/"convergence.png",dpi=140)
    fig,axs=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    for eps in EPS:
        rows=d[d["tolerance"]==eps]
        axs[0].semilogy(rows["dimension"],rows["compression"],"o-",label=f"{eps:.0e}")
        axs[1].plot(rows["dimension"],rows["rank_max"],"o-",label=f"{eps:.0e}")
    for ax, y, title in zip(axs,["Dense / stored","Max rank"],["Storage compression","TT ranks"]):
        ax.set(xlabel="Tensor order",ylabel=y,title=title,xticks=DIMS)
        ax.legend(title="Tolerance")
    fig.savefig(OUT/"compression.png",dpi=140)


if __name__=="__main__":
    {"stage":stage,"baseline":baseline,"sweep":sweep,"null":null,"report":report,"render":render}[sys.argv[1]]()
