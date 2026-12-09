# SPDX-License-Identifier: GPL-3.0-only
"""Reproduce the illustrative vector network and test area prefilters."""
import csv
import json
from pathlib import Path
import sys

import geopandas as gpd
import networkx as nx
from riverlakenetwork import BurnLakes, Utility

from fixture import basin_data, lake_data, river_data

OUT = Path("outputs")
THRESHOLDS = (0., .3, .8, 1.2, 2.5)

def source(name):
    local=OUT/name
    if local.is_file():
        return local
    paths=list(Path("inputs").rglob(name))
    if len(paths)!=1:
        raise FileNotFoundError(f"Expected one {name}: {paths}")
    return paths[0]

def dump(name, data):
    (OUT/name).write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")

def save_layer(frame, name):
    (OUT/name).write_text(frame.to_json(drop_id=True))

def load_layer(name):
    return gpd.read_file(source(name), engine="pyogrio")

def prepare():
    # Preserve the notebook's abstract planar geometry and nominal area values.
    c,r,l=(gpd.GeoDataFrame(data,crs="EPSG:4326") for data in (basin_data,river_data,lake_data))
    for f in (c,r,l):
        assert f.geometry.is_valid.all() and not f.geometry.is_empty.any()
    c["AREA"]=c.geometry.map(lambda g:g.area)
    r["LENGTH"]=r.geometry.map(lambda g:g.length)
    r["AREA"]=r["COMID"].map(c.set_index("COMID")["AREA"])
    l["AREA"]=l.geometry.map(lambda g:g.area)
    r=Utility.compute_uparea(r,mapping={"id":"COMID","next_id":"DOWN","unitarea":"AREA"},out_col="UPAREA")
    for frame,name in ((c,"basins.geojson"),(r,"rivers.geojson"),(l,"lakes.geojson")):
        save_layer(frame,name)
    dump("design.json",dict(thresholds=THRESHOLDS,illustrative_notebook=True,area_units="nominal planar square units"))

def topology(rivers, id_col, down_col, up_col, resolved):
    ids={int(x) for x in rivers[id_col]}
    graph=nx.DiGraph()
    graph.add_nodes_from(ids)
    invalid=[]
    for _,row in rivers.iterrows():
        node,target=int(row[id_col]), int(row[down_col])
        if target in ids:
            graph.add_edge(node,target)
        elif target not in {0,-9,-9999}:
            invalid.append([node,target])
    outlets=[int(n) for n,d in graph.out_degree() if d==0]
    outlet_area=float(rivers.loc[rivers[id_col].isin(outlets),up_col].sum())
    return dict(elements=len(ids),outlets=len(outlets),acyclic=nx.is_directed_acyclic_graph(graph),
                invalid_links=len(invalid),outlet_area=outlet_area,resolved_lakes=int(resolved))

def integrate(c,r,l,threshold):
    lakes=l.loc[l["AREA"]>=threshold].copy()
    if lakes.empty:
        return None, topology(r,"COMID","DOWN","UPAREA",0)
    config=dict(riv=r.copy(),cat=c.copy(),lake=lakes,
        riv_dict={"COMID":{"col":"COMID"},"NextDownCOMID":{"col":"DOWN"},
                  "length":{"col":"LENGTH"},"uparea":{"col":"UPAREA","unit":"km2"}},
        cat_dict={"COMID":{"col":"COMID"},"unitarea":{"col":"AREA","unit":"km2"}},
        lake_dict={"LakeCOMID":{"col":"lake_id"},"unitarea":{"col":"AREA","unit":"km2"}})
    bl=BurnLakes(InputData=config,SingleSegmentProcessing=True)
    return bl,topology(bl.riv,"COMID","NextDownCOMID","uparea",bl.lake["LakeCOMID"].nunique())

def load_inputs():
    return tuple(load_layer(f) for f in ("basins.geojson","rivers.geojson","lakes.geojson"))

def baseline():
    c,r,l=load_inputs()
    bl,metrics=integrate(c,r,l,0.)
    for f,name in ((bl.cat,"integrated-basins.geojson"),(bl.riv,"integrated-rivers.geojson"),
                   (bl.lake,"integrated-lakes.geojson")):
        save_layer(f,name)
    metrics["input_basin_area"]=float(c["AREA"].sum())
    dump("baseline.json",metrics)

