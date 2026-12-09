"""Validate D8 area accounting and render routed terrain."""
import csv
import json
from pathlib import Path
import sys
import numpy as np

OUT=Path("outputs")
DEPTHS=(0,4,12,24)
def rows(n):
    with (OUT/f"{n}.csv").open() as f:
        return list(csv.DictReader(f))
def array(n):
    return np.loadtxt(OUT/f"{n}.csv",delimiter=",")
def report():
    before,after=rows("baseline")
    ramp,=rows("ramp")
    sweep=[r for r in rows("sweep") if r["breached"]=="true"]
    residual=max(abs(float(r["boundary_area"])-int(r["n"])**2) for r in [after,ramp,*sweep])
    checks=dict(area_conservation=residual<1e-8,
                all_interior_drains=all(int(r["uncovered"])==0 and int(r["interior_outlets"])==0 for r in [after,*sweep]),
                planted_pits_routed=int(before["interior_outlets"])>0 and int(after["interior_outlets"])==0,
                ramp_exact=float(ramp["max_interior_error"])==0)
    data=dict(checks=checks,max_boundary_area_residual=residual,ramp_max_error=float(ramp["max_interior_error"]),
              baseline_pits_before=int(before["interior_outlets"]),baseline_pits_after=int(after["interior_outlets"]),
              recovery_cases=len(sweep))
    (OUT/"validation.json").write_text(json.dumps(data,indent=2)+"\n")

def render():
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation,PillowWriter
    fig,axes=plt.subplots(1,3,figsize=(11,4),layout="constrained")
    source=axes[0].imshow(array("dem"),cmap="terrain")
    fig.colorbar(source,ax=axes[0],label="Synthetic elevation")
    axes[0].set_title("Input multibasin DEM")
    maximum=max(np.log10(array("after").max()),np.log10(array("before").max()))
    for ax,name,title in zip(axes[1:],("before","after"),("Pits not drained","Breach routing")):
        im=ax.imshow(np.log10(np.maximum(array(name),1)),cmap="viridis",vmin=0,vmax=maximum)
        ax.set_title(title)
    for ax in axes: ax.set(xticks=[],yticks=[])
    fig.colorbar(im,ax=axes[1:],label="log₁₀ contributing cells")
    fig.savefig(OUT/"routing.png",dpi=145);plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,5),layout="constrained")
    c=array("catchments").astype(int)
    rng=np.random.default_rng(42)
    colors=rng.uniform(.15,.9,(c.max()+1,3));colors[0]=.1
    ax.imshow(colors[c]);ax.set(title="Breach-routed outlet catchments",xticks=[],yticks=[])
    fig.savefig(OUT/"catchments.png",dpi=145);plt.close(fig)
    data=[np.log10(np.maximum(array(f"depth-{d}"),1)) for d in DEPTHS]
    fig,ax=plt.subplots(figsize=(4.5,4),layout="constrained")
    im=ax.imshow(data[0],cmap="viridis",vmin=0,vmax=max(a.max() for a in data))
    ax.set(xticks=[],yticks=[]);fig.colorbar(im,ax=ax,label="log₁₀ contributing cells")
    def frame(i):
        im.set_data(data[i])
        ax.set_title(f"Breach routing | pit depth {DEPTHS[i]} units")
    anim=FuncAnimation(fig,frame,frames=len(data),interval=950)
    anim.save(OUT/"pit-depth.gif",writer=PillowWriter(fps=1),dpi=105)
    plt.close(fig)

if __name__=="__main__":
    {"report":report,"render":render}[sys.argv[1]]()
