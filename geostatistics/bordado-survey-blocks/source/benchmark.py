"""Measure geometry, leakage distance and coverage on synthetic flight lines."""
import csv
import json
from pathlib import Path
import sys
import bordado as bd
import matplotlib.pyplot as plt
import numpy as np
from scipy.spatial import cKDTree

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
REG=(-55,-35,-30,-10)
SEED=20260601
R=6370994
CASES=("geometry","blocks","windows")

def save(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False))

def read(name):
    return json.loads((OUT/f"{name}.json").read_text())

def survey():
    with np.load(OUT/"survey.npz") as a:
        return a["lon"],a["lat"]

def stage():
    rng=np.random.default_rng(SEED)
    line=np.repeat(np.linspace(-54.8,-35.2,25),200)
    t=np.tile(np.linspace(0,1,200),25)
    lon=line+.12*np.sin(t*3*np.pi)+rng.normal(0,.025,5000)
    lat=np.clip(-29.9+19.8*t+rng.normal(0,.025,5000),-30,-10)
    np.savez_compressed(OUT/"survey.npz",lon=lon,lat=lat)
    save("manifest",dict(seed=SEED,points=len(lon),region=REG,lines=25,synthetic=True))

def arc(x1,y1,x2,y2):
    x1,y1,x2,y2=np.deg2rad([x1,y1,x2,y2])
    h=np.sin((y2-y1)/2)**2+np.cos(y1)*np.cos(y2)*np.sin((x2-x1)/2)**2
    return 2*R*np.arcsin(np.sqrt(np.clip(h,0,1)))

def geometry():
    gx,gy=bd.grid_coordinates(REG,spacing=3,adjust="spacing")
    sx,sy=bd.grid_coordinates(REG,shape=(9,9))
    a,b=(-54,-29),(-36,-11)
    (cx,cy),cd=bd.profile_coordinates(a,b,size=101)
    (x,y),_=bd.great_circle_coordinates(a,b,size=101,radius=R)
    steps=arc(x[:-1],y[:-1],x[1:],y[1:])
    truth=float(arc(*a,*b))
    bounds=np.array([gx.min(),gx.max(),gy.min(),gy.max()])
    np.savez_compressed(OUT/"geometry.npz",gx=gx,gy=gy,cx=cx,cy=cy,x=x,y=y)
    save("geometry",dict(grid_bound_error=float(np.max(abs(bounds-REG))),
        grid_inside=bool(np.all(bd.inside((gx,gy),REG)) and np.all(bd.inside((sx,sy),REG))),
        spacing_shape=list(gx.shape),specified_shape=list(sx.shape),
        profile_relative_step_std=float(np.std(np.diff(cd))/np.mean(np.diff(cd))),
        geodesic_relative_step_std=float(np.std(steps)/np.mean(steps)),
        geodesic_km=float(sum(steps)/1000),haversine_km=truth/1000,
        geodesic_relative_arc_error=float(abs(sum(steps)-truth)/truth)))

def xyz(lon,lat):
    x,y=np.deg2rad([lon,lat])
    return np.stack([np.cos(y)*np.cos(x),np.cos(y)*np.sin(x),np.sin(y)],axis=1)

