"""CDlib community recovery on synthetic graphs with planted labels."""
import csv
import itertools
import json
import random
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
from cdlib import NodeClustering, algorithms, evaluation

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
SEED=20261209
REGIMES={"strong":(.15,.005),"moderate":(.12,.025),"weak":(.08,.045)}
METHODS={"Louvain":lambda g: algorithms.louvain(g,randomize=SEED),
         "Leiden":lambda g: algorithms.leiden(g,seed=SEED),
         "Greedy":algorithms.greedy_modularity,
         "Label propagation":algorithms.label_propagation}


def write(name,value):
    (OUT/(name+".json")).write_text(json.dumps(value,indent=2,allow_nan=False))


def read(name):
    return json.loads((OUT/(name+".json")).read_text())


def save_fixture(name,g,truth):
    write(name,dict(nodes=list(g),edges=list(g.edges()),truth=truth))


def fixture(name):
    x=read(name)
    g=nx.Graph();g.add_nodes_from(x["nodes"]);g.add_edges_from(x["edges"])
    return g,NodeClustering(x["truth"],g,"Planted",overlap=name=="overlap")


def stage():
    truth=[list(range(100*i,100*(i+1))) for i in range(4)]
    for j,(name,(pin,pout)) in enumerate(REGIMES.items()):
        probs=np.full((4,4),pout);np.fill_diagonal(probs,pin)
        g=nx.stochastic_block_model([100]*4,probs,seed=SEED+j)
        save_fixture(name,g,truth)
    g=nx.Graph()
    overlap=[]
    for i in range(4):
        left=[72+2*((i-1)%4),73+2*((i-1)%4)]
        right=[72+2*i,73+2*i]
        group=list(range(18*i,18*(i+1)))+left+right
        overlap.append(group)
        g.add_edges_from(itertools.combinations(group,2))
    save_fixture("overlap",g,overlap)
    write("manifest",dict(seed=SEED,crisp_nodes=400,regimes=REGIMES,
                         overlap_nodes=len(g),overlap_nodes_with_two_memberships=8))


def compare_pair(a,b):
    return [float(fn(a,b).score) for fn in (evaluation.normalized_mutual_information,
         evaluation.adjusted_rand_index,evaluation.variation_of_information)]


def fit(g,name):
    np.random.seed(SEED)
    random.seed(SEED)
    return METHODS[name](g)


def crisp():
    rows={}; parts={}
    for regime in REGIMES:
        g,truth=fixture(regime)
        rows[regime]={}; parts[regime]={}
        for name in METHODS:
            clusters=fit(g,name)
            nmi,ari,vi=compare_pair(truth,clusters)
            rows[regime][name]=dict(nmi=nmi,ari=ari,vi=vi,
                q=float(evaluation.newman_girvan_modularity(g,clusters).score),
                conductance=float(evaluation.conductance(g,clusters).score),
                internal_density=float(evaluation.internal_edge_density(g,clusters).score),
                communities=len(clusters.communities))
            parts[regime][name]=[sorted(map(int,c)) for c in clusters.communities]
    write("crisp",rows);write("partitions",parts)


def overlapping():
    g,truth=fixture("overlap")
    random.seed(SEED);np.random.seed(SEED)
    rows={}
    for key,fit_result in [
            ("DEMON",algorithms.demon(g,epsilon=.25,min_com_size=3)),
            ("4-clique",algorithms.kclique(g,k=4))]:
        nodes=set(itertools.chain.from_iterable(fit_result.communities))
        rows[key]=dict(onmi=float(evaluation.overlapping_normalized_mutual_information_MGH(
            truth,fit_result).score),coverage=len(nodes)/len(g),
            communities=[sorted(map(int,c)) for c in fit_result.communities])
    write("overlapping",rows)


