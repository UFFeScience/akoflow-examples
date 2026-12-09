"""Student-network inference, parameter fits and structure recovery."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from pgmpy.estimators import BayesianEstimator, HillClimbSearch, MaximumLikelihoodEstimator, PC
from pgmpy.factors.discrete import State, TabularCPD
from pgmpy.inference import ApproxInference, BeliefPropagation, VariableElimination
from pgmpy.models import DiscreteBayesianNetwork
from pgmpy.sampling import BayesianModelSampling
from scipy.special import rel_entr

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
SEED=42
EDGES=[("D","G"),("I","G"),("I","S"),("G","L")]
NAMES=dict(D="Difficulty",I="Intelligence",G="Grade",S="SAT",L="Letter")
SPEC=dict(D=([],[[.6],[.4]]),I=([],[[.7],[.3]]),
          G=(["D","I"],[[.30,.90,.05,.50],[.40,.08,.25,.30],[.30,.02,.70,.20]]),
          S=(["I"],[[.95,.20],[.05,.80]]),
          L=(["G"],[[.10,.40,.99],[.90,.60,.01]]))


def save(name,value):
    (OUT/(name+".json")).write_text(json.dumps(value,indent=2,allow_nan=False))


def read(name):
    return json.loads((OUT/(name+".json")).read_text())


def model():
    b=DiscreteBayesianNetwork(EDGES)
    counts={node:len(vals) for node,(_,vals) in SPEC.items()}
    b.add_cpds(*(TabularCPD(node,counts[node],vals,evidence=par or None,
                            evidence_card=[counts[x] for x in par] or None)
                 for node,(par,vals) in SPEC.items()))
    assert b.check_model()
    return b


def stage():
    save("ground-truth",dict(seed=SEED,edges=EDGES,variables=NAMES,conditional_tables=SPEC))
    BayesianModelSampling(model()).forward_sample(size=5000,seed=SEED,
        show_progress=False,n_jobs=1).to_csv(OUT/"samples.csv",index=False)


def inference():
    b=model()
    results={}
    for i,(target,evidence) in enumerate([("G",{"L":0,"S":1}),("I",{"G":2})]):
        ve=VariableElimination(b).query([target],evidence=evidence,show_progress=False).values
        bp=BeliefPropagation(b).query([target],evidence=evidence,show_progress=False).values
        weighted=BayesianModelSampling(b).likelihood_weighted_sample(
            evidence=[State(k,v) for k,v in evidence.items()],size=10000,
            seed=SEED+i,show_progress=False,n_jobs=1)
        # ApproxInference aggregates sampled states, so use its public query on
        # a seeded resample with probabilities proportional to the evidence weights.
        draw=weighted.sample(n=10000,replace=True,weights="_weight",random_state=SEED+i).drop(columns="_weight")
        approx=ApproxInference(b).query([target],samples=draw,show_progress=False,
                   state_names={target:list(range(len(ve)))}).values
        results[target]=dict(evidence=evidence,ve=ve.tolist(),bp=bp.tolist(),approx=approx.tolist(),
            exact_max=float(max(abs(ve-bp))),approx_max=float(max(abs(ve-approx))),
            normalized=all(np.isclose(np.sum(x),1,rtol=0,atol=1e-10) and np.all((x>=0)&(x<=1))
                           for x in [ve,bp,approx]))
    save("inference",results)


def parameters():
    b=model()
    data=pd.read_csv(OUT/"samples.csv")
    rows={}
    for label, cpds in [
        ("MLE",MaximumLikelihoodEstimator(b,data).get_parameters(n_jobs=1)),
        ("BDeu",BayesianEstimator(b,data).get_parameters(prior_type="BDeu",equivalent_sample_size=10,n_jobs=1))]:
        rows[label]={}
        for q in cpds:
            p=b.get_cpds(q.variable)
            axes=[q.variables.index(k) for k in p.variables]
            est=q.values.transpose(axes).reshape(p.variable_card,-1)
            truth=p.get_values()
            l1=np.mean(np.sum(abs(truth-est),axis=0))
            kl=np.mean(np.sum(rel_entr(truth,est),axis=0))
            rows[label][q.variable]=dict(mean_l1=float(l1),mean_kl=float(kl),values=est.tolist())
    save("parameters",rows)


def structure():
    data=pd.read_csv(OUT/"samples.csv").astype("category")
    hc=HillClimbSearch(data).estimate(scoring_method="bic-d",show_progress=False)
    pc=PC(data).estimate(variant="stable",ci_test="chi_square",return_type="pdag",
                        significance_level=.01,n_jobs=1,show_progress=False)
    truth=set(map(frozenset,EDGES))
    results={}
    for label,g in [("BIC hill climb",hc),("PC",pc)]:
        if label=="PC":
            directed=set(g.directed_edges)
            unoriented={tuple(sorted(e)) for e in g.undirected_edges}
        else:
            directed=set(g.edges())
            unoriented=set()
        skeleton={frozenset(e) for e in directed|unoriented}
        shd=len(skeleton^truth)
        reversals=sum((v,u) in directed for u,v in EDGES)
        results[label]=dict(directed=sorted(directed),undirected=sorted(unoriented),
            skeleton_f1=2*len(skeleton&truth)/(len(skeleton)+len(truth)),
            skeleton_shd=shd,shd_counting_reversals=shd+reversals)
    save("structure",results)


def report():
    i,p,s=[read(n) for n in ("inference","parameters","structure")]
    checks=dict(exact=all(v["normalized"] and v["exact_max"]<=1e-10 for v in i.values()),
                approx=all(v["approx_max"]<=.03 for v in i.values()),
                parameters=all(np.mean([v["mean_l1"] for v in row.values()])<=.05 for row in p.values()),
                structure=all(v["skeleton_f1"]>=.85 and v["shd_counting_reversals"]<=2 for v in s.values()))
    save("validation",dict(checks={k:bool(v) for k,v in checks.items()},inference=i,parameters=p,structure=s))


def render():
    i,p,s=[read(n) for n in ("inference","parameters","structure")]
    fig,axes=plt.subplots(1,2,figsize=(9,3.5),layout="constrained")
    for ax,(key,v) in zip(axes,i.items()):
        x=np.arange(len(v["ve"]))
        for j,method in enumerate(("ve","bp","approx")):
            ax.bar(x+.22*(j-1),v[method],width=.21,label=method.upper())
        ax.set(xticks=x,ylabel="Posterior probability",title=NAMES[key]);ax.legend()
    fig.savefig(OUT/"posterior.png",dpi=150);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(9,3.5),layout="constrained")
    nodes=list(NAMES)
    for ax,key in zip(axes,("mean_l1","mean_kl")):
        for j,(label,values) in enumerate(p.items()):
            ax.bar(np.arange(5)+.35*j,[values[k][key] for k in nodes],width=.35,label=label)
        ax.set(xticks=np.arange(5)+.175,xticklabels=nodes,title=key.replace("_"," ").upper());ax.legend()
    fig.savefig(OUT/"parameter-error.png",dpi=150);plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(11,3.4),layout="constrained")
    pos=dict(D=(-1,1),I=(1,1),G=(-.5,0),S=(1,0),L=(-.5,-1))
    for ax,(label,v) in zip(axes,[("Ground truth",dict(directed=EDGES,undirected=[])),*s.items()]):
        g=nx.DiGraph();g.add_nodes_from(NAMES);g.add_edges_from(v["directed"])
        nx.draw_networkx(g,pos,ax=ax,node_color="#d6ecff",arrowsize=17,node_size=850)
        nx.draw_networkx_edges(g,pos,edgelist=v["undirected"],ax=ax,arrows=False,style="dashed")
        ax.set_title(label);ax.set_axis_off()
    fig.savefig(OUT/"structure.png",dpi=150)


{"stage":stage,"inference":inference,"parameters":parameters,"structure":structure,
 "report":report,"render":render}[sys.argv[1]]()
