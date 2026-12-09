"""Small-molecule SCF benchmark with Open Computational Chemistry."""
import csv
import json
from pathlib import Path
import sys

import numpy as np

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
BASES=("sto-3g","3-21g","6-31g")
NAMES=("O","H","H")

def emit(name, obj):
    (OUT/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")

def water():
    h=np.radians(104.5/2)
    return np.array([[0.,0.,0.],[.958*np.sin(h),.958*np.cos(h),0.],
                     [-.958*np.sin(h),.958*np.cos(h),0.]])

def geometry(names, xyz):
    return str(len(names))+"\nCoordinates in Angstrom\n"+"".join(
        f"{a} {x:.15f} {y:.15f} {z:.15f}\n" for a,(x,y,z) in zip(names,xyz))

def energy(names, xyz, basis_name, method):
    import occpy as occ
    occ.set_num_threads(1)
    molecule=occ.Molecule.from_xyz_string(geometry(names,xyz))
    basis=occ.AOBasis.load(molecule.atoms(),basis_name)
    model=occ.HartreeFock(basis) if method=="RHF" else occ.DFT(method,basis)
    scf=model.scf(occ.SpinorbitalKind.Restricted)
    scf.set_charge_multiplicity(0,1)
    e=float(scf.run())
    if not np.isfinite(e):
        raise RuntimeError(f"non-finite SCF energy for {method}/{basis_name}")
    return e

def stage():
    (OUT/"water.xyz").write_text(geometry(NAMES,water()))
    r=np.unique(np.r_[np.linspace(.5,2.5,25),.74,1.,1.5])
    emit("scan-input.json",r.tolist())

def write(name, header, data):
    with (OUT/name).open("w",newline="") as f:
        w=csv.writer(f);w.writerow(header);w.writerows(data)

def table(n):
    with (OUT/n).open() as f:
        return list(csv.DictReader(f))

def baseline():
    x=np.loadtxt(OUT/"water.xyz",skiprows=2,usecols=(1,2,3))
    write("water.csv",("method","basis","energy_eh"),
          ((m,b,energy(NAMES,x,b,m)) for m in ("RHF","B3LYP") for b in BASES))

def scan():
    distances=json.loads((OUT/"scan-input.json").read_text())
    write("hydrogen.csv",("distance_angstrom","energy_eh"),
           ((r,energy(("H","H"),np.array([[-r/2,0,0],[r/2,0,0]]),"6-31g","RHF")) for r in distances))

def control():
    x=np.loadtxt(OUT/"water.xyz",skiprows=2,usecols=(1,2,3))
    a=.73
    rot=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])
    shift=np.array([3.5,-2.1,4.7])
    e={key:energy(NAMES,c,"sto-3g","RHF") for key,c in
          (("original",x),("translated",x+shift),("rotated",x@rot.T),("combined",x@rot.T+shift))}
    emit("control.json",dict(energy_eh=e,max_delta_eh=max(abs(y-e["original"]) for y in e.values())))

def report():
    w={(r["method"],r["basis"]):float(r["energy_eh"]) for r in table("water.csv")}
    h={float(r["distance_angstrom"]):float(r["energy_eh"]) for r in table("hydrogen.csv")}
    best=min(h,key=h.get)
    c=json.loads((OUT/"control.json").read_text())
    checks=dict(basis_order=w["RHF","6-31g"]<w["RHF","3-21g"]<w["RHF","sto-3g"]<-74,
        method_energy_order=w["B3LYP","6-31g"]<w["RHF","6-31g"],
        bound_minimum=abs(best-.74)<.08 and h[best]<min(h[.5],h[2.5]),
        rigid_body_invariance=c["max_delta_eh"]<=1e-8)
    emit("validation.json",dict(checks=checks,hydrogen_best_distance_angstrom=best,
        hydrogen_minimum_eh=h[best],rigid_body_max_delta_eh=c["max_delta_eh"],
        water_rhf_energies_eh={b:w["RHF",b] for b in BASES}))

def render():
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(6,4),layout="constrained")
    xy=np.loadtxt(OUT/"water.xyz",skiprows=2,usecols=(1,2))
    for h in xy[1:]: ax.plot([0,h[0]],[0,h[1]],color=".4",lw=4)
    ax.scatter(xy[:,0],xy[:,1],s=[650,400,400],c=["#b85145","#a1c3d1","#a1c3d1"],edgecolor="white",zorder=3)
    for (x,y),name in zip(xy,NAMES): ax.text(x,y,name,ha="center",va="center",zorder=4)
    ax.set(aspect="equal",xlabel="x (Å)",ylabel="y (Å)",title="Fixed water geometry"); ax.margins(.3)
    fig.savefig(OUT/"geometry.png",dpi=150);plt.close(fig)
    w=table("water.csv");fig,ax=plt.subplots(figsize=(7,4),layout="constrained")
    for m in ("RHF","B3LYP"):
        y=[float(r["energy_eh"]) for r in w if r["method"]==m]
        ax.plot(BASES,y,"o-",label=m)
    ax.set(ylabel="Total energy (hartree)",title="Water single-point energy by basis")
    ax.legend();fig.savefig(OUT/"basis.png",dpi=150);plt.close(fig)
    h=table("hydrogen.csv");fig,ax=plt.subplots(figsize=(7,4),layout="constrained")
    d=np.array([float(r["distance_angstrom"]) for r in h]);e=np.array([float(r["energy_eh"]) for r in h])
    ax.plot(d,(e-e.min())*27.211386,"o-",markersize=3)
    ax.axvline(d[e.argmin()],linestyle="--",color=".55",label=f"Sampled minimum {d[e.argmin()]:.3f} Å")
    ax.set(xlabel="H–H separation (Å)",ylabel="Energy above minimum (eV)",title="Restricted Hartree–Fock hydrogen curve")
    ax.legend();fig.savefig(OUT/"hydrogen.png",dpi=150)

if __name__=="__main__":
    globals()[sys.argv[1]]()