def blocks():
    lon,lat=survey()
    pos=xyz(lon,lat)
    rng=np.random.default_rng(SEED+1)
    distance=[]; masks=[]; metrics=[]
    for size in (0.,.5,1.,2.):
        test=np.zeros(len(lon),bool)
        if size:
            _,labels=bd.block_split((lon,lat),region=REG,block_size=size)
            choices=np.unique(labels)
            test=np.isin(labels,rng.permutation(choices)[:round(.25*len(choices))])
            shared=len(np.intersect1d(labels[test],labels[~test]))
        else:
            test[rng.permutation(len(lon))[:len(lon)//4]]=True
            shared=None
        d,_=cKDTree(pos[~test]).query(pos[test])
        km=2*R/1000*np.arcsin(np.clip(d/2,0,1))
        distance.append(km)
        masks.append(test)
        metrics.append(dict(size=size,shared_blocks=shared,test_points=int(test.sum()),
            median_km=float(np.median(km)),minimum_km=float(km.min())))
    for m in metrics:
        m["ratio_to_random"]=m["median_km"]/metrics[0]["median_km"]
    np.savez_compressed(OUT/"blocks.npz",masks=masks,**{f"d{i}":x for i,x in enumerate(distance)})
    save("blocks",metrics)

def windows():
    lon,lat=survey()
    # Local equirectangular coordinates in km about the study-region center.
    x=(lon+45)*np.pi/180*(R/1000)*np.cos(np.deg2rad(-20))
    y=(lat+20)*np.pi/180*(R/1000)
    region=(float(x.min()),float(x.max()),float(y.min()),float(y.max()))
    xx,yy=bd.rotate_coordinates(bd.rotate_coordinates((x,y),37),-37)
    error=np.hypot(xx-x,yy-y)
    d={}
    rows=[]
    for i,(size,overlap) in enumerate(((240.,.25),(360.,.50))):
        (cx,cy),indices=bd.rolling_window((x,y),size,overlap,region=region)
        _,again=bd.rolling_window((x,y),size,overlap,region=region)
        ids=[j[0] for j in indices.flat]
        n=np.array([len(j) for j in ids]).reshape(cx.shape)
        per=np.bincount(np.concatenate(ids),minlength=x.size)
        d.update({f"x{i}":cx,f"y{i}":cy,f"counts{i}":n})
        rows.append(dict(window_km=size,overlap=overlap,windows=int(n.size),
            empty=int(np.sum(n==0)),coverage=float(np.mean(per>0)),
            repeat_counts_match=bool(np.array_equal(n.ravel(),[len(j[0]) for j in again.flat]))))
    np.savez_compressed(OUT/"windows.npz",error=error,**d)
    save("windows",dict(configurations=rows,roundtrip_max_km=float(error.max())))

def report():
    g,b,w=map(read,CASES)
    med=[m["median_km"] for m in b[1:]]
    checks=dict(grid=g["grid_bound_error"]<1e-12 and g["grid_inside"],
        profile_spacing=g["profile_relative_step_std"]<1e-12,
        great_circle=g["geodesic_relative_step_std"]<1e-6 and g["geodesic_relative_arc_error"]<.001,
        disjoint_blocks=all(m["shared_blocks"]==0 for m in b[1:]),
        triple_median=all(m["ratio_to_random"]>=3 for m in b[1:]),
        increasing_block_distance=med[0]<med[1]<med[2],
        rotation=w["roundtrip_max_km"]<1e-11,
        window_coverage=all(m["coverage"]==1 and m["repeat_counts_match"] for m in w["configurations"]))
    save("validation",dict(checks=checks,geometry=g,blocks=b,windows=w))
    with (OUT/"summary.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(b[0]))
        writer.writeheader()
        writer.writerows(b)

def render():
    lon,lat=survey()
    def finish(fig,name):
        fig.savefig(OUT/f"{name}.png",dpi=150,bbox_inches="tight",facecolor="white")
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,6))
    with np.load(OUT/"geometry.npz") as a:
        ax.scatter(lon,lat,s=1,alpha=.3,label="Synthetic survey input")
        ax.scatter(a["gx"],a["gy"],marker="+",c="gray",s=44,label="Grid nodes")
        ax.plot(a["cx"],a["cy"],"--",label="Straight lon/lat control")
        ax.plot(a["x"],a["y"],label="Great-circle profile")
        ax.set(xlabel="Longitude (°)",ylabel="Latitude (°)",title="Sampled flight lines and profile geometries")
        ax.legend()
    finish(fig,"survey")
    fig,axs=plt.subplots(1,3,figsize=(14,4.5),layout="constrained")
    with np.load(OUT/"blocks.npz") as a:
        for ax,i,title in zip(axs[:2],[0,3],["Random split","2° blocks"]):
            mask=a["masks"][i]
            ax.scatter(lon[~mask],lat[~mask],s=3,alpha=.45,label="Train")
            ax.scatter(lon[mask],lat[mask],s=3,alpha=.55,label="Test")
            ax.set(xlabel="Longitude (°)",ylabel="Latitude (°)",title=title)
            ax.legend()
        for i,label in enumerate(("Random","0.5°","1°","2°")):
            d=np.sort(a[f"d{i}"])
            axs[2].plot(d,np.arange(1,len(d)+1)/len(d),label=label)
        axs[2].set(xscale="log",xlabel="Nearest training point (km)",ylabel="Fraction of test points",title="Spatial leakage proxy")
        axs[2].legend()
    finish(fig,"leakage")
    fig,axs=plt.subplots(1,2,figsize=(10,5),layout="constrained")
    with np.load(OUT/"windows.npz") as a:
        for i,ax in enumerate(axs):
            m=ax.scatter(a[f"x{i}"],a[f"y{i}"],c=a[f"counts{i}"],cmap="viridis",s=28)
            ax.set(xlabel="Easting (km)",ylabel="Northing (km)",title=("240 km • 25% overlap","360 km • 50% overlap")[i],aspect="equal")
            fig.colorbar(m,ax=ax,label="Points per window")
    finish(fig,"coverage")

if __name__=="__main__":
    {f.__name__:f for f in (stage,geometry,blocks,windows,report,render)}[sys.argv[1]]()