def comparison():
    results={}
    names=["Planted","Louvain","Greedy","Label propagation"]
    with (OUT/"pairwise.csv").open("w",newline="") as f:
        writer=csv.writer(f);writer.writerow(["regime","first","second","nmi","ari","vi"])
        for regime in REGIMES:
            g,truth=fixture(regime)
            p={names[0]:truth,**{k:fit(g,k) for k in names[1:]}}
            scores=np.array([[compare_pair(p[x],p[y]) for y in names] for x in names])
            for i,x in enumerate(names):
                for j,y in enumerate(names):
                    writer.writerow([regime,x,y,*scores[i,j]])
            results[regime]=dict(names=names,scores=scores.tolist(),
                self_max_error=float(np.max(abs(scores[np.arange(len(names)),np.arange(len(names))]
                    -np.array([1.,1.,0.])))),
                symmetry_max_error=float(np.max(abs(scores-scores.transpose(1,0,2)))))
    write("comparison",results)


def validate():
    c,o,t=[read(x) for x in ("crisp","overlapping","comparison")]
    means={k:float(np.mean([m["nmi"] for m in c[k].values()])) for k in REGIMES}
    checks=dict(strong_recovery=all(c["strong"][k]["nmi"]>=.95 and c["strong"][k]["ari"]>=.95
                                   and c["strong"][k]["q"]>=.60 for k in ("Louvain","Leiden")),
                mixing_monotonicity=means["strong"]>means["moderate"]>means["weak"],
                overlapping_recovery=max(m["onmi"] for m in o.values())>=.7,
                metric_invariants=all(max(v["self_max_error"],v["symmetry_max_error"])<=1e-12
                                      for v in t.values()))
    write("validation",dict(checks=checks,mean_nmi=means,
        overlap_nmi={k:v["onmi"] for k,v in o.items()}))


def render():
    c,t=[read(k) for k in ("crisp","comparison")]
    fig,axes=plt.subplots(1,3,figsize=(11,3.5),layout="constrained")
    for ax,regime in zip(axes,REGIMES):
        g,_=fixture(regime)
        a=nx.to_numpy_array(g,dtype=np.uint8)
        ax.imshow(a,cmap="binary",interpolation="none")
        for n in [99.5,199.5,299.5]:
            ax.axhline(n,color="#d94d43",lw=.4);ax.axvline(n,color="#d94d43",lw=.4)
        ax.set(title=regime.capitalize(),xlabel="Node",ylabel="Node")
    fig.savefig(OUT/"input-networks.png",dpi=145);plt.close(fig)
    fig,axes=plt.subplots(2,2,figsize=(10,7),layout="constrained")
    for ax,metric in zip(axes.flat,("nmi","ari","q","conductance")):
        for method in METHODS:
            ax.plot(list(REGIMES),[c[k][method][metric] for k in REGIMES],marker="o",label=method)
        ax.set(title=metric.upper(),xlabel="Mixing regime");ax.grid(alpha=.2)
    axes[0,0].legend(fontsize=8)
    fig.savefig(OUT/"recovery-and-quality.png",dpi=145);plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(12,4.5),layout="constrained")
    for ax,regime in zip(axes,REGIMES):
        x=t[regime]; names=x["names"]
        matrix=np.array(x["scores"])[:,:,0]
        im=ax.imshow(matrix,vmin=0,vmax=1,cmap="Blues")
        ax.set(title=regime.capitalize(),xticks=range(len(names)),yticks=range(len(names)),yticklabels=names)
        ax.set_xticklabels(names,rotation=40,ha="right")
        for i,j in np.ndindex(matrix.shape):
            ax.text(j,i,f"{matrix[i,j]:.2f}",ha="center",va="center",
                    color="white" if matrix[i,j]>.6 else "black",fontsize=8)
    fig.colorbar(im,ax=axes,label="NMI",shrink=.67)
    fig.savefig(OUT/"partition-similarity.png",dpi=145)


{"stage":stage,"crisp":crisp,"overlapping":overlapping,"comparison":comparison,
 "validate":validate,"render":render}[sys.argv[1]]()
