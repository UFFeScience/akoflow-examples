"""Generate synthetic crystals and test powder diffraction geometry."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys
import subprocess
from ase import Atoms
from ase.neighborlist import neighbor_list
import matplotlib.pyplot as plt
import numpy as np
from pyxtal import pyxtal
from pyxtal.lattice import Lattice
from pyxtal.tolerance import Tol_matrix
from pyxtal.XRD import XRD
import spglib

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
WAVE=1.5406
SCALE=1.05
GRID=np.linspace(15,75,3001)

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    save("configs",dict(cases=[
        dict(name="MgO cubic",group=225,species=["Mg","O"],counts=[4,4],seed=42),
        dict(name="Si hexagonal",group=194,species=["Si"],counts=[8],seed=43),
        dict(name="TiO2 orthorhombic",group=62,species=["Ti","O"],counts=[4,8],seed=44),
        dict(name="TiO2 triclinic",group=1,species=["Ti","O"],counts=[2,4],seed=45)],
        wavelength=WAVE,scale=SCALE,diamond_lattice=5.431,packed_factor=.05))

def generate(g,e,n,seed,max_count=8,**kw):
    obj=pyxtal(random_state=seed)
    obj.from_random(3,g,e,n,random_state=seed,max_count=max_count,tm=Tol_matrix(prototype="atomic"),**kw)
    if not obj.valid:
        raise RuntimeError("PyXtal flagged invalid output")
    return obj

def diamond(seed):
    a=read("configs")["diamond_lattice"]
    return generate(227,["Si"],[8],seed,lattice=Lattice.from_para(a,a,a,90,90,90,ltype="cubic"),sites=[["8a"]])

def sg(a):
    x=spglib.get_symmetry_dataset((np.asarray(a.cell),a.get_scaled_positions(),a.numbers),symprec=1e-4)
    if x is None:raise RuntimeError("No symmetry dataset")
    return int(x.number)

def violations(a):
    tm=Tol_matrix(prototype="atomic")
    symbols=a.get_chemical_symbols()
    limit=max(tm.get_tol(i,j) for i in set(symbols) for j in set(symbols))
    ii,jj,dd=neighbor_list("ijd",a,limit)
    return sum(bool(d<tm.get_tol(symbols[i],symbols[j])-1e-8) for i,j,d in zip(ii,jj,dd))

def generation():
    rows=[]
    for ix,c in enumerate(read("configs")["cases"]):
        obj=generate(c["group"],c["species"],c["counts"],c["seed"],factor=1.5)
        a=obj.to_ase()
        a.write(OUT/f"crystal-{ix}.cif")
        rows.append(dict(name=c["name"],requested=c["group"],recovered=sg(a),
            stoichiometry=dict(Counter(a.get_chemical_symbols()))==dict(zip(c["species"],c["counts"])),
            tolerance_violations=violations(a),hard_overlaps=len(obj.check_short_distances())))
    save("generation",rows)

def pattern(a):
    return XRD(a,wavelength=WAVE,thetas=[10,85],ncpu=1).pxrd

def diffraction():
    objs={"diamond":diamond(42),"diamond repeat":diamond(43),
          "hexagonal":generate(194,["Si"],[4],44,factor=1.45),
          "triclinic":generate(1,["Si"],[8],45,factor=1.45)}
    curves={};peaks={}
    for k,c in objs.items():
        a=c.get_XRD(wavelength=WAVE,thetas=[10,85],ncpu=1).pxrd
        peaks[k]=a.tolist()
        curves[k]=np.exp(-.5*((GRID[:,None]-a[:,0])/.23)**2)@a[:,-1]
    def cosine(a,b):return float((a@b)/(np.linalg.norm(a)*np.linalg.norm(b)))
    a=read("configs")["diamond_lattice"]
    angle=float(2*np.degrees(np.arcsin(WAVE*np.sqrt(3)/(2*a))))
    diff=min(abs(np.array(peaks["diamond"])[:,0]-angle))
    save("diffraction",dict(peaks=peaks,identical_cosine=cosine(curves["diamond"],curves["diamond repeat"]),
        cross_cosine=cosine(curves["diamond"],curves["triclinic"]),bragg_111_deg=angle,bragg_111_error_deg=float(diff)))
    np.savez_compressed(OUT/"diffraction.npz",**curves)

def invariance():
    a=diamond(42).to_ase()
    q,_=np.linalg.qr(np.random.default_rng(46).normal(size=(3,3)))
    q[:,0]*=np.linalg.det(q)
    def transform(m):
        return Atoms(symbols=a.get_chemical_symbols(),cell=np.asarray(a.cell)@m,
            scaled_positions=a.get_scaled_positions(),pbc=True)
    r=transform(q)
    b=transform(np.eye(3)*SCALE)
    x,y,z=(pattern(i)[:,0] for i in (a,r,b))
    rot=float(np.max(abs(x-y))) if len(x)==len(y) else None
    ratios=[]
    for t in x:
        theta=np.sin(np.deg2rad(t/2))
        expected=2*np.degrees(np.arcsin(theta/SCALE))
        if not 10<expected<85:continue
        matched=z[np.argmin(abs(z-expected))]
        ratios.append(float(abs(np.sin(np.deg2rad(matched/2))/theta-1/SCALE)))
    packed=False
    issue=None
    try:
        job=subprocess.run([sys.executable,__file__,"packed_control"],timeout=90,
            check=True,capture_output=True,text=True)
        packed,issue=json.loads(job.stdout.splitlines()[-1])
    except subprocess.TimeoutExpired:
        issue="inconclusive: generation exceeded the 90-second control budget"
    save("invariance",dict(group_before=sg(a),group_after=sg(r),rotation_peak_error_deg=rot,
        matched_peaks=len(ratios),bragg_scale_error=max(ratios) if ratios else None,
        packed_rejected=packed,packed_error=issue))

def packed_control():
    try:
        over=generate(1,["Si"],[16],47,factor=.05,max_count=1)
        if violations(over.to_ase()):
            print(json.dumps([False,"generator returned an overlapping structure"]))
        else:
            print(json.dumps([False,"generator returned a valid structure"]))
    except (RuntimeError,ValueError) as exc:
        print(json.dumps([True,type(exc).__name__]))

def report():
    a,b,c=map(read,("generation","diffraction","invariance"))
    checks=dict(symmetry=all(x["requested"]==x["recovered"] and x["stoichiometry"] and
                            x["tolerance_violations"]==x["hard_overlaps"]==0 for x in a),
        diffraction=b["identical_cosine"]>.9 and b["identical_cosine"]-b["cross_cosine"]>=.2 and b["bragg_111_error_deg"]<=.25,
        rotation=c["group_before"]==c["group_after"] and c["rotation_peak_error_deg"] is not None and c["rotation_peak_error_deg"]<1e-6,
        bragg_scale=c["bragg_scale_error"] is not None and c["bragg_scale_error"]<1e-5,
        packed=c["packed_rejected"])
    save("validation",dict(checks=checks,generation=a,diffraction=b,invariance=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("pattern","two_theta_deg","d_A","h","k","l","intensity"))
        for k,v in b["peaks"].items():
            for row in v:w.writerow((k,*row))

def render():
    from ase.io import read as read_atoms
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    fig=plt.figure(figsize=(11,3),layout="constrained")
    for i,c in enumerate(read("configs")["cases"]):
        a=read_atoms(OUT/f"crystal-{i}.cif")
        ax=fig.add_subplot(1,4,i+1,projection="3d")
        sy=np.array(a.get_chemical_symbols())
        for j,k in enumerate(sorted(set(sy))):
            ax.scatter(*a.positions[sy==k].T,s=30,c=f"C{j}",label=k)
        ax.set_title(c["name"],fontsize=9);ax.set_axis_off();ax.legend(loc="upper right",fontsize=7)
    finish(fig,"structures")
    fig,ax=plt.subplots(figsize=(9,4),layout="constrained")
    with np.load(OUT/"diffraction.npz") as d:
        for i,k in enumerate(("diamond","hexagonal","triclinic")):
            v=d[k];ax.plot(GRID,v/v.max()+i*1.1,label=k)
    ax.set(xlabel="2θ (degrees)",ylabel="Normalized intensity + offset");ax.legend()
    finish(fig,"patterns")
    a=diamond(42).to_ase();b=a.copy();b.set_cell(np.asarray(a.cell)*SCALE,scale_atoms=True)
    fig,ax=plt.subplots(figsize=(9,4),layout="constrained")
    for k,v,offset in (("Original",a,0.),("Scaled ×1.05",b,1.2)):
        t=pattern(v);ax.vlines(t[:,0],offset,offset+t[:,-1],label=k)
    ax.set(xlabel="2θ (degrees)",ylabel="Relative intensity + offset");ax.legend()
    finish(fig,"bragg")

if __name__=="__main__":
    {f.__name__:f for f in (stage,generation,diffraction,invariance,report,render,packed_control)}[sys.argv[1]]()
