"""Synthetic time-series sensitivity benchmark using the pyDGSA library."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import pdist, squareform
from scipy.stats import qmc, spearmanr
from pyDGSA.cluster import KMedoids
from pyDGSA.dgsa import dgsa, dgsa_interactions

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
NAMES=["a","b","c","dummy_d","dummy_e","dummy_f"]
SEED=42
CLUSTERS=[2,3,5]
BOOTS=[500,1500,3000]

def file(name):
    local=OUT/name
    if local.exists():
        return local
    found=sorted(Path("inputs").rglob(name))
    if len(found)!=1:
        raise ValueError(f"Expected one {name}: {found}")
    return found[0]

def dump(name, data):
    (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")

def prepare():
    p=qmc.LatinHypercube(d=6,seed=SEED).random(600)*2-1
    t=np.linspace(0,1,20)
    a,b,c=p[:,:3].T
    y=(2*a[:,None]*(1+.2*t)+1.8*b[:,None]*np.cos(np.pi*t)
       +1.6*c[:,None]*np.sin(2*np.pi*t)+1.3*(a*b)[:,None]*np.sin(np.pi*t))
    pd.DataFrame(p,columns=NAMES).to_csv(OUT/"parameters.csv",index=False)
    np.save(OUT/"responses.npy",y)
    np.save(OUT/"distances.npy",squareform(pdist(y)))
    dump("design.json",dict(seed=SEED,active=NAMES[:3],inert=NAMES[3:],pair=["a","b"],time=t.tolist()))

def label(d,k,seed=SEED):
    labels, _=KMedoids(n_clusters=k,max_iter=200,random_state=seed).fit_predict(d)
    return np.asarray(labels)

def main_scores(p,labels,boots):
    np.random.seed(SEED+boots)
    x=dgsa(p,labels,parameter_names=NAMES,n_boots=boots,progress=False,confidence=True)
    values=x.reindex(NAMES)
    if values.isna().any().any():
        raise ValueError("Missing sensitivity estimates")
    return values

def score_column(df):
    return next(c for c in df.columns if "sensitivity" in c.lower() and "lower" not in c.lower() and "upper" not in c.lower())

def compute(phase):
    p=pd.read_csv(file("parameters.csv")).to_numpy()
    matrix=np.load(file("distances.npy"))
    if phase=="baseline":
        labels=label(matrix,3)
        main_scores(p,labels,3000).to_csv(OUT/"main_effects.csv",index_label="parameter")
        np.random.seed(SEED+1700)
        inter=dgsa_interactions(p,labels,cond_parameters=NAMES[:3],parameter_names=NAMES,
                                n_boots=500,progress=False,output="mean")
        inter.to_csv(OUT/"interactions.csv",index_label="interaction")
        np.save(OUT/"labels.npy",labels)
    elif phase=="null":
        order=np.random.default_rng(SEED+1).permutation(len(p))
        labels=label(matrix[np.ix_(order,order)],3)
        main_scores(p,labels,3000).to_csv(OUT/"null.csv",index_label="parameter")
    elif phase=="sweep":
        rows=[]
        for k in CLUSTERS:
            labels=label(matrix,k)
            for b in BOOTS:
                df=main_scores(p,labels,b)
                values=df[score_column(df)].to_numpy()
                rows.append(dict(clusters=k,bootstraps=b,confidence_width=float(df["confidence"].abs().mean()),**dict(zip(NAMES,values))))
        reference=next(row for row in rows if row["clusters"]==3 and row["bootstraps"]==3000)
        for row in rows:
            row["spearman"]=float(spearmanr([row[n] for n in NAMES],[reference[n] for n in NAMES]).statistic)
            row["active_above_inert"]=min(row[n] for n in NAMES[:3])>max(row[n] for n in NAMES[3:])
        pd.DataFrame(rows).to_csv(OUT/"sweep.csv",index=False)

if __name__=="__main__":
    phase=sys.argv[1]
    if phase=="prepare":
        prepare()
    elif phase in ("baseline","sweep","null"):
        compute(phase)
    elif phase in ("report","render"):
        main=pd.read_csv(file("main_effects.csv"),index_col="parameter").reindex(NAMES)
        null=pd.read_csv(file("null.csv"),index_col="parameter").reindex(NAMES)
        sweep=pd.read_csv(file("sweep.csv"))
        interactions=pd.read_csv(file("interactions.csv"),index_col="interaction")
        m,n=main["sensitivity"],null["sensitivity"]
        if phase=="report":
            checks=dict(active_significant=bool((m.iloc[:3]>1).all()),
                        inert_below_threshold=bool((m.iloc[3:]<1).all()),
                        nine_finite=len(sweep)==9 and bool(np.isfinite(sweep.select_dtypes("number")).all().all()),
                        rank_stable=bool((sweep.spearman>=.85).all() and sweep.active_above_inert.all()),
                        null_below_threshold=bool((n<1).all()))
            dump("validation.json",dict(checks=checks,main=m.to_dict(),null=n.to_dict(),
                 min_spearman=float(sweep.spearman.min()),max_null=float(n.max()),
                 interaction_rows=int(len(interactions)),finite_interactions=int(interactions.sensitivity.notna().sum())))
        else:
            import matplotlib.pyplot as plt
            response=np.load(file("responses.npy"))
            labels=np.load(file("labels.npy"))
            fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
            for k in sorted(set(labels)):
                rows=response[labels==k]
                for y in rows[:12]:
                    ax.plot(y,color=f"C{k}",alpha=.15)
                ax.plot(rows.mean(axis=0),color=f"C{k}",label=f"Cluster {k}",lw=2)
            ax.set(title="Synthetic time-series ensemble and cluster profiles",xlabel="Time step",ylabel="Response")
            ax.legend()
            fig.savefig(OUT/"input.png",dpi=150)
            plt.close(fig)
            fig,axes=plt.subplots(1,3,figsize=(13,4),layout="constrained")
            for ax,s,title in zip(axes,[m,n],["Main effects","Permuted-response null"]):
                ax.bar(s.index,s.values,color=["#246b88"]*3+["#9caab0"]*3)
                ax.axhline(1,ls="--",color="#b33c38")
                ax.tick_params(axis="x",rotation=40)
                ax.set(title=title,ylabel="Standardized sensitivity")
            top=interactions.sensitivity.dropna().head(8).sort_values()
            axes[2].barh(top.index,top.values,color="#526991")
            axes[2].axvline(1,ls="--",color="#b33c38")
            axes[2].set(title="Leading conditional interactions",xlabel="Standardized sensitivity")
            fig.savefig(OUT/"effects.png",dpi=150)
            plt.close(fig)
            fig,axes=plt.subplots(1,2,figsize=(8,4),layout="constrained")
            for ax,field,title in zip(axes,["spearman","confidence_width"],["Rank correlation to reference","Mean interval width"]):
                z=sweep.pivot(index="clusters",columns="bootstraps",values=field)
                im=ax.imshow(z,cmap="viridis")
                fig.colorbar(im,ax=ax)
                ax.set(title=title,xlabel="Bootstrap draws",ylabel="Clusters",xticks=range(3),yticks=range(3),
                       xticklabels=z.columns,yticklabels=z.index)
            fig.savefig(OUT/"sweep.png",dpi=150)
            plt.close(fig)
    else:
        raise ValueError(phase)
