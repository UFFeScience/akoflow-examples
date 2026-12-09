"""Test crystallographic symmetry against known structures and displacements."""
import csv
import itertools
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
import spglib

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
EXPECTED={"Cu FCC":(225,48),"Si diamond":(227,48),"TiO2 rutile":(136,16),
          "Mg HCP":(194,24),"SrTiO3 cubic":(221,48)}
TOLS=(1e-5,1e-4,1e-3,1e-2,1e-1)

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def cell(a,p,z):
    return tuple(np.asarray(x) for x in (a,p,z))

def stage():
    fcc=np.array([[0,0,0],[0,.5,.5],[.5,0,.5],[.5,.5,0]])
    u=.305
    prototypes={
      "Cu FCC":cell(np.eye(3)*3.615,fcc,[29]*4),
      "Si diamond":cell(np.eye(3)*5.431,np.vstack((fcc,fcc+.25)),[14]*8),
      "TiO2 rutile":cell(np.diag([4.59,4.59,2.96]),
        [[0,0,0],[.5,.5,.5],[u,u,0],[1-u,1-u,0],[.5+u,.5-u,.5],[.5-u,.5+u,.5]],[22,22,8,8,8,8]),
      "Mg HCP":cell([[3.21,0,0],[-3.21/2,3.21*np.sqrt(3)/2,0],[0,0,5.21]],
        [[1/3,2/3,.25],[2/3,1/3,.75]],[12,12]),
      "SrTiO3 cubic":cell(np.eye(3)*3.905,[[0,0,0],[.5,.5,.5],[.5,.5,0],[.5,0,.5],[0,.5,.5]],
        [38,22,8,8,8]),
    }
    rng=np.random.default_rng(42)
    rot,_=np.linalg.qr(rng.normal(size=(3,3)))
    rot[:,0]*=np.linalg.det(rot)
    data={"null":cell([[4.1,0,0],[.6,4.9,0],[1.2,-.4,5.8]],rng.random((4,3)),[6,7,8,9])}
    shifts=np.array(list(itertools.product(range(2),repeat=3)))
    for k,(a,p,z) in prototypes.items():
        q=((p[None,:,:]+shifts[:,None,:])/2).reshape(-1,3)
        w=rng.normal(0,.005,q.shape)@np.linalg.inv(2*a)
        data[k]={"canonical":(a,p,z),"rotated":(a@rot,p,z),
                 "displaced":(2*a,(q+w)%1,np.tile(z,len(shifts)))}
    save("structures",data_serializable(data))

def data_serializable(data):
    return {k:({j:[v.tolist() for v in t] for j,t in value.items()} if isinstance(value,dict)
               else [v.tolist() for v in value]) for k,value in data.items()}

def identify(raw,tol=1e-5):
    c=cell(*raw)
    ds=spglib.get_symmetry_dataset(c,symprec=tol)
    if ds is None:
        raise RuntimeError(f"symmetry search failed at {tol}")
    return dict(number=int(ds.number),symbol=ds.international,
         operations=len(ds.rotations),point_operations=len(np.unique(ds.rotations,axis=0)),
         wyckoffs=list(ds.wyckoffs))

def canonical():
    x=read("structures"); out={}
    for k in EXPECTED:
        c=cell(*x[k]["canonical"])
        primitive=spglib.find_primitive(c,symprec=1e-5)
        standard=spglib.standardize_cell(c,symprec=1e-5)
        if primitive is None or standard is None:
            raise RuntimeError(f"cell reduction failed for {k}")
        out[k]=dict(**identify(c),primitive_atoms=len(primitive[1]),canonical_atoms=len(c[1]),
            standard_atoms=len(standard[1]),volume_ratio=float(abs(np.linalg.det(primitive[0])/np.linalg.det(c[0]))))
    save("canonical",out)

def sweep():
    x=read("structures")
    save("sweep",{k:[dict(symprec=t,**identify(x[k]["displaced"],t)) for t in TOLS] for k in EXPECTED})

