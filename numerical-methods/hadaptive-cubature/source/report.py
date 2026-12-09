"""Summarize quadrature data and render measured convergence plots."""
import csv
import json
from pathlib import Path
import sys

OUT=Path("outputs")

def table(name):
    with (OUT/f"{name}.csv").open() as f:
        return list(csv.DictReader(f))

def report():
    b,s,p=(table(k) for k in ("baseline","sweep","polynomial"))
    smooth=[r for r in b if r["integrand"]=="smooth"]
    singular=[r for r in b if r["integrand"]=="singular"]
    curves=[[float(r["absolute_error"]) for r in s if r["shape"]==shape
             and r["method"]=="adaptive" and float(r["alpha"])==a]
            for shape in ("triangle","square") for a in (.5,.8)]
    adaptive=[r for r in b+s+p if r["method"]=="adaptive"]
    result=dict(checks=dict(smooth_accuracy=max(float(r["absolute_error"]) for r in smooth)<1e-7,
        singular_accuracy=max(float(r["absolute_error"]) for r in singular)<1e-3,
        polynomial_exactness=max(float(r["absolute_error"]) for r in p)<1e-12,
        tightening_improves=all(c[-1]<c[0] for c in curves)),
        adaptive_cases=len(adaptive),cap_hits=sum(int(r["subdivisions"])==12000 for r in adaptive),
        worst_singular_baseline_error=max(float(r["absolute_error"]) for r in singular),
        worst_polynomial_error=max(float(r["absolute_error"]) for r in p))
    (OUT/"validation.json").write_text(json.dumps(result,indent=2)+"\n")

def render():
    import matplotlib.pyplot as plt
    import numpy as np
    x=np.linspace(.002,1,300)
    fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    xx,yy=np.meshgrid(x,x)
    z=np.where(xx+yy<=1,np.power(xx,-.5),np.nan)
    im=axes[0].pcolormesh(xx,yy,z,cmap="magma",shading="auto")
    axes[0].set(aspect="equal",xlabel="x",ylabel="y",title="Triangle input, exponent 0.5")
    fig.colorbar(im,ax=axes[0],label="Integrand")
    for a in (0,.5,.8): axes[1].loglog(x,x**(-a),label=f"α={a:g}")
    axes[1].set(xlabel="Distance from singular face",ylabel="x^(-α)",title="Boundary growth")
    axes[1].legend();fig.savefig(OUT/"integrands.png",dpi=150);plt.close(fig)
    s=table("sweep")
    fig,axes=plt.subplots(1,2,figsize=(10,4.3),layout="constrained",sharey=True)
    for ax,shape in zip(axes,("triangle","square")):
        for i,a in enumerate((.5,.8)):
            for method,style in (("adaptive","o-"),("uniform","s--")):
                rows=[r for r in s if r["shape"]==shape and r["method"]==method and float(r["alpha"])==a]
                ax.loglog([int(r["evaluations"]) for r in rows],
                          [max(float(r["absolute_error"]),1e-16) for r in rows],style,
                          color=f"C{i}",label=f"{method}, α={a:g}")
        ax.set(title=shape.title(),xlabel="Function evaluations")
    axes[0].set_ylabel("Absolute error")
    axes[1].legend(fontsize=8);fig.savefig(OUT/"convergence.png",dpi=150);plt.close(fig)
    b=table("baseline");fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    for kind,marker in (("smooth","o"),("singular","s")):
        rows=[r for r in b if r["integrand"]==kind]
        ax.semilogy([r["shape"] for r in rows],[max(float(r["absolute_error"]),1e-16) for r in rows],
                    marker=marker,linestyle="none",label=kind)
    ax.set(title="Baseline error by integration domain",ylabel="Absolute error (floor 10⁻¹⁶)")
    ax.legend();fig.savefig(OUT/"domains.png",dpi=150)

if __name__=="__main__":
    {"report":report,"render":render}[sys.argv[1]]()
