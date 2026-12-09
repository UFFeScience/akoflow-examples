"""Independent mesh diagnostics for SOFIA metric adaptation."""
from pathlib import Path
import csv
import json
import sys
from time import perf_counter

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
import numpy as np
from sofia import PatchBasedMeshEditor
from sofia.core.anisotropic_remesh import anisotropic_local_remesh

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
RATIOS=(2,5,10)
TARGETS=(.05,.08,.12)


def dump(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


def read_json(name):
    return json.loads((OUT/name).read_text())


def table(name,keys,rows):
    with (OUT/name).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def pack(name,p,t):
    np.savez_compressed(OUT/name,points=p,triangles=t)


def unpack(name):
    with np.load(OUT/name) as f:
        return f["points"],f["triangles"]


def baseline_metric(p):
    return np.diag([.08**-2,(.01+.10*p[1])**-2])


def metric(h,r):
    m=np.diag([h**-2,(h/r)**-2])
    return lambda _:m


def double_area(p,t):
    d=p[t[:,1]]-p[t[:,0]]
    e=p[t[:,2]]-p[t[:,0]]
    return d[:,0]*e[:,1]-d[:,1]*e[:,0]


def edge_index(t):
    oriented=np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]))
    return np.unique(np.sort(oriented,axis=1),axis=0,return_counts=True)


def summarize(p,t,m):
    edge,count=edge_index(t)
    boundary=edge[count==1]
    b=p[np.unique(boundary)]
    mid=p[t].mean(axis=1)
    v=p[t]-p[t[:,[1,2,0]]]
    length=np.linalg.norm(v,axis=-1)
    area=double_area(p,t)*.5
    aspect=length.max(axis=1)/length.min(axis=1)
    quality=4*np.sqrt(3)*area/np.square(length).sum(axis=1)
    weights=np.sqrt(np.array([np.diag(m(point)) for point in p[edge[:,0]]])*
                    np.array([np.diag(m(point)) for point in p[edge[:,1]]]))
    delta=p[edge[:,1]]-p[edge[:,0]]
    ml=np.sqrt((weights*delta**2).sum(axis=1))
    dev=np.max(np.min(np.concatenate((np.abs(b),np.abs(b-1)),axis=1),axis=1))
    low=aspect[mid[:,1]<.15]
    high=aspect[mid[:,1]>.75]
    return dict(vertices=len(p),edges=len(edge),triangles=len(t),euler=len(p)-len(edge)+len(t),
                nonmanifold_edges=int((count>2).sum()),min_signed_area=float(area.min()),area_sum=float(area.sum()),
                boundary_perimeter=float(np.linalg.norm(p[boundary[:,0]]-p[boundary[:,1]],axis=1).sum()),
                boundary_deviation=float(dev),bbox_error=float(max(np.abs(p.min(axis=0)).max(),np.abs(p.max(axis=0)-1).max())),
                metric_target_fraction=float(np.mean((ml>=.5)&(ml<=2))),mean_metric_edge=float(ml.mean()),
                aspect_median=float(np.median(aspect)),aspect_p90=float(np.quantile(aspect,.9)),
                near_to_far_aspect=float(np.median(low)/np.median(high)) if len(low) and len(high) else 0.,
                min_quality=float(quality.min()),good_quality_fraction=float(np.mean(quality>=.60))),ml


def plot(ax,p,t,title):
    ax.triplot(*p.T,t,color="#19536a",lw=.42)
    ax.set(xlim=(-.025,1.025),ylim=(-.025,1.025),aspect="equal",title=title,xlabel="x",ylabel="y")


def stage():
    g=np.linspace(0,1,17)
    x,y=np.meshgrid(g,g)
    p=np.column_stack((x.ravel(),y.ravel()))
    interior=np.all((p>0)&(p<1),axis=1)
    p[interior]+=np.random.default_rng(42).uniform(-.005,.005,(interior.sum(),2))
    tris=[]
    for j in range(16):
        for i in range(16):
            a=17*j+i; b=a+1; c=a+17; d=c+1
            tris.extend(((a,b,d),(a,d,c)) if (i+j)%2==0 else ((a,b,c),(b,d,c)))
    t=np.array(tris)
    pack("initial.npz",p,t)
    d,_=summarize(p,t,baseline_metric)
    dump("initial.json",d)
    fig,ax=plt.subplots(figsize=(5,5),layout="constrained")
    plot(ax,p,t,"Initial mesh • 512 triangles")
    fig.savefig(OUT/"input.png",dpi=145)


