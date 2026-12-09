"""Align fictional IPA wordlists and score recovery of planted cognates."""
import csv
import itertools
import json
import random
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from lingpy import LexStat, Multiple, Pairwise
from lingpy.align.pairwise import nw_align
from lingpy.evaluate.acd import bcubes

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
LANG=("Aster","Birch","Cedar","Dune")
COLS=["ID","DOCULECT","CONCEPT","IPA","TOKENS","COGID"]
RULES=[{},{"p":"f","t":"θ","k":"x"},{"b":"p","d":"t","g":"k"},{"a":"e","u":"o"}]


def write(name,obj):
    (OUT/(name+".json")).write_text(json.dumps(obj,indent=2,allow_nan=False))


def read(name):
    return json.loads((OUT/(name+".json")).read_text())


def word(rng):
    c=list("p t k b d g m n s ʃ l r f v x w j h".split())
    v=list("a e i o u ɛ ɔ".split())
    out=[]
    for _ in range(int(rng.integers(3,6))):
        out.extend([str(rng.choice(c)),str(rng.choice(v))])
    if rng.random()<.65:
        out.append(str(rng.choice(c)))
    return out


def tsv(name,fields,rows):
    with (OUT/(name+".tsv")).open("w",encoding="utf-8",newline="") as f:
        writer=csv.writer(f,delimiter="\t");writer.writerow(fields);writer.writerows(rows)


def rows(name):
    with (OUT/(name+".tsv")).open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def stage():
    rng=np.random.default_rng(42)
    readings=[];null=[]
    for i in range(40):
        proto=word(rng)
        for lang in range(4):
            j=1+4*i+lang
            replace=(i+3*lang)%13==0 and lang!=0
            tokens=word(rng) if replace else [RULES[lang].get(x,x) for x in proto]
            if not replace and lang==3 and i%5==1:
                tokens=tokens[:2]+["ə"]+tokens[2:]
            label=f"concept-{i+1:02d}"
            readings.append([j,LANG[lang],label,"".join(tokens)," ".join(tokens),
                             1000+j if replace else 1+i])
            other=word(rng)
            null.append([j,LANG[lang],label,"".join(other)," ".join(other),2000+j])
    tsv("family",COLS,readings);tsv("null",COLS,null)
    write("manifest",dict(seed=42,languages=LANG,concepts=40,regular_rules=RULES,
                         family_replacements=sum(r[-1]>1000 for r in readings)))


def groups(entries):
    by={}
    for item in entries:
        by.setdefault(item["CONCEPT"],[]).append(item)
    return by


def distances(entries,compare_nw):
    pairs=[(a,b) for group in groups(entries).values() for a,b in itertools.combinations(group,2)]
    tokens=[(a["TOKENS"].split(),b["TOKENS"].split()) for a,b in pairs]
    model=Pairwise(tokens);model.align(model="sca",mode="global",distance=True)
    output=[]
    for (a,b),(x,y,sca) in zip(pairs,model.alignments):
        row=dict(concept=a["CONCEPT"],languages=[a["DOCULECT"],b["DOCULECT"]],
                 cognate=a["COGID"]==b["COGID"],sca=float(sca))
        if compare_nw:
            nx,ny,_=nw_align(a["TOKENS"].split(),b["TOKENS"].split())
            row["needle"]=sum(c!=d for c,d in zip(nx,ny))/len(nx)
        output.append(row)
    return output


def alignment():
    entries=rows("family")
    pair=distances(entries,True)
    examples=[]
    for concept,group in list(groups(entries).items())[:5]:
        if len({x["COGID"] for x in group})!=1:
            continue
        multiple=Multiple([x["TOKENS"] for x in group]);multiple.prog_align(model="sca")
        examples.append(dict(concept=concept,alignment=multiple.alm_matrix,
                             languages=[x["DOCULECT"] for x in group]))
    write("alignment",dict(pairs=pair,examples=examples))