def sweep():
    c,r,l=load_inputs()
    rows=[]
    for t in THRESHOLDS:
        _,metrics=integrate(c,r,l,t)
        rows.append(dict(threshold=t,candidate_lakes=int((l["AREA"]>=t).sum()),**metrics))
    with (OUT/"sweep.csv").open("w",newline="") as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)

def null():
    c,r,_=load_inputs()
    result=topology(r,"COMID","DOWN","UPAREA",0)
    result["input_basin_area"]=float(c["AREA"].sum())
    dump("null.json",result)

def read_sweep():
    with source("sweep.csv").open(newline="") as f:
        return list(csv.DictReader(f))

def report():
    b,n=[json.loads(source(f).read_text()) for f in ("baseline.json","null.json")]
    s=read_sweep()
    area=n["outlet_area"]
    counts=[int(row["resolved_lakes"]) for row in s]
    rel=[abs(float(row["outlet_area"])-area)/area for row in [b,*s]]
    checks=dict(dag_and_downstream_links=b["acyclic"] and n["acyclic"] and
                b["invalid_links"]==n["invalid_links"]==0 and
                all(row["acyclic"]=="True" and row["invalid_links"]=="0" for row in s),
                outlet_area_conservation=max(rel)<=1e-6 and abs(n["input_basin_area"]-area)/area<=1e-6,
                resolvable_lake_monotonicity=all(a>=c for a,c in zip(counts,counts[1:])),
                positive_baseline_and_empty_control=b["resolved_lakes"]>=1 and n["resolved_lakes"]==0,
                sweep_complete=len(s)==len(THRESHOLDS))
    dump("validation.json",dict(checks=checks,passed=sum(checks.values()),total=len(checks),
                                 baseline=b,null=n,max_relative_area_difference=max(rel),resolved_lakes_by_threshold=counts))

def render():
    import matplotlib.pyplot as plt
    c,r,l=load_inputs()
    b,n=[json.loads(source(f).read_text()) for f in ("baseline.json","null.json")]
    ci,ri,li=[load_layer("integrated-"+f+".geojson") for f in ("basins","rivers","lakes")]
    fig,ax=plt.subplots(figsize=(6,5),layout="constrained")
    c.plot(ax=ax,color="#edf4ed",edgecolor="#70867b",lw=.7)
    l.plot(ax=ax,color="#7ad2dc",edgecolor="#127192",alpha=.75)
    r.plot(ax=ax,color="#163e69",lw=2)
    for _,row in l.iterrows():
        q=row.geometry.representative_point()
        ax.text(q.x,q.y,str(row.lake_id),fontsize=8,ha="center",va="center")
    ax.set(title="Illustrative basins, river segments, and lake candidates",aspect="equal")
    ax.axis("off");fig.savefig(OUT/"inputs.png",dpi=150);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(10,4.7),layout="constrained")
    for ax,bc,rv,lk,title in ((axes[0],c,r,l,"Original river topology"),
                               (axes[1],ci,ri,li,"River–lake integration")):
        bc.plot(ax=ax,color="#edf4ed",edgecolor="#70867b",lw=.7)
        rv.plot(ax=ax,color="#163e69",lw=2)
        if not lk.empty:
            lk.plot(ax=ax,color="#7ad2dc",edgecolor="#127192",alpha=.8)
        ax.set(title=title,xlim=(-4.2,4.2),ylim=(-4.2,4.2),aspect="equal");ax.axis("off")
    fig.savefig(OUT/"comparison.png",dpi=150);plt.close(fig)
    rows=read_sweep()
    x=[float(q["threshold"]) for q in rows]
    fig,axes=plt.subplots(1,2,figsize=(9.5,4.2),layout="constrained")
    for k,label in (("candidate_lakes","Candidates"),("resolved_lakes","Integrated")):
        axes[0].plot(x,[int(q[k]) for q in rows],"o-",label=label)
    axes[0].set(ylabel="Lake count",xlabel="Minimum planar lake area")
    axes[0].legend()
    axes[1].plot(x,[float(q["outlet_area"]) for q in rows],"o-",label="Integration sweep")
    axes[1].axhline(n["outlet_area"],ls="--",color="#a6582e",label="River-only control")
    axes[1].set(ylabel="Total routed outlet area",xlabel="Minimum planar lake area")
    axes[1].legend()
    for a in axes:a.grid(alpha=.22)
    fig.savefig(OUT/"thresholds.png",dpi=150);plt.close(fig)

if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    {"prepare":prepare,"baseline":baseline,"sweep":sweep,"null":null,"report":report,"render":render}[sys.argv[1]]()
