"""Benchmark geospatial trajectory compression, stop recovery and splitting."""
import csv
from datetime import timedelta
import json
from pathlib import Path
import sys
import geopandas as gpd
import matplotlib.pyplot as plt
import movingpandas as mp
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from shapely.geometry import LineString

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
TOLS=(10,25,50,100)
KINDS=("DouglasPeuckerGeneralizer","TopDownTimeRatioGeneralizer","MinDistanceGeneralizer")
T0=pd.Timestamp("2026-01-01")

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    rng=np.random.default_rng(42)
    x=np.arange(300)*8.
    smooth=np.column_stack((x,155*np.sin(x/245)+45*np.sin(x/93)))
    moving=np.arange(60)*10.
    commute=[]; clock=[]; truth=[]
    dx=0.; t=0.
    for j in range(3):
        for i in range(18):
            commute.append((dx,j*90));clock.append(t)
            dx+=85;t+=10
        if j in (1,2): t+=120
        truth.append(dict(x=dx,y=j*90,start=t,duration_s=180.))
        for i in range(19):
            commute.append((dx+rng.normal(0,.8),j*90+rng.normal(0,.8)));clock.append(t)
            t+=10
        dx+=85
    commute.append((dx,180));clock.append(t)
    tt=np.arange(120)*10.
    speed=np.repeat([10.,2.,10.],40)
    kine=np.column_stack((np.cumsum(speed*10),np.zeros(len(tt))))
    gaps=tt+100*(np.arange(len(tt))>=40)+100*(np.arange(len(tt))>=80)
    np.savez_compressed(OUT/"tracks.npz",clean=smooth,noisy=smooth+rng.normal(0,1.,smooth.shape),
        commute=np.asarray(commute),commute_t=clock,transit=np.column_stack((9*moving,0*moving)),
        stationary=np.column_stack((0*moving,0*moving)),kine=kine,kine_t=gaps,speed=speed)
    save("manifest",dict(seed=42,crs="EPSG:3857",sample_s=10,planted_stops=truth,kinematic_gaps=2))

def make(x,t=None):
    if t is None:t=np.arange(len(x))*10
    g=gpd.GeoDataFrame(geometry=gpd.points_from_xy(x[:,0],x[:,1]),crs="EPSG:3857",
                       index=pd.DatetimeIndex(T0+pd.to_timedelta(t,unit="s")))
    return mp.Trajectory(g,"track")

def xy(t):
    return np.column_stack((t.df.geometry.x,t.df.geometry.y))

def generalization():
    with np.load(OUT/"tracks.npz") as d:
        raw=make(d["noisy"]); true=LineString(d["clean"])
    out={};curves={}
    for k in KINDS:
        rows=[]
        for tol in TOLS:
            t=getattr(mp,k)(raw).generalize(tolerance=tol)
            v=xy(t)
            geom=LineString(v)
            rows.append(dict(tolerance=tol,vertices=len(v),retained_fraction=len(v)/len(raw.df),
                length_ratio=float(geom.length/raw.get_length()),hausdorff_m=float(geom.hausdorff_distance(true))))
            if tol in (10,50):curves[f"{k}-{tol}"]=v
        out[k]=rows
    np.savez_compressed(OUT/"generalization.npz",**curves)
    save("generalization",out)

def stops():
    def detect(x,t=None):
        return mp.TrajectoryStopDetector(make(x,t)).get_stop_points(max_diameter=20,min_duration=timedelta(seconds=100))
    with np.load(OUT/"tracks.npz") as d:
        a=detect(d["commute"],d["commute_t"])
        b=detect(d["transit"]);c=detect(d["stationary"])
        fixed_duration=(len(d["stationary"])-1)*10
    pts=np.column_stack((a.geometry.x,a.geometry.y))
    truth=read("manifest")["planted_stops"]
    target=np.array([[r["x"],r["y"]] for r in truth])
    distances=cdist(pts,target)
    i,j=linear_sum_assignment(distances)
    results=[dict(centroid_error_m=float(distances[p,q]),duration_s=float(a.iloc[p].duration_s),
        duration_relative_error=abs(float(a.iloc[p].duration_s)/truth[q]["duration_s"]-1)) for p,q in zip(i,j)]
    save("stops",dict(count=len(a),detected_centres=pts.tolist(),matches=results,transit_count=len(b),
        stationary_count=len(c),stationary_fraction=float(c.duration_s.sum()/fixed_duration) if len(c) else 0.))

