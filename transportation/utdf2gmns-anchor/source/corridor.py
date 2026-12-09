"""Offline conversion and anchor sensitivity for the Bullhead City example."""
from pathlib import Path
from tempfile import TemporaryDirectory
import io
import json
import shutil
import sys
import zipfile
import numpy as np
import pandas as pd

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
ANCHOR=(-114.59807666698381,35.02605198650903)
GRID=(-.001,0.,.001)

def emit(n,obj):
    (OUT/n).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")

def sections(p):
    out={}
    for line in p.read_text().splitlines():
        if line.startswith("[") and line.endswith("]"):
            key=line[1:-1];out[key]=[]
        elif line.strip():out[key].append(line)
    return out

def stage():
    shutil.copyfile("/app/bullhead.csv",OUT/"bullhead.csv")
    s=sections(OUT/"bullhead.csv")
    s["Nodes"]=s["Nodes"][:2]+["39,1,0,0,0,,,,,,","40,1,100,100,0,,,,,,"]
    for k in ("Links","Lanes","Timeplans","Phases"):s[k]=s[k][:2]
    (OUT/"isolated.csv").write_text("".join(f"[{k}]\n"+"\n".join(v)+"\n" for k,v in s.items()))

def convert(path, dest, dx=0.,dy=0.):
    from utdf2gmns import UTDF2GMNS
    m=UTDF2GMNS(path)
    m.geocode_utdf_intersections(single_intersection_coord={
        "INTID":"39","x_coord":float(ANCHOR[0]+dx),"y_coord":float(ANCHOR[1]+dy)})
    if not m.utdf_to_gmns(output_dir=str(dest),incl_utdf=False):
        raise RuntimeError("conversion did not report success")
    n=pd.read_csv(dest/"node.csv",dtype={"node_id":str}).set_index("node_id").sort_index()
    e=pd.read_csv(dest/"link.csv",dtype={"from_node_id":str,"to_node_id":str})
    return n,e

def baseline():
    with TemporaryDirectory() as d:
        dest=Path(d)
        n,e=convert(OUT/"bullhead.csv",dest)
        for f in ("node.csv","link.csv"):shutil.copyfile(dest/f,OUT/f)
        with zipfile.ZipFile(OUT/"gmns.zip","w",compression=zipfile.ZIP_DEFLATED) as z:
            for f in sorted(dest.glob("*.csv")):z.write(f,f.name)
    xy=n[["x_coord","y_coord"]].to_numpy()
    emit("baseline.json",dict(nodes=len(n),links=len(e),coordinates_in_range=bool(
        np.isfinite(xy).all() and (np.abs(xy-ANCHOR)<.1).all()),
        referential_integrity=bool(set(e.from_node_id).union(e.to_node_id)<=set(n.index)),
        anchor_error=float(np.max(np.abs(n.loc["39",["x_coord","y_coord"]].to_numpy(dtype=float)-ANCHOR)))))

def topology(e):
    return sorted(zip(e.from_node_id,e.to_node_id))

def sweep():
    with TemporaryDirectory() as d:
        root=Path(d)
        ref,links=convert(OUT/"bullhead.csv",root/"reference")
        data=[]
        for i,(dx,dy) in enumerate((a,b) for a in GRID for b in GRID):
            if (dx,dy)==(0.,0.): n,e=ref,links
            else:n,e=convert(OUT/"bullhead.csv",root/str(i),dx,dy)
            shift=n.loc[ref.index,["x_coord","y_coord"]].to_numpy()-ref[["x_coord","y_coord"]].to_numpy()
            median=np.median(shift,axis=0)
            length_error=None
            if "length" in links and "link_id" in links and set(e.link_id)==set(links.link_id):
                l=e.set_index("link_id").loc[links.link_id,"length"].to_numpy(dtype=float)
                length_error=float(np.max(np.abs(l-links.length.to_numpy(dtype=float))))
            data.append(dict(delta_lon=dx,delta_lat=dy,nodes=len(n),links=len(e),
                topology_unchanged=topology(e)==topology(links) and n.index.equals(ref.index),
                median_delta_lon=median[0],median_delta_lat=median[1],
                median_error=float(np.max(np.abs(median-[dx,dy]))),
                worst_node_error=float(np.max(np.abs(shift-[dx,dy]))),max_link_length_change=length_error))
    pd.DataFrame(data).to_csv(OUT/"anchor-sweep.csv",index=False)

