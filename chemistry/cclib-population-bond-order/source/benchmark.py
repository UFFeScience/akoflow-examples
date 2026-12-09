"""Test population and bond estimators on analytical electronic fixtures."""
import csv
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
from cclib.parser.data import ccData
from cclib.method import CSPA, MPA, LPA, Density, OPA, MBO

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
KEYS=("symmetric","polar","dissociated")
METHODS=(CSPA,MPA,LPA)

def save(k,obj):
    (OUT/f"{k}.json").write_text(json.dumps(obj,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    s=np.array([[1.,.65],[.65,1.]])
    vals,vecs=np.linalg.eigh(s)
    si=(vecs*vals**(-.5))@vecs.T
    def orbitals(t):
        return np.array([[np.sin(t),np.cos(t)],[-np.cos(t),np.sin(t)]])@si
    values=dict(symmetric=(s,orbitals(np.pi/4),[0,1],[1,1],1),
                polar=(s,orbitals(.35),[0,1],[1,1],1),
                dissociated=(np.eye(4),np.eye(4)[[0,2,1,3]],[0,0,1,1],[2,2],2))
    arrays={}
    for key,(overlap,c,atoms,z,nocc) in values.items():
        arrays.update({f"{key}_{field}":value for field,value in
            dict(s=overlap,c=c,atom=atoms,z=z,nocc=nocc).items()})
    np.savez_compressed(OUT/"fixtures.npz",**arrays)
    save("manifest",dict(cases=list(values),overlap=.65,polar_angle_rad=.35,
        reference_charges="effective valence counts, not modeled elements",
        permutation="reversal of AO indices only",
        basis_residuals={k:float(np.max(abs(c@m@c.T-np.eye(len(c)))))
            for k,(m,c,_,_,_) in values.items()}))

def fixture(name,permuted=False):
    with np.load(OUT/"fixtures.npz") as ds:
        s,c,a,z,n=(ds[f"{name}_{param}"] for param in ("s","c","atom","z","nocc"))
    if permuted:
        s=s[::-1,::-1].copy()
        c=c[:,::-1].copy()
        a=a[::-1].copy()
    data=ccData(dict(natom=2,nbasis=len(a),nmo=len(c),atomnos=z,charge=0,
        homos=np.array([int(n)-1]),mocoeffs=[c],aooverlaps=s,
        atombasis=[np.flatnonzero(a==i).tolist() for i in (0,1)],
        aonames=[f"{'AB'[i]}_{j}" for j,i in enumerate(a)]))
    return data

def pop(data,methods=METHODS):
    out={}
    for cls in methods:
        m=cls(data)
        if not m.calculate(indices=data.atombasis):
            raise RuntimeError(f"{cls.__name__} failed")
        n=m.fragcharges
        out[cls.__name__]=dict(electrons=n.tolist(),charges=(data.atomnos-n).tolist(),
            count_residual=float(n.sum()-data.atomnos.sum()))
    return out

def bond(data):
    d=Density(data)
    m=MBO(data)
    o=OPA(data)
    # cclib 1.8.1 initializes MBO overlap only when it infers groups.
    # A/B ordering does not matter for the scalar symmetric off-diagonal.
    if not (d.calculate() and m.calculate() and o.calculate(indices=data.atombasis)):
        raise RuntimeError("density, Mayer or OPA calculation failed")
    density=d.density.sum(axis=0)
    n=int(data.homos[0])+1
    return dict(density=density.tolist(),density_trace=float(np.trace(density@data.aooverlaps)),
        trace_residual=float(np.trace(density@data.aooverlaps)-data.atomnos.sum()),
        mayer=float(m.fragresults[0,0,1]),opa=float(2*o.results[0][:n,0,1].sum()))

def population():
    save("population",{k:pop(fixture(k)) for k in KEYS})

def bonds():
    save("bonds",{k:bond(fixture(k)) for k in KEYS})

def invariance():
    res={}
    for k in KEYS:
        original=fixture(k); swapped=fixture(k,True)
        a,b=(pop(x,(MPA,LPA)) for x in (original,swapped))
        res[k]={m:float(np.max(np.abs(np.array(a[m]["charges"])-b[m]["charges"]))) for m in a}
        res[k]["MBO"]=abs(bond(original)["mayer"]-bond(swapped)["mayer"])
    save("invariance",res)

def report():
    p,b,q=map(read,("population","bonds","invariance"))
    checks=dict(population_conservation=all(abs(m["count_residual"])<=1e-6 for v in p.values() for m in v.values()),
        density_trace=all(abs(n["trace_residual"])<=1e-6 for n in b.values()),
        symmetric=all(max(map(abs,m["charges"]))<=1e-6 for m in p["symmetric"].values())
            and abs(b["symmetric"]["mayer"]-1)<=1e-4,
        polar=all(m["charges"][0]>.1 and m["charges"][1]<-.1 and abs(sum(m["charges"]))<=1e-6
                  for m in p["polar"].values()) and 0<b["polar"]["mayer"]<1,
        dissociated=abs(b["dissociated"]["mayer"])<=1e-6 and abs(b["dissociated"]["opa"])<=1e-6,
        permutation=all(e<=1e-6 for row in q.values() for e in row.values()))
    save("validation",dict(checks=checks,populations=p,bonds=b,invariance=q))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("fixture","method","charge_a","charge_b","Mayer","OPA","trace_residual"))
        for k in KEYS:
            for m,row in p[k].items():
                w.writerow((k,m,*row["charges"],b[k]["mayer"],b[k]["opa"],b[k]["trace_residual"]))

def render():
    def finish(f,n):
        f.savefig(OUT/f"{n}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(f)
    p,b,q=map(read,("population","bonds","invariance"))
    fig,axes=plt.subplots(1,3,figsize=(11,4),sharey=True,layout="constrained")
    for ax,k in zip(axes,KEYS):
        for j,m in enumerate(("CSPA","MPA","LPA")):
            ax.bar(np.arange(2)+(j-1)*.23,p[k][m]["charges"],.23,label=m)
        ax.axhline(0,c="gray",lw=.8);ax.set(xticks=[0,1],xticklabels=["Site A","Site B"],title=k.capitalize())
    axes[0].set_ylabel("Partial charge (e)")
    axes[-1].legend();finish(fig,"charges")
    fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    x=np.arange(3)
    axes[0].bar(x-.16,[b[k]["mayer"] for k in KEYS],.32,label="Mayer")
    axes[0].bar(x+.16,[b[k]["opa"] for k in KEYS],.32,label="Occupied OPA")
    axes[0].legend()
    axes[1].bar(x,[b[k]["trace_residual"] for k in KEYS])
    axes[1].set_ylabel("Electron-count trace residual")
    for ax in axes: ax.set(xticks=x,xticklabels=KEYS)
    finish(fig,"bonds")
    fig,ax=plt.subplots(figsize=(7,4))
    for j,m in enumerate(("MPA","LPA","MBO")):
        ax.scatter(x+(j-1)*.12,[max(q[k][m],1e-17) for k in KEYS],label=m)
    ax.axhline(1e-6,ls="--",c="gray",label="Tolerance")
    ax.set(xticks=x,xticklabels=KEYS,yscale="log",ylabel="Absolute change (floor 1e-17)")
    ax.legend();finish(fig,"invariance")

if __name__=="__main__":
    {f.__name__:f for f in (stage,population,bonds,invariance,report,render)}[sys.argv[1]]()
