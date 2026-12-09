"""Single-burst cosmic microwave background spectral distortion benchmark."""
import csv
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from spectroxide import solve, run_sweep

OUT=Path("outputs")
ROOT=Path("/opt/spectroxide")
Z=(5e3,2e4,1e5,5e5,1.5e6,3e6)
BASE=3e5
ENERGY=1e-5
END=1e3

def source(name):
    p=OUT/name
    if p.is_file():
        return p
    matches=list(Path("inputs").rglob(name))
    if len(matches)!=1:
        raise FileNotFoundError(f"Expected one {name}: {matches}")
    return matches[0]

def dump(name,obj):
    (OUT/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")

def csv_out(name,rows):
    with (OUT/name).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def prepare():
    binary=ROOT/"target/release/spectroxide"
    version=subprocess.check_output([binary,"physics-hash"],text=True).strip()
    dump("design.json",dict(physics_revision=version,upstream_commit="99b611719767cf1ac62853148cfb8be0022c449e",
                            redshifts=Z,baseline_z=BASE,delta_rho=ENERGY,z_end=END,
                            x_window=[.1,20.0]))

def pde(z, energy):
    return solve(injection={"type":"single_burst","z_h":z},
                 delta_rho=energy,z_end=END,project_root=ROOT,timeout=900)

def read_csv(name):
    with source(name).open(newline="") as handle:
        return list(csv.DictReader(handle))

def baseline():
    result=pde(BASE,ENERGY)
    x=np.asarray(result.x)
    gf=solve(method="greens_function",z_h=BASE,delta_rho=ENERGY,x=x)
    a,b=np.asarray(result.delta_n),np.asarray(gf.delta_n)
    keep=(x>=.1)&(x<=20)
    norm=lambda v: float(np.sqrt(np.trapezoid(v**2,x[keep])))
    rel=norm(a[keep]-b[keep])/norm(a[keep])
    csv_out("baseline.csv",[dict(x=float(xx),pde_delta_n=float(aa),greens_delta_n=float(bb))
                             for xx,aa,bb in zip(x,a,b,strict=True)])
    dump("baseline.json",dict(relative_l2=rel,pde_mu=float(result.mu),pde_y=float(result.y),
                               greens_mu=float(gf.mu),greens_y=float(gf.y),frequency_points=len(x)))

def sweep():
    data=run_sweep(z_injections=list(Z),delta_rho=ENERGY,z_end=END,project_root=ROOT,
                   n_threads=1,timeout=1100)["results"]
    rows=[]
    for row in data:
        z=float(row["z_h"])
        a=solve(method="greens_function",z_h=z,delta_rho=ENERGY,x=np.array([.1,1.,10.]))
        rows.append(dict(z_h=z,pde_mu=float(row["pde_mu"]),pde_y=float(row["pde_y"]),
                         greens_mu=float(a.mu),greens_y=float(a.y)))
    csv_out("sweep.csv",sorted(rows,key=lambda row:row["z_h"]))

def control():
    result=pde(BASE,0.0)
    x,val=np.asarray(result.x),np.asarray(result.delta_n)
    use=(x>=.1)&(x<=20)
    dump("null.json", dict(energy=0.0,max_abs_full=float(np.max(np.abs(val))),
                          max_abs_window=float(np.max(np.abs(val[use])))))

def report():
    b,n=[json.loads(source(f).read_text()) for f in ("baseline.json","null.json")]
    rows=read_csv("sweep.csv")
    z=[float(q["z_h"]) for q in rows]
    m=[abs(float(q["pde_mu"])) for q in rows]
    yy=[abs(float(q["pde_y"])) for q in rows]
    peak=int(np.argmax(m))
    checks=dict(blackbody_full_floor=n["max_abs_full"]<=1e-12,
                benchmark_pde_green_agreement=b["relative_l2"]<=.05,
                mu_era_peak=z[peak] in (1e5,5e5,1.5e6) and m[-1]<m[peak],
                low_redshift_y_dominates=yy[0]>m[0],
                complete_sweep=z==list(Z))
    dump("validation.json",dict(checks=checks,passed=sum(checks.values()),total=len(checks),
                                baseline=b,null=n,mu_peak_redshift=z[peak]))

def render():
    import matplotlib.pyplot as plt
    from spectroxide.greens import planck
    fig,ax=plt.subplots(1,2,figsize=(10,4.2),layout="constrained")
    x=np.geomspace(.03,25,350)
    ax[0].loglog(x,x**3*planck(x),color="#245979")
    ax[0].axvspan(.1,20,alpha=.1,color="#36a4a0",label="Comparison window")
    ax[0].set(title="Undistorted blackbody reference",xlabel="Dimensionless frequency x",ylabel="x³ n(x)")
    ax[0].legend()
    ax[1].scatter(Z,np.full(len(Z),ENERGY),color="#2f8b7b",label="Sweep")
    ax[1].scatter([BASE],[ENERGY],marker="D",color="#ba572f",label="Baseline")
    ax[1].scatter([BASE],[0],marker="s",color="#394467",label="Null")
    ax[1].set(xscale="log",title="Synthetic heating events",xlabel="Injection redshift",ylabel="Injected fraction")
    ax[1].legend()
    fig.savefig(OUT/"inputs.png",dpi=145);plt.close(fig)

    rows=read_csv("baseline.csv")
    x,a,b=[np.array([float(row[k]) for row in rows]) for k in ("x","pde_delta_n","greens_delta_n")]
    keep=(x>=.1)&(x<=20)
    x,a,b=x[keep],a[keep],b[keep]
    fig,ax=plt.subplots(1,2,figsize=(10,4.2),layout="constrained")
    ax[0].semilogx(x,x**3*a,label="Rust PDE")
    ax[0].semilogx(x,x**3*b,"--",label="Green approximation")
    ax[0].legend()
    ax[0].set(title="Distortion at z = 300,000",xlabel="Dimensionless frequency x",ylabel="x³ Δn")
    ax[1].semilogx(x,x**3*(b-a),color="#ac552a")
    ax[1].axhline(0,color="#454d54",lw=.8)
    ax[1].set(title="Green minus PDE",xlabel="Dimensionless frequency x",ylabel="x³ residual")
    fig.savefig(OUT/"spectra.png",dpi=145);plt.close(fig)

    rows=read_csv("sweep.csv")
    z=[float(q["z_h"]) for q in rows]
    fig,ax=plt.subplots(1,2,figsize=(10,4.2),layout="constrained")
    for i,s in enumerate(("mu","y")):
        for name,style in (("pde","o-"),("greens","s--")):
            ax[i].semilogx(z,[float(q[f"{name}_{s}"]) for q in rows],style,label=name.upper())
        ax[i].set(xlabel="Injection redshift",ylabel=f"{s} amplitude",title=("Chemical potential μ" if i==0 else "Compton y"))
        ax[i].legend();ax[i].grid(alpha=.22)
    fig.savefig(OUT/"visibility.png",dpi=145);plt.close(fig)

if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    {"prepare":prepare,"baseline":baseline,"sweep":sweep,"null":control,"report":report,"render":render}[sys.argv[1]]()