def invariance():
    x=read("structures"); out={}
    for k in EXPECTED:
        a,b=[identify(x[k][v]) for v in ("canonical","rotated")]
        lengths=[float(abs(np.linalg.det(spglib.niggli_reduce(x[k][v][0]))))
                 for v in ("canonical","rotated")]
        out[k]=dict(number_match=a["number"]==b["number"],operation_match=a["operations"]==b["operations"],
            relative_volume_error=abs(lengths[0]-lengths[1])/lengths[0])
    save("invariance",dict(rotations=out,null=identify(x["null"])))

def report():
    a,b,c=map(read,("canonical","sweep","invariance"))
    checks=dict(canonical=all((v["number"],v["point_operations"])==EXPECTED[k] for k,v in a.items()),
        primitive=all(a[k]["primitive_atoms"]==n and abs(a[k]["volume_ratio"]-.25)<.25e-9
                      for k,n in (("Cu FCC",1),("Si diamond",2))),
        strict_symmetry_broken=all(v[0]["number"]==1 for v in b.values()),
        loose_parent_recovery=all(v[-1]["number"]==EXPECTED[k][0] for k,v in b.items()),
        null=c["null"]["number"]==c["null"]["operations"]==1,
        rotation=all(v["number_match"] and v["operation_match"] and v["relative_volume_error"]<1e-9
                     for v in c["rotations"].values()))
    save("validation",dict(checks=checks,canonical=a,sweep=b,invariance=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("prototype","symprec_A","space_group","operation_count","parent_group"))
        for k,v in b.items():
            for r in v:
                w.writerow((k,r["symprec"],r["number"],r["operations"],EXPECTED[k][0]))

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    x=read("structures")
    fig=plt.figure(figsize=(13,3),layout="constrained")
    for i,k in enumerate(EXPECTED,1):
        ax=fig.add_subplot(1,5,i,projection="3d")
        a,p,z=cell(*x[k]["canonical"])
        corners=np.array(list(itertools.product(range(2),repeat=3)))
        for u,v in itertools.combinations(corners,2):
            if np.abs(u-v).sum()==1:
                ax.plot(*(np.stack((u,v))@a).T,color=".65",lw=.8)
        for j,e in enumerate(np.unique(z)):
            ax.scatter(*(p[z==e]@a).T,label=str(e),s=34,c=f"C{j}",depthshade=False)
        ax.set_axis_off();ax.set_title(k);ax.set_box_aspect(np.ptp(corners@a,axis=0))
    finish(fig,"prototypes")
    b=read("sweep")
    groups=np.array([[t["number"] for t in b[k]] for k in EXPECTED])
    match=groups==np.array([v[0] for v in EXPECTED.values()])[:,None]
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    ax.imshow(match,aspect="auto",cmap="YlGn",vmin=0,vmax=1)
    for i,j in np.ndindex(groups.shape):
        ax.text(j,i,str(groups[i,j]),ha="center",va="center",color="white" if match[i,j] else "black")
    ax.set(xticks=np.arange(len(TOLS)),xticklabels=[f"{v:.0e}" for v in TOLS],
           yticks=np.arange(len(EXPECTED)),yticklabels=EXPECTED,xlabel="symprec (Å)",
           title="Detected international space-group numbers (green: parent recovered)")
    finish(fig,"recovery")
    t=read("canonical");ix=np.arange(len(EXPECTED))
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    axs[0].bar(ix-.17,[t[k]["operations"] for k in EXPECTED],.34,label="All operations")
    axs[0].bar(ix+.17,[t[k]["point_operations"] for k in EXPECTED],.34,label="Distinct rotations")
    axs[1].bar(ix,[t[k]["volume_ratio"] for k in EXPECTED])
    axs[0].legend(); axs[1].set_ylabel("Primitive / input volume")
    for ax in axs:ax.set(xticks=ix,xticklabels=EXPECTED);ax.tick_params(axis="x",rotation=25)
    finish(fig,"reduction")

if __name__=="__main__":
    {f.__name__:f for f in (stage,canonical,sweep,invariance,report,render)}[sys.argv[1]]()
