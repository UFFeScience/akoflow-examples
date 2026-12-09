"""Four seeded Pareto benchmarks with independent numerical references."""
import csv
import json
from importlib.metadata import version
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.algorithms.moo.nsga3 import NSGA3
from pymoo.core.callback import Callback
from pymoo.indicators.hv import HV
from pymoo.indicators.igd import IGD
from pymoo.optimize import minimize
from pymoo.problems import get_problem
from pymoo.util.ref_dirs import get_reference_directions

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
NAMES = ("zdt1", "zdt3", "dtlz2", "bnh")
SEGMENTS = [(0,.0830015349),(.1822287280,.2577623634),(.4093136748,.4538821041),
            (.6183967944,.6525117038),(.8233317983,.8518328654)]


def write(name, value):
    (OUT/f"{name}.json").write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def stage():
    write("manifest", {"seed":42,"pymoo":version("pymoo"),"generations":dict(zip(NAMES,[200,200,200,150])),
                       "reference_direction_partitions":12,"hv_reference":{"zdt1":[1.1,1.1],
                       "zdt3":[1.1,1.1],"dtlz2":[1.1]*3,"bnh":[150,70]}})


def reference(name):
    if name=="dtlz2":
        directions=get_reference_directions("das-dennis",3,n_partitions=36)
        return directions/np.linalg.norm(directions,axis=1,keepdims=True)
    if name=="bnh":
        # x1=x2 until the x2<=3 box boundary, followed by x2=3.
        x=np.linspace(0,5,1000)
        y=np.minimum(x,3)
        return np.column_stack([4*(x*x+y*y),(x-5)**2+(y-5)**2])
    x=(np.concatenate([np.linspace(a,b,120) for a,b in SEGMENTS])
       if name=="zdt3" else np.linspace(0,1,600))
    y=1-np.sqrt(x)
    if name=="zdt3":
        y-=x*np.sin(10*np.pi*x)
    return np.column_stack([x,y])


class Trace(Callback):
    def __init__(self,igd,hv):
        super().__init__()
        self.igd,self.hv=igd,hv
        self.rows=[]

    def notify(self,algorithm):
        step=algorithm.n_gen
        if step!=1 and step%10:
            return
        valid=algorithm.opt.get("CV").ravel()<=1e-9
        f=algorithm.opt.get("F")[valid]
        self.rows.append(dict(generation=step,evaluations=algorithm.evaluator.n_eval,
                              feasible=len(f),igd=float(self.igd(f)) if len(f) else None,
                              hv=float(self.hv(f)) if len(f) else 0.))


def benchmark(name):
    cfg=read("manifest")
    p=get_problem(name)
    exact=reference(name)
    igd=IGD(exact)
    hv=HV(ref_point=np.array(cfg["hv_reference"][name]))
    directions=get_reference_directions("das-dennis",3,n_partitions=12) if name=="dtlz2" else None
    algo=NSGA3(ref_dirs=directions) if directions is not None else NSGA2(pop_size=100)
    res=minimize(p,algo,("n_gen",cfg["generations"][name]),seed=cfg["seed"],callback=Trace(igd,hv))
    f=np.atleast_2d(res.F)
    cv=float(np.max(res.CV))
    rows=res.algorithm.callback.rows
    metrics=dict(igd=float(igd(f)),hv=float(hv(f)),max_cv=cv,
                 distinct=int(len(np.unique(np.round(f,9),axis=0))),seconds=res.exec_time)
    if name=="zdt3":
        metrics["segments"]=[bool(np.any((f[:,0]>=a)&(f[:,0]<=b))) for a,b in SEGMENTS]
    if name=="dtlz2":
        metrics["radial_error"]=float(np.mean(np.abs(np.linalg.norm(f,axis=1)-1)))
    if name=="bnh":
        metrics.update(hv20=next(r["hv"] for r in rows if r["generation"]==20),hv150=rows[-1]["hv"])
    write(name,dict(metrics=metrics,trajectory=rows,front=f.tolist(),reference=exact.tolist()))


def report():
    results={name:read(name)["metrics"] for name in NAMES}
    a,b,c,d=(results[k] for k in NAMES)
    checks=dict(zdt1_igd=a["igd"]<=.015,zdt1_hv=a["hv"]>=.65,zdt3_igd=b["igd"]<=.020,
                zdt3_segments=all(b["segments"]),dtlz2_igd=c["igd"]<=.060,
                dtlz2_radial=c["radial_error"]<=.020,bnh_feasible=d["max_cv"]<=1e-6,
                bnh_diversity=d["distinct"]>=40,bnh_hv_growth=d["hv150"]>d["hv20"])
    write("results",results)
    write("validation",checks)
    with (OUT/"metrics.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["problem","generation","evaluations","feasible","igd","hv"])
        w.writeheader()
        for name in NAMES:
            w.writerows(dict(row,problem=name) for row in read(name)["trajectory"])


def plot2(ax,name):
    data=read(name)
    ref=np.array(data["reference"])
    ax.scatter(*ref.T,s=4,c="#8c9ca4",label="Reference")
    ax.scatter(*np.array(data["front"]).T,s=12,c="#136c9b",label="Final front")
    ax.set(title=name.upper(),xlabel="Objective 1",ylabel="Objective 2")
    ax.legend()


def render():
    fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    for ax,name in zip(axes,NAMES[:2]):
        plot2(ax,name)
    fig.savefig(OUT/"zdt.png",dpi=150)
    plt.close(fig)
    fig=plt.figure(figsize=(6,5),layout="constrained")
    ax=fig.add_subplot(projection="3d")
    data=read("dtlz2")
    ax.scatter(*np.array(data["reference"]).T,s=3,alpha=.3,label="Unit-sphere reference")
    ax.scatter(*np.array(data["front"]).T,s=12,label="Final front")
    ax.set(xlabel="Objective 1",ylabel="Objective 2",zlabel="Objective 3")
    ax.legend()
    fig.savefig(OUT/"dtlz2.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    plot2(axes[0],"bnh")
    rows=read("bnh")["trajectory"]
    axes[1].plot([r["generation"] for r in rows],[r["hv"] for r in rows],"o-",ms=3)
    axes[1].set(xlabel="Generation",ylabel="Feasible hypervolume")
    fig.savefig(OUT/"bnh.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    action=sys.argv[1]
    if action in NAMES:
        benchmark(action)
    else:
        {"stage":stage,"report":report,"render":render}[action]()