def adapt(m):
    p,t=unpack("initial.npz")
    ed=PatchBasedMeshEditor(p.copy(),t.copy(),reject_boundary_loop_increase=True)
    t0=perf_counter()
    ed,info=anisotropic_local_remesh(ed,m,alpha_split=1.5,beta_collapse=.5,max_iter=2,
                                     do_global_smoothing=False,do_cleanup=True)
    t=np.asarray(ed.triangles)
    t=t[(t>=0).all(axis=1)]
    used,rev=np.unique(t,return_inverse=True)
    p=np.asarray(ed.points)[used]
    t=rev.reshape(-1,3)
    diagnostics,length=summarize(p,t,m)
    diagnostics.update(iterations=int(info["iter"]),converged=bool(info["converged"]),runtime_s=perf_counter()-t0)
    return p,t,diagnostics,length


def baseline():
    p,t,d,l=adapt(baseline_metric)
    pack("baseline.npz",p,t)
    dump("baseline.json",d)
    table("metric-edges.csv",["metric_length"],({"metric_length":x} for x in l))


def sweep(r):
    rows=[]
    for h in TARGETS:
        p,t,d,_=adapt(metric(h,r))
        rows.append({"ratio":r,"h0":h,**d})
        if h==.08:
            pack(f"example{r}.npz",p,t)
    table(f"sweep{r}.csv",list(rows[0]),rows)


def null():
    p,t,d,_=adapt(metric(.10,1))
    pack("null.npz",p,t)
    dump("null.json",d)


def report():
    b,n=read_json("baseline.json"),read_json("null.json")
    rows=[]
    for r in RATIOS:
        with (OUT/f"sweep{r}.csv").open() as f:
            rows.extend({k:(v=="True" if k=="converged" else float(v)) for k,v in row.items()} for row in csv.DictReader(f))
    table("sweep.csv",list(rows[0]),rows)
    all_mesh=[b,n,*rows]
    aspect=np.array([x["aspect_p90"] for x in rows]).reshape(3,3)
    counts=np.array([x["triangles"] for x in rows]).reshape(3,3)
    checks={
        "all_meshes_orientation_and_topology":len(all_mesh)==11 and all(q["min_signed_area"]>0 and
            q["euler"]==1 and q["nonmanifold_edges"]==0 for q in all_mesh),
        "all_meshes_square_boundary":all(q["bbox_error"]<=1e-12 and q["boundary_deviation"]<=1e-12 and
            abs(q["boundary_perimeter"]-4)<=1e-9 for q in all_mesh),
        "baseline_metric_edge_band":b["metric_target_fraction"]>=.8,
        "baseline_boundary_layer_aspect":b["near_to_far_aspect"]>=2.,
        "sweep_aspect_increases_with_ratio":bool((np.diff(aspect,axis=0)>=0).all()),
        "sweep_finer_target_increases_count":bool((np.diff(counts,axis=1)<=0).all()),
        "isotropic_quality":n["aspect_median"]<=1.6 and n["good_quality_fraction"]>=.85,
    }
    dump("validation.json",{"checks":checks,"baseline":b,"null":n,"triangle_counts":counts.tolist(),
                           "aspect_p90":aspect.tolist()})


def render():
    meshes=[unpack(name+".npz") for name in ("initial","baseline","null")]
    fig,axs=plt.subplots(1,3,figsize=(12,4),layout="constrained")
    for ax,(p,t),label in zip(axs,meshes,["Initial","Boundary-layer metric","Isotropic control"]):
        plot(ax,p,t,f"{label} • {len(t)} triangles")
    fig.savefig(OUT/"meshes.png",dpi=145)
    d=read_json("validation.json")
    fig,axs=plt.subplots(1,2,figsize=(8,4),layout="constrained")
    for ax,key,label,f in zip(axs,["triangle_counts","aspect_p90"],["Triangle count","90th percentile aspect"],[".0f",".2f"]):
        mat=np.asarray(d[key])
        ax.imshow(mat,cmap="YlGnBu",alpha=.60)
        for i in range(3):
            for j in range(3):
                ax.text(j,i,format(mat[i,j],f),ha="center",va="center")
        ax.set(xticks=range(3),xticklabels=TARGETS,yticks=range(3),yticklabels=RATIOS,
               xlabel="Base target h₀",ylabel="Requested aspect ratio",title=label)
    fig.savefig(OUT/"sweep.png",dpi=145)
    slides=[meshes[0]]+[unpack(f"example{r}.npz") for r in RATIOS]
    labels=["Initial mesh"]+[f"R={r}, h₀=0.08" for r in RATIOS]
    fig,ax=plt.subplots(figsize=(5,5),layout="constrained")
    def update(i):
        ax.clear()
        p,t=slides[i]
        plot(ax,p,t,f"{labels[i]} • {len(t)} triangles")
    FuncAnimation(fig,update,frames=4,interval=1000).save(OUT/"adaptation.gif",writer=PillowWriter(fps=1))


if __name__=="__main__":
    cmd=sys.argv[1]
    if cmd.startswith("sweep"):
        sweep(int(cmd[5:]))
    else:
        {"stage":stage,"baseline":baseline,"null":null,"report":report,"render":render}[cmd]()
