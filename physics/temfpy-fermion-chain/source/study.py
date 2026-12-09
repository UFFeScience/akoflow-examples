"""Finite Slater determinant conversion with TeMFpy and TeNPy."""
import csv
import json
from pathlib import Path
import sys
import time

import numpy as np
from temfpy.slater import C_to_MPS

OUT=Path("outputs")
L,N=24,12
CAPS=(8,16,32,64)

def source(name):
    local=OUT/name
    if local.is_file():
        return local
    files=list(Path("inputs").rglob(name))
    if len(files)!=1:
        raise FileNotFoundError(f"Expected one {name}, found {files}")
    return files[0]

def dump(name,result):
    (OUT/name).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")

def reference(h):
    evals,v=np.linalg.eigh(h)
    orbitals=v[:,:N]
    c=orbitals@orbitals.T.conj()
    s=np.linalg.eigvalsh(c[:L//2,:L//2])
    s=s[(s>1e-15)&(s<1-1e-15)]
    return c,float(evals[:N].sum()),float(-np.sum(s*np.log(s)+(1-s)*np.log1p(-s)))

def prepare():
    h=-np.eye(L,k=1)-np.eye(L,k=-1)
    atom=np.diag((-1.)**np.arange(L))
    c,e,s=reference(h)
    c0,e0,s0=reference(atom)
    np.savez(OUT/"chain.npz",h=h,c=c,energy=e,entropy=s,atomic_h=atom,atomic_c=c0,atomic_energy=e0,atomic_entropy=s0)
    dump("design.json",dict(sites=L,particles=N,boundary="open",hopping=1,atomic_hopping=0,
                           chi_caps=CAPS,svd_min=1e-12,reference_energy=e,reference_entropy_nats=s))

def convert(d,cap,atomic=False):
    prefix="atomic_" if atomic else ""
    h,c,e=d[prefix+"h"],d[prefix+"c"],float(d[prefix+"energy"])
    start=time.perf_counter()
    construction="TeMFpy C_to_MPS"
    try:
        mps=C_to_MPS(c,dict(chi_max=cap,svd_min=1e-12))
    except np.linalg.LinAlgError as exc:
        if not atomic or not np.array_equal(c,np.diag(np.diag(c))) or not np.isin(np.diag(c),[0,1]).all():
            raise
        from tenpy.networks.mps import MPS
        from tenpy.networks.site import FermionSite
        mps=MPS.from_product_state([FermionSite(conserve="N") for _ in range(L)],
                                   ["full" if x else "empty" for x in np.diag(c)],bc="finite")
        construction=f"Exact TeNPy product state after TeMFpy error: {exc}"
    build=time.perf_counter()-start
    measured=np.asarray(mps.correlation_function("Cd","C",autoJW=True)).T
    energy=float(np.trace(h@measured).real)
    ent=np.asarray(mps.entanglement_entropy())
    result=dict(construction=construction,chi_cap=cap,actual_chi=max(map(int,mps.chi)),conversion_seconds=build,
                energy=energy,reference_energy=e,relative_energy_error=abs(energy-e)/abs(e),
                correlation_relative_frobenius=float(np.linalg.norm(measured-c)/np.linalg.norm(c)),
                particles=float(np.trace(measured).real),
                hermitian_error=float(np.linalg.norm(measured-measured.T.conj())),
                half_entropy_nats=float(ent[L//2-1]),
                off_diagonal_norm=float(np.linalg.norm(measured-np.diag(np.diag(measured)))))
    return result,measured,ent

def baseline(d):
    b,c,s=convert(d,32)
    dump("baseline.json",b)
    np.savez(OUT/"baseline-mps.npz",correlation=c,entropy=s)

def sweep(d):
    rows=[convert(d,v)[0] for v in CAPS]
    with (OUT/"sweep.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)

def control(d):
    n,c,s=convert(d,64,True)
    dump("null.json",n)
    np.savez(OUT/"atomic-mps.npz",correlation=c,entropy=s)

def read_csv(name):
    with source(name).open(newline="") as f:
        return list(csv.DictReader(f))

def report():
    b,n=[json.loads(source(f).read_text()) for f in ("baseline.json","null.json")]
    rows=read_csv("sweep.csv")
    e=[float(q["relative_energy_error"]) for q in rows]
    c=[float(q["correlation_relative_frobenius"]) for q in rows]
    checks=dict(baseline_accuracy=b["relative_energy_error"]<=1e-4 and b["correlation_relative_frobenius"]<=1e-3,
                monotone_sweep=len(rows)==4 and all(q<=1e-12 for q in np.diff(e)) and
                    all(q<=1e-12 for q in np.diff(c)) and e[-1]<=1e-5,
                atomic_product_state=n["actual_chi"]==1 and abs(n["half_entropy_nats"])<=1e-10 and n["off_diagonal_norm"]<=1e-10,
                physical_invariants=all(abs(float(q["particles"])-N)<=1e-8 and float(q["hermitian_error"])<=1e-10 for q in [b,n,*rows]))
    dump("validation.json",dict(checks=checks,passed=sum(checks.values()),total=len(checks),baseline=b,null=n))

def render(d):
    import matplotlib.pyplot as plt
    with np.load(source("baseline-mps.npz")) as m:
        b=m["correlation"].real
        se=m["entropy"]
    fig,ax=plt.subplots(1,2,figsize=(9,4.4),layout="constrained")
    for a,key,title in ((ax[0],"h","Nearest-neighbor hopping"),(ax[1],"atomic_h","Staggered atomic limit")):
        im=a.imshow(d[key],cmap="RdBu_r",vmin=-1,vmax=1)
        a.set(title=title,xlabel="Site j",ylabel="Site i")
    fig.colorbar(im,ax=ax,shrink=.85)
    fig.savefig(OUT/"inputs.png",dpi=145);plt.close(fig)

    fig,ax=plt.subplots(1,3,figsize=(12,4.15),layout="constrained")
    for a,m,title in ((ax[0],d["c"],"Exact correlation"),(ax[1],b,"MPS correlation (χ ≤ 32)"),
                      (ax[2],b-d["c"],"MPS minus exact")):
        bound=max(1e-13,float(np.max(np.abs(m))))
        fig.colorbar(a.imshow(m,cmap="RdBu_r",vmin=-bound,vmax=bound),ax=a,shrink=.79)
        a.set(title=title,xlabel="Site j",ylabel="Site i")
    fig.savefig(OUT/"correlations.png",dpi=145);plt.close(fig)

    rows=read_csv("sweep.csv")
    with np.load(source("atomic-mps.npz")) as a:
        null=a["entropy"]
    fig,ax=plt.subplots(1,2,figsize=(9,4.1),layout="constrained")
    for key,label in (("relative_energy_error","Energy"),("correlation_relative_frobenius","Correlations")):
        ax[0].semilogy(CAPS,[max(1e-16,float(q[key])) for q in rows],"o-",label=label)
    ax[0].set(xlabel="Bond cap χ",ylabel="Relative error",xticks=CAPS,title="Convergence")
    ax[1].plot(np.arange(1,L),se,label="Hopping chain")
    ax[1].plot(np.arange(1,L),null,label="Atomic limit")
    ax[1].axhline(float(d["entropy"]),ls=":",color="#495057",label="Exact central bond")
    ax[1].set(xlabel="Bond after site",ylabel="Entropy (nats)",title="Entanglement profile")
    for a in ax:a.grid(alpha=.22);a.legend()
    fig.savefig(OUT/"convergence.png",dpi=145);plt.close(fig)

if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    mode=sys.argv[1]
    if mode=="prepare":
        prepare()
    elif mode=="report":
        report()
    else:
        with np.load(source("chain.npz")) as data:
            {"baseline":baseline,"sweep":sweep,"null":control,"render":render}[mode](data)