def cluster(name,full):
    random.seed(42);np.random.seed(42)
    lex=LexStat(str(OUT/(name+".tsv")))
    refs={"SCA":"scaid"}
    lex.cluster(method="sca",cluster_method="upgma",threshold=.45,ref="scaid")
    if full:
        lex.get_scorer(runs=1000)
        lex.cluster(method="lexstat",cluster_method="upgma",threshold=.55,ref="lexstatid")
        refs["LexStat"]="lexstatid"
    groups0=groups(rows(name))
    scores={}
    for label,ref in refs.items():
        p,r,f=bcubes(lex,gold="cogid",test=ref,pprint=False)
        predicted=[lex[int(a["ID"]),ref]==lex[int(b["ID"]),ref]
                   for group in groups0.values() for a,b in itertools.combinations(group,2)]
        scores[label]=dict(precision=float(p),recall=float(r),f=float(f),
                           clustered_fraction=float(np.mean(predicted)))
    if full:
        tsv("clusters",COLS+["SCA","LexStat"], [
            [*(x[k] for k in COLS),lex[int(x["ID"]),"scaid"],lex[int(x["ID"]),"lexstatid"]]
            for x in rows(name)])
        write("cognates",scores)
    else:
        ds=distances(rows(name),False)
        write("control",dict(scores=scores,distances=[x["sca"] for x in ds]))


def report():
    a,c,n=[read(x) for x in ("alignment","cognates","control")]
    good=[x["sca"] for x in a["pairs"] if x["cognate"]]
    other=[x["sca"] for x in a["pairs"] if not x["cognate"]]
    sca=c["SCA"]
    delta=float(np.mean(other)-np.mean(good))
    null=float(np.mean(n["distances"]))
    check=dict(cognate_recovery=any(v["precision"]>=.8 and v["recall"]>=.75 and v["f"]>=.8
                                   for v in c.values()),
               distance_separation=delta>=.25,
               null_calibration=null>=.7 and n["scores"]["SCA"]["clustered_fraction"]<sca["clustered_fraction"])
    write("validation",dict(checks=check,cognates=c,null=n["scores"],
         distance_gap=delta,cognate_mean=float(np.mean(good)),noncognate_mean=float(np.mean(other)),null_mean=null))


def render():
    a,c,n=[read(x) for x in ("alignment","cognates","control")]
    fig,ax=plt.subplots(figsize=(7.4,4),layout="constrained")
    for method,line in [("sca","-"),("needle","--")]:
        for flag,color,label in [(True,"#3168a1","cognate"),(False,"#d4772c","replacement")]:
            ax.hist([x[method] for x in a["pairs"] if x["cognate"]==flag],bins=np.linspace(0,1.35,26),
                     density=True,histtype="step",color=color,ls=line,label=f"{method} {label}")
    ax.hist(n["distances"],bins=np.linspace(0,1.35,26),density=True,histtype="step",color="black",label="SCA null")
    ax.set(xlabel="Normalized distance",ylabel="Density");ax.legend(fontsize=8)
    fig.savefig(OUT/"distances.png",dpi=150);plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4),layout="constrained")
    t=np.arange(3)
    for i,(key,m) in enumerate([*c.items(),("SCA null",n["scores"]["SCA"])]):
        ax.bar(t+.24*i,[m[k] for k in ("precision","recall","f")],width=.23,label=key)
    ax.set(xticks=t+.24,xticklabels=["Precision","Recall","F-score"],ylim=(0,1.08),ylabel="B-Cubed")
    ax.legend();fig.savefig(OUT/"bcubed.png",dpi=150);plt.close(fig)
    examples=a["examples"][:3]
    fig,axes=plt.subplots(1,len(examples),figsize=(11,3.5),layout="constrained",squeeze=False)
    for ax,case in zip(axes[0],examples):
        ax.axis("off");ax.set_title(case["concept"])
        table=ax.table(cellText=case["alignment"],rowLabels=case["languages"],loc="center",
                       cellLoc="center",bbox=[.16,.24,.82,.55])
        table.auto_set_font_size(False);table.set_fontsize(10)
    fig.savefig(OUT/"alignments.png",dpi=150)


step=sys.argv[1]
if step=="cognates":
    cluster("family",True)
elif step=="control":
    cluster("null",False)
else:
    {"stage":stage,"alignment":alignment,"report":report,"render":render}[step]()
