"""Compare block-wise NDVI, interpolation and nodata controls."""
import csv
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
import rasterio as rio
from rasterio.transform import from_origin
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
N=512
NODATA=-9999.
SRC="EPSG:32723"
DST="EPSG:4326"
METHODS=("nearest","bilinear","cubic")
Y,X=np.indices((N,N))

def save(k,v):
    (OUT/f"{k}.json").write_text(json.dumps(v,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def write(k,v,**profile):
    if v.ndim==2:v=v[None]
    p=dict(driver="GTiff",width=N,height=N,count=len(v),dtype="float32",
        crs=SRC,transform=from_origin(675000,7470000,10,10),nodata=NODATA,
        tiled=True,blockxsize=128,blockysize=128,compress="deflate")
    p.update(profile)
    with rio.open(OUT/f"{k}.tif","w",**p) as d:d.write(v.astype("f4"))

def stage():
    rng=np.random.default_rng(2026)
    z=np.where(Y<174+38*np.sin(X/75),0,np.where(X+35*np.sin(Y/64)<255,1,2))
    smooth=.012*np.sin(X/79)*np.cos(Y/68)
    base=np.array([[.045,.085,.245],[.085,.135,.263],[.07,.12,.285],[.39,.038,.315]])
    bands=base[:,z]+smooth+rng.normal(0,.0008,(4,N,N))
    mask=(X<14)|(X>=N-14)|(Y<14)|(Y>=N-14)|((X-340)**2+(Y-405)**2<23**2)
    bands[:,mask]=NODATA
    write("scene",bands)
    control=np.full((2,N,N),.25)
    control[:,X<N//10]=NODATA
    write("null-scene",control)
    np.savez_compressed(OUT/"labels.npz",labels=z)
    save("manifest",dict(seed=2026,crs=SRC,pixel_m=10,rows=N,block=128,bands=["blue","green","red","nir"],nodata=NODATA))

def index(red,nir):
    good=(red!=NODATA)&(nir!=NODATA)&((red+nir)!=0)
    return np.divide(nir-red,nir+red,out=np.full_like(red,NODATA),where=good)

def windows(source,output,red,nir):
    with rio.open(OUT/f"{source}.tif") as d:
        p=d.profile.copy();p["count"]=1
        with rio.open(OUT/f"{output}.tif","w",**p) as t:
            for _,win in d.block_windows(1):
                a,b=d.read([red,nir],window=win);t.write(index(a,b),1,window=win)
        return d.read([red,nir])

def ndvi():
    r,n=windows("scene","ndvi",3,4)
    full=index(r,n)
    with rio.open(OUT/"ndvi.tif") as d, np.load(OUT/"labels.npz") as labels:
        v=d.read(1); z=labels["labels"]; good=full!=NODATA
        save("ndvi",dict(max_difference=float(np.max(abs(full[good]-v[good]))),
            exact_mask=bool(np.array_equal(v==NODATA,~good)),
            class_means={k:float(v[good&(z==i)].mean()) for i,k in enumerate(("vegetation","water","urban"))}))

def roundtrip(v,d,k):
    t,w,h=calculate_default_transform(d.crs,DST,d.width,d.height,*d.bounds)
    mid=np.full((h,w),NODATA,np.float32); out=np.full_like(v,NODATA)
    kw=dict(src_nodata=NODATA,dst_nodata=NODATA,resampling=getattr(Resampling,k),num_threads=1)
    reproject(v,mid,src_transform=d.transform,src_crs=d.crs,dst_transform=t,dst_crs=DST,**kw)
    reproject(mid,out,src_transform=t,src_crs=DST,dst_transform=d.transform,dst_crs=d.crs,**kw)
    return out

def warp():
    rows=[]
    # Interior RMSE uses an independent continuous field, not sharp class boundaries.
    smooth=(.30+.05*np.sin(X/28)+.05*np.cos(Y/29)+.024*np.sin((X+Y)/44)).astype("f4")
    with rio.open(OUT/"scene.tif") as d:
        red,nir=d.read([3,4]); v=index(red,nir)
        b=d.bounds; xx=[b.left,b.left,b.right,b.right]; yy=[b.bottom,b.top,b.bottom,b.top]
        x,y=transform(DST,SRC,*transform(SRC,DST,xx,yy))
        error=max(np.max(np.abs(np.array(xx)-x)),np.max(np.abs(np.array(yy)-y)))
        for k in METHODS:
            o=roundtrip(v,d,k); s=roundtrip(smooth,d,k)
            write(f"roundtrip-{k}",o)
            original=v!=NODATA; common=original&(o!=NODATA)
            err=s[16:-16,16:-16]-smooth[16:-16,16:-16]
            rows.append(dict(method=k,bounds_error_m=float(error),
                interior_rmse=float(np.sqrt(np.mean(err**2))),
                scene_rmse=float(np.sqrt(np.mean((o[common]-v[common])**2))),
                valid_coverage=float(common.sum()/original.sum()),
                mask_changes=int(np.count_nonzero(original!=(o!=NODATA)))))
    save("warp",rows)

def controls():
    r,n=windows("null-scene","null-ndvi",1,2)
    missing=r==NODATA
    with rio.open(OUT/"null-ndvi.tif") as d:
        v=d.read(1)
        w=roundtrip(v,d,"nearest")
        save("controls",dict(max_abs=float(np.max(abs(v[~missing]))),
            exact_mask=bool(np.array_equal(v==NODATA,missing)),
            warped_max_abs=float(np.max(abs(w[w!=NODATA]))),
            warped_mask_changes=int(np.count_nonzero((w==NODATA)!=missing))))

def report():
    a,b,c=map(read,("ndvi","warp","controls"))
    u=a["class_means"]
    checks=dict(windowed=a["max_difference"]<=1e-6 and a["exact_mask"],
        classes=u["vegetation"]>.55 and abs(u["urban"])<.15 and u["water"]<-.15,
        bounds=all(v["bounds_error_m"]<=1e-3 for v in b),
        interpolation=all(v["interior_rmse"]<b[0]["interior_rmse"] for v in b[1:]),
        zero_control=max(c["max_abs"],c["warped_max_abs"])<=1e-6 and c["exact_mask"])
    save("validation",dict(checks=checks,ndvi=a,reprojection=b,controls=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(b[0]));w.writeheader();w.writerows(b)

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    with rio.open(OUT/"scene.tif") as d,rio.open(OUT/"ndvi.tif") as t:
        rgb=d.read([3,2,1]).transpose(1,2,0);v=t.read(1)
        fig,axs=plt.subplots(1,2,figsize=(9,4),layout="constrained")
        axs[0].imshow(np.clip(rgb/.3,0,1));axs[0].set_title("Synthetic input RGB")
        im=axs[1].imshow(np.ma.masked_equal(v,NODATA),vmin=-.6,vmax=.8,cmap="BrBG");axs[1].set_title("Block-wise NDVI")
        for ax in axs:ax.set_axis_off()
        fig.colorbar(im,ax=axs[1],label="NDVI");finish(fig,"scene")
    fig,axs=plt.subplots(1,3,figsize=(11,4),layout="constrained")
    for k,ax in zip(METHODS,axs):
        with rio.open(OUT/f"roundtrip-{k}.tif") as d:
            w=d.read(1);good=(w!=NODATA)&(v!=NODATA)
        im=ax.imshow(np.where(good,w-v,np.nan),cmap="RdBu_r",vmin=-.2,vmax=.2)
        ax.set_title(k.capitalize());ax.set_axis_off()
    fig.colorbar(im,ax=axs,label="Return-grid NDVI error",extend="both");finish(fig,"errors")
    b=read("warp")
    fig,axs=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    for ax,k,title in zip(axs,("interior_rmse","scene_rmse"),("Smooth field interior","Patchy synthetic scene")):
        ax.bar(METHODS,[v[k] for v in b]);ax.set(ylabel="Round-trip RMSE",title=title)
    finish(fig,"comparison")

if __name__=="__main__":
    {f.__name__:f for f in (stage,ndvi,warp,controls,report,render)}[sys.argv[1]]()
