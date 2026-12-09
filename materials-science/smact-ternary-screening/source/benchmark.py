"""Screen discrete ternary compositions with bundled SMACT oxidation data."""
import csv
import json
from pathlib import Path
import sys
from time import perf_counter
import matplotlib.pyplot as plt
import numpy as np
from smact import Element
from smact.screening import smact_filter

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
THRESHOLDS=(2,4,6,8)
SETS=("icsd24","smact14")
SPACES={"Zn-Sn-O":(2,1,4),"Cu-In-Se":(1,1,2),"Ba-Ti-O":(1,1,3)}

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    save("spaces",dict(spaces=SPACES,thresholds=THRESHOLDS,tables=SETS,
        baseline=dict(threshold=8,table="icsd24"),control={"Na":[1],"K":[1],"Li":[1]}))
    (OUT/"alkali-states.txt").write_text("Na 1\nK 1\nLi 1\n")

def get(space,n,table):
    rows=smact_filter([Element(k) for k in space.split("-")],threshold=n,oxidation_states_set=table)
    return sorted({(tuple(int(q) for q in v),tuple(int(q) for q in r)) for _,v,r in rows})

def baseline():
    cfg=read("spaces")
    results={}
    for k,ref in cfg["spaces"].items():
        rows=get(k,cfg["baseline"]["threshold"],cfg["baseline"]["table"])
        ratios=sorted({r for _,r in rows})
        results[k]=dict(known_recovered=tuple(ref) in ratios,known_ratio=ref,formulas=len(ratios),
            assignments=len(rows),ratios=ratios,states=[dict(oxidation=o,ratio=r) for o,r in rows],
            all_neutral=all(sum(q*n for q,n in zip(o,r))==0 for o,r in rows))
    save("baseline",results)

def sweep():
    cfg=read("spaces")
    out=[]
    for k in cfg["spaces"]:
        for table in cfg["tables"]:
            for n in cfg["thresholds"]:
                t=perf_counter()
                rows=get(k,n,table)
                out.append(dict(space=k,table=table,threshold=n,formulas=len({r for _,r in rows}),
                    assignments=len(rows),screen_seconds=perf_counter()-t))
    save("sweep",out)

def controls():
    rows=get("Na-K-Li",8,str(OUT/"alkali-states.txt"))
    save("controls",dict(space="Na-K-Li",oxidation_states=[1,1,1],assignments=len(rows),
        neutral_possible=any(sum(q*n for q,n in zip(o,r))==0 for o,r in rows)))

def report():
    a,b,c=map(read,("baseline","sweep","controls"))
    groups=[[v for v in b if v["space"]==k and v["table"]==t] for k in SPACES for t in SETS]
    checks=dict(known_formula_recall=all(x["known_recovered"] and x["formulas"]>0 for x in a.values()),
        charge_balance=all(x["all_neutral"] for x in a.values()),
        threshold_monotonicity=all(all(x[f]<=y[f] for x,y in zip(g,g[1:])) for g in groups for f in ("formulas","assignments")),
        charge_null=c["assignments"]==0 and not c["neutral_possible"])
    save("validation",dict(checks=checks,baseline=a,sweep=b,controls=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(b[0]));w.writeheader();w.writerows(b)
    with (OUT/"compositions.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("space","n1","n2","n3","oxidation1","oxidation2","oxidation3"))
        for k,v in a.items():
            for x in v["states"]:w.writerow((k,*x["ratio"],*x["oxidation"]))

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    a,b=map(read,("baseline","sweep"))
    fig,axs=plt.subplots(1,3,figsize=(11,4),layout="constrained")
    verts=np.array([[0.,0.],[1.,0.],[.5,np.sqrt(3)/2]])
    poly=np.vstack((verts,verts[0]))
    for ax,k in zip(axs,SPACES):
        ax.plot(*poly.T,c="gray")
        v=np.asarray(a[k]["ratios"]).reshape(-1,3)
        if len(v):ax.scatter(*((v/v.sum(axis=1,keepdims=True))@verts).T,s=13,alpha=.55)
        q=np.asarray(SPACES[k],float)
        ax.scatter(*((q/q.sum())@verts),marker="*",s=110,facecolor="none",edgecolor="crimson")
        for n,(x,y) in zip(k.split("-"),verts):ax.text(x,y+.045,n,ha="center")
        ax.set_title(f"{k} · {len(v)} ratios");ax.set_aspect("equal");ax.set_axis_off()
    finish(fig,"ternaries")
    fig,axs=plt.subplots(1,3,figsize=(11,4),layout="constrained")
    for ax,k in zip(axs,SPACES):
        for t in SETS:
            r=[v for v in b if v["space"]==k and v["table"]==t]
            ax.plot([v["threshold"] for v in r],[v["formulas"] for v in r],"o-",label=t)
        ax.set(title=k,xlabel="Maximum stoichiometric coefficient",ylabel="Unique ratios")
    axs[-1].legend();finish(fig,"sweep")
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    x=np.arange(len(a))
    ax.bar(x-.17,[v["formulas"] for v in a.values()],.34,label="Unique ratios")
    ax.bar(x+.17,[v["assignments"] for v in a.values()],.34,label="Oxidation assignments")
    ax.set(xticks=x,xticklabels=list(a),ylabel="Count",title="ICSD24 with a stoichiometric ceiling of 8")
    ax.legend();finish(fig,"counts")

if __name__=="__main__":
    {f.__name__:f for f in (stage,baseline,sweep,controls,report,render)}[sys.argv[1]]()