def null():
    with TemporaryDirectory() as d:
        try:
            n,e=convert(OUT/"isolated.csv",Path(d))
        except (ValueError,KeyError,IndexError) as error:
            emit("null.json",dict(preserved=False,error=f"{type(error).__name__}: {error}"))
            return
    emit("null.json",dict(nodes=len(n),links=len(e),preserved=len(n)==2 and len(e)==0))

def report():
    b=json.loads((OUT/"baseline.json").read_text())
    z=json.loads((OUT/"null.json").read_text())
    q=pd.read_csv(OUT/"anchor-sweep.csv")
    lengths=q.max_link_length_change.dropna()
    emit("validation.json",dict(checks=dict(
        baseline_integrity=b["nodes"]>0 and b["links"]>0 and b["referential_integrity"] and b["coordinates_in_range"],
        anchor_recovered=b["anchor_error"]<=1e-6,
        translation=bool(q.topology_unchanged.all() and q.median_error.le(1e-5).all()),
        isolated_nodes=z["preserved"]),baseline=b,null=z,maximum_median_error=float(q.median_error.max()),
        maximum_node_error=float(q.worst_node_error.max()),maximum_link_length_change=float(lengths.max()) if len(lengths) else None))

def render():
    import matplotlib.pyplot as plt
    n=pd.read_csv(OUT/"node.csv",dtype={"node_id":str}).set_index("node_id")
    e=pd.read_csv(OUT/"link.csv",dtype={"from_node_id":str,"to_node_id":str})
    s=sections(OUT/"bullhead.csv")
    x=pd.read_csv(io.StringIO("\n".join(s["Nodes"][1:])),dtype={"INTID":str})
    fig,axes=plt.subplots(1,2,figsize=(8,5.6),layout="constrained")
    axes[0].scatter(x.X,x.Y,s=12);axes[0].set(xlabel="UTDF X (ft)",ylabel="UTDF Y (ft)",title="Input intersection layout")
    ax=axes[1]
    for a,b in zip(e.from_node_id,e.to_node_id):
        if a in n.index and b in n.index:
            ax.plot(n.loc[[a,b],"x_coord"],n.loc[[a,b],"y_coord"],color="#4c768b",lw=1)
    ax.scatter(n.x_coord,n.y_coord,s=11,color="#294757")
    ax.scatter(*ANCHOR,color="#dd632b",label="Supplied anchor",zorder=3)
    ax.legend();ax.set(xlabel="Longitude (°)",ylabel="Latitude (°)",title="Converted GMNS corridor")
    axes[0].set_aspect("equal");ax.set_aspect(1/np.cos(np.radians(ANCHOR[1])))
    ax.ticklabel_format(useOffset=False)
    fig.savefig(OUT/"corridor.png",dpi=145);plt.close(fig)
    q=pd.read_csv(OUT/"anchor-sweep.csv")
    fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    axes[0].scatter(q.delta_lon*1000,q.delta_lat*1000,facecolors="none",edgecolors="C0",s=110,label="Applied")
    axes[0].scatter(q.median_delta_lon*1000,q.median_delta_lat*1000,color="C1",s=14,label="Median output shift")
    axes[0].set(aspect="equal",xlabel="Longitude shift (mdeg)",ylabel="Latitude shift (mdeg)")
    axes[0].legend(fontsize=8)
    m=q.pivot(index="delta_lat",columns="delta_lon",values="worst_node_error").to_numpy()*1e6
    im=axes[1].imshow(m,origin="lower",cmap="viridis")
    axes[1].set(title="Worst node shift residual",xlabel="Anchor longitude shift (mdeg)",ylabel="Anchor latitude shift (mdeg)",
               xticks=range(3),yticks=range(3),xticklabels=(-1,0,1),yticklabels=(-1,0,1))
    fig.colorbar(im,ax=axes[1],label="Microdegrees")
    fig.savefig(OUT/"perturbations.png",dpi=145)

if __name__=="__main__":globals()[sys.argv[1]]()
