"""Aggregate NON-GON counts and render independently generated geometry."""
import json
import sys
from pathlib import Path

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)

def read(name):
    x=OUT/name
    if not x.exists():
        links=sorted(Path("inputs").rglob(name))
        if len(links)!=1:
            raise ValueError(f"Expected one {name}: {links}")
        x=links[0]
    return json.loads(x.read_text())

if __name__=="__main__":
    data=read("baseline.json")
    edges=read("edges.json")
    null=read("null.json")
    pq=[r for r in data if r["group"]=="PQ"]
    sd=[r for r in data if r["group"]=="SD"]
    edgepq=[r for r in edges if r["group"]=="edge/PQ"]
    edgesd=[r for r in edges if r["group"]=="edge/SD"]
    if sys.argv[1]=="report":
        gates=dict(all_random_rows=len(data)==6 and all(r["rows"]==2000 for r in data),
                   pq_target=all(abs(r["accuracy"]-r["reference"])<=.001 for r in pq),
                   sd_target=all(r["rmse"] is not None and abs(r["rmse"]-r["reference"])<=.0001 for r in sd),
                   edge_pq_target=all(r["pass"]==r["reference"] for r in edgepq),
                   null_positive=all(not r.get("falsePositive") and not r.get("invalid") and
                                     ("min" not in r or (r["min"] is not None and r["min"]>0)) for r in null.values()))
        (OUT/"validation.json").write_text(json.dumps(dict(checks=gates,baseline=data,edges=edges,null=null),indent=2)+"\n")
    else:
        import matplotlib.pyplot as plt
        from matplotlib.patches import Ellipse, Rectangle
        fig,axes=plt.subplots(1,2,figsize=(8,4),layout="constrained")
        for ax,offset,title in zip(axes,(1.1,3.1),("Overlap","Separation")):
            ax.add_patch(Ellipse((0,0),2,1,angle=30,alpha=.65,color="#2185a2"))
            ax.add_patch(Ellipse((offset,.3),2.1,1.3,angle=-25,alpha=.65,color="#e88346"))
            ax.set(xlim=(-1.4,4.5),ylim=(-1.5,1.7),aspect="equal",title=title,xlabel="x",ylabel="y")
        fig.suptitle("Synthetic shapes illustrating the proximity-query input")
        fig.savefig(OUT/"input.png",dpi=150)
        plt.close(fig)
        fig,axes=plt.subplots(1,2,figsize=(11,4.2),layout="constrained")
        for ax,rows,key,scale,title in zip(axes,(pq,sd),("accuracy","rmse"),(100,1),
                                           ("Collision agreement (%)","Distance RMSE")):
            ys=range(len(rows))
            ax.barh(ys,[(r[key] or 0)*scale for r in rows],label="This run")
            ax.scatter([r["reference"]*scale for r in rows],ys,color="#e58443",label="Reference",zorder=3)
            ax.set(yticks=list(ys),yticklabels=[r["pair"] for r in rows],title=title)
            ax.legend()
        fig.savefig(OUT/"baseline.png",dpi=150)
        plt.close(fig)
        fig,axes=plt.subplots(1,2,figsize=(12,4),layout="constrained")
        axes[0].barh([r["pair"] for r in edgepq],[r["pass"] for r in edgepq],label="Matched")
        axes[0].scatter([r["reference"] for r in edgepq],range(len(edgepq)),color="#dc813e",label="Reference")
        axes[0].set(title="Edge proximity queries",xlabel="Matches")
        axes[0].legend()
        axes[1].barh([r["pair"] for r in edgesd],[r["overlapBad"] for r in edgesd],label="Overlap")
        axes[1].barh([r["pair"] for r in edgesd],[r["sepBad"] for r in edgesd],
                     left=[r["overlapBad"] for r in edgesd],label="Separated")
        axes[1].set(title="Edge distance discrepancies",xlabel="Outside tolerance")
        axes[1].legend()
        fig.savefig(OUT/"edges.png",dpi=150)
        plt.close(fig)