def kinematics():
    with np.load(OUT/"tracks.npz") as d:
        t=make(d["kine"],d["kine_t"])
        ref=d["speed"]; dt=np.r_[0,np.diff(d["kine_t"])]
    t.add_speed(name="speed");t.add_direction(name="direction")
    a=t.df.speed.to_numpy()
    groups=mp.ObservationGapSplitter(t).split(gap=timedelta(seconds=30))
    fast=mp.SpeedSplitter(t).split(speed=5,duration=timedelta(seconds=30))
    b=t.df.direction.to_numpy()
    save("kinematics",dict(speeds={str(v):float(np.median(a[(dt==10)&(ref==v)])) for v in (2,10)},
        gap_segments=len(groups.trajectories),fast_segments=len(fast.trajectories),
        median_bearing=float(np.median(b[dt==10])),speed_series=a.tolist()))

def report():
    a,b,c=map(read,("generalization","stops","kinematics"))
    checks=dict(vertex_monotonicity=all(all(x["vertices"]>=y["vertices"] for x,y in zip(r,r[1:])) for r in a.values()),
        finest_accuracy=all(r[0]["hausdorff_m"]<=15 and abs(r[0]["length_ratio"]-1)<=.05 for r in a.values()),
        stops=b["count"]==len(b["matches"])==3 and all(v["centroid_error_m"]<=25
            and v["duration_relative_error"]<=.1 for v in b["matches"]),
        controls=b["transit_count"]==0 and b["stationary_count"]==1 and b["stationary_fraction"]>=.99,
        speeds=all(abs(c["speeds"][str(v)]/v-1)<=.01 for v in (2,10)),
        splitting=c["gap_segments"]==3 and c["fast_segments"]==2 and abs(c["median_bearing"]-90)<1e-10)
    save("validation",dict(checks=checks,generalization=a,stops=b,kinematics=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("method","tolerance","vertices","length_ratio","hausdorff_m"))
        for k,r in a.items():
            for t in r:w.writerow((k,*(t[j] for j in ("tolerance","vertices","length_ratio","hausdorff_m"))))

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    with np.load(OUT/"tracks.npz") as d,np.load(OUT/"generalization.npz") as g:
        fig,axs=plt.subplots(2,1,figsize=(10,6),layout="constrained")
        for ax,tol in zip(axs,(10,50)):
            ax.plot(*d["noisy"].T,c=".75",label="Original track")
            for k in KINDS:ax.plot(*g[f"{k}-{tol}"].T,marker=".",ms=3,label=k.replace("Generalizer",""))
            ax.set(xlabel="Easting (m)",ylabel="Northing (m)",title=f"Tolerance {tol} m")
        axs[0].legend(ncols=2);finish(fig,"generalization")
        fig,axs=plt.subplots(2,1,figsize=(10,6),layout="constrained")
        pts=np.asarray(read("stops")["detected_centres"])
        axs[0].plot(*d["commute"].T,".-",label="Synthetic observations")
        if len(pts):axs[0].scatter(*pts.T,s=90,facecolor="none",edgecolor="red",label="Detected stops")
        axs[0].set(xlabel="Easting (m)",ylabel="Northing (m)");axs[0].legend()
        for q in np.flatnonzero(np.diff(d["kine_t"])>30):
            axs[1].axvspan(d["kine_t"][q],d["kine_t"][q+1],color=".85")
        axs[1].plot(d["kine_t"],read("kinematics")["speed_series"],".-")
        axs[1].set(xlabel="Time (s)",ylabel="Estimated speed (m/s)",title="Shading indicates observation gaps")
        finish(fig,"stops-speed")
    a=read("generalization")
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for k,r in a.items():
        for ax,v in zip(axs,("retained_fraction","hausdorff_m")):
            ax.plot(TOLS,[x[v] for x in r],"o-",label=k.replace("Generalizer",""))
    axs[0].set(xlabel="Tolerance (m)",ylabel="Retained vertex fraction")
    axs[1].set(xlabel="Tolerance (m)",ylabel="Hausdorff distance (m)")
    axs[1].legend();finish(fig,"tradeoffs")

if __name__=="__main__":
    {f.__name__:f for f in (stage,generalization,stops,kinematics,report,render)}[sys.argv[1]]()
