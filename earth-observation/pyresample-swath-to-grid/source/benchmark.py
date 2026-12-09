"""Measure swath resampling against an analytic brightness temperature field."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
from pyresample import geometry, kd_tree
from scipy.spatial import ConvexHull

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
EXTENT=(-1500000,-1500000,1500000,1500000)
MODES=("nearest","gaussian")

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def area():
    return geometry.AreaDefinition("laea","Synthetic South America","laea",
        dict(proj="laea",lat_0=-10,lon_0=-50,datum="WGS84",units="m"),
        160,160,EXTENT)

def field(lon,lat):
    x=(lon+50)*np.pi/14
    y=(lat+10)*np.pi/17
    return (270+12*np.sin(x)*np.cos(y)+4*np.sin(2*x+1.4*y)
            +14*np.exp(-((lon+54)**2+(lat+6)**2)/28))

def stage():
    rng=np.random.default_rng(42)
    r,s=np.meshgrid(np.linspace(0,1,180),np.linspace(0,1,256))
    lon=-65+30*r+.32*np.sin(np.pi*s)*np.sin(2*np.pi*r)
    lat=-25+30*s+.28*np.sin(2*np.pi*s)*np.cos(np.pi*r)
    lon+=rng.uniform(-.004,.004,lon.shape)
    lat+=rng.uniform(-.004,.004,lat.shape)
    dest=area()
    tlon,tlat=dest.get_lonlats()
    xy=np.c_[lon.ravel(),lat.ravel()]
    hull=ConvexHull(xy)
    # The footprint is an explicit convex-hull approximation in lon/lat.
    polygons=hull.equations
    mask=(np.column_stack([tlon.ravel(),tlat.ravel()]) @ polygons[:,:2].T
          + polygons[:,2] <= 1e-12).all(axis=1).reshape(tlon.shape)
    np.savez_compressed(OUT/"swath.npz",lon=lon,lat=lat,sample=field(lon,lat),
        truth=field(tlon,tlat),footprint=mask,tlon=tlon,tlat=tlat)
    save("manifest",dict(seed=42,swath_shape=lon.shape,target_shape=tlon.shape,
        roi_m=75000,gaussian_sigma_m=25000,gaussian_neighbors=128,projection="WGS84 LAEA",
        coverage_footprint="lon/lat convex hull of source samples",extent_m=EXTENT))

def apply(mode,lon,lat,val):
    source=geometry.SwathDefinition(lons=lon,lats=lat)
    dest=area()
    common=dict(radius_of_influence=75000,nprocs=1,fill_value=np.nan)
    if mode=="nearest":
        return kd_tree.resample_nearest(source,val,dest,**common)
    return kd_tree.resample_gauss(source,val,dest,sigmas=25000,neighbours=128,**common)

def metrics(result,target,mask):
    keep=mask & np.isfinite(result)
    v,y=result[keep],target[keep]
    err=v-y
    return dict(coverage=float(keep.sum()/mask.sum()),pixels=int(keep.sum()),
        rmse=float(np.sqrt(np.mean(err**2))),mae=float(np.mean(np.abs(err))),
        bias=float(err.mean()),correlation=float(np.corrcoef(v,y)[0,1]))

def resample(mode):
    with np.load(OUT/"swath.npz") as d:
        r=apply(mode,d["lon"],d["lat"],d["sample"])
        save(mode,metrics(r,d["truth"],d["footprint"]))
        np.savez_compressed(OUT/f"{mode}.npz",result=r)

def invariance():
    out={}
    with np.load(OUT/"swath.npz") as d:
        lon,lat,v=[d[k] for k in ("lon","lat","sample")]
        for k in MODES:
            a=apply(k,lon,lat,v)
            b=apply(k,lon[::-1].copy(),lat[::-1].copy(),v[::-1].copy())
            c=apply(k,lon,lat,np.full_like(v,280.))
            f=np.isfinite(a)&np.isfinite(b)
            out[k]=dict(constant_max_abs=float(np.nanmax(abs(c-280))),
                permutation_max_abs=float(np.max(abs(a[f]-b[f]))),
                same_mask=bool(np.array_equal(np.isfinite(a),np.isfinite(b))))
    save("invariance",out)

def report():
    a,b,c=map(read,("nearest","gaussian","invariance"))
    with np.load(OUT/"swath.npz") as d,np.load(OUT/"nearest.npz") as n,np.load(OUT/"gaussian.npz") as g:
        nr,gr=n["result"],g["result"]
        common=d["footprint"]&np.isfinite(nr)&np.isfinite(gr)
        same={k:metrics(r,d["truth"],common)["rmse"] for k,r in zip(MODES,(nr,gr))}
    checks=dict(nearest_acc=a["rmse"]<=.8 and a["correlation"]>=.998,
        gaussian_acc=b["rmse"]<=.45 and abs(b["bias"])<=.1 and same["gaussian"]<same["nearest"],
        constant=all(x["constant_max_abs"]<=1e-6 for x in c.values()),
        scanline_order=all(x["same_mask"] and x["permutation_max_abs"]<=tol
            for x,tol in zip((c[k] for k in MODES),(1e-10,1e-6))),
        footprint_coverage=min(a["coverage"],b["coverage"])>=.9)
    save("validation",dict(checks=checks,nearest=a,gaussian=b,invariance=c,common_rmse=same))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["method",*a]);w.writeheader()
        for k,m in zip(MODES,(a,b)):w.writerow(dict(method=k,**m))

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    with np.load(OUT/"swath.npz") as d,np.load(OUT/"nearest.npz") as n,np.load(OUT/"gaussian.npz") as g:
        y=d["truth"]; a=n["result"]; b=g["result"]; m=d["footprint"]
        fig,ax=plt.subplots(figsize=(7.5,6),layout="constrained")
        im=ax.scatter(d["lon"][::2,::2],d["lat"][::2,::2],c=d["sample"][::2,::2],s=4,cmap="turbo")
        ax.set(xlabel="Longitude (°)",ylabel="Latitude (°)",title="Synthetic swath samples over South America",aspect="equal")
        fig.colorbar(im,ax=ax,label="Brightness temperature (K)");finish(fig,"swath")
        fig,axs=plt.subplots(1,3,figsize=(12,4),layout="constrained")
        for ax,k,v in zip(axs,("Analytic truth","Nearest","Gaussian"),(y,a,b)):
            im=ax.imshow(np.where(m,v,np.nan),cmap="turbo",vmin=y.min(),vmax=y.max());ax.set_title(k);ax.set_axis_off()
        fig.colorbar(im,ax=axs,label="Brightness temperature (K)");finish(fig,"maps")
        fig,axs=plt.subplots(1,3,figsize=(12,4),layout="constrained")
        for ax,k,v in zip(axs,("Nearest","Gaussian"),(a,b)):
            e=np.where(m,v-y,np.nan)
            im=ax.imshow(e,cmap="RdBu_r",vmin=-1,vmax=1);ax.set_title(k);ax.set_axis_off()
            axs[2].hist(e[np.isfinite(e)],bins=np.linspace(-1.5,1.5,80),density=True,histtype="step",label=k)
        axs[2].set(xlabel="Error (K)",ylabel="Density");axs[2].legend()
        fig.colorbar(im,ax=axs[:2],label="Error (K)",extend="both");finish(fig,"errors")

if __name__=="__main__":
    cmd=sys.argv[1]
    if cmd in MODES:resample(cmd)
    else:{f.__name__:f for f in (stage,invariance,report,render)}[cmd]()
