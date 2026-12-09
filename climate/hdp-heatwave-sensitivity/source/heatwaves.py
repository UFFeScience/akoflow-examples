"""Synthetic gridded HDP threshold and event recovery."""
from pathlib import Path
import csv
import json
import sys
import numpy as np

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
P=(.9,.95,.99)
LENGTHS=(3,5,7)
EVENTS=((175,5),(195,7),(220,10))

def emit(name,obj):
    (OUT/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")

def stage():
    import dask
    import xarray as xr
    from hdp.threshold import compute_threshold
    n=30*365
    y,x=np.meshgrid(np.linspace(25,35,10),np.linspace(-103,-93,10),indexing="ij")
    rng=np.random.default_rng(42)
    mean=24-((y-25)*.45)+.2*(x+103)
    a=mean[None,:,:]+8*np.cos(2*np.pi*((np.arange(n)%365)-200)/365)[:,None,None]+rng.normal(0,1.35,(n,10,10))
    times=xr.date_range("1971-01-01",periods=n,calendar="noleap",use_cftime=True)
    ref=xr.DataArray(a.astype(np.float32),dims=("time","lat","lon"),
         coords={"time":times,"lat":y[:,0],"lon":x[0]},name="tmax",attrs={"units":"degC"}).chunk({"lat":5,"lon":5})
    with dask.config.set(scheduler="synchronous"):
        q=compute_threshold(ref,np.array(P))["tmax_threshold"].transpose("percentile","doy","lat","lon").compute().values
    doy=np.arange(10*365)%365
    cold=q[0,doy]-2
    test=cold.copy()
    spatial=np.linspace(.18,2.2,10)[None,:]*np.ones((10,1))
    for k,(day,duration) in enumerate(EVENTS):
        # Plant three events in test year 3, distinct across the threshold grid.
        sl=slice(2*365+day,2*365+day+duration)
        test[sl]=q[0,doy[sl]]+spatial[None,:,:]+.26*k
    np.savez_compressed(OUT/"climate.npz",threshold=q,test=test,null=cold,doy=doy,
                        lat=y[:,0],lon=x[0])

def measure(field,threshold,doy,days):
    from hdp.metric import compute_heatwave_metrics
    starts=np.arange(10)*365
    seasons=np.column_stack((starts,starts+365))
    result=np.empty((4,10,10,10),dtype=int)
    for i,j in np.ndindex(field.shape[1:]):
        result[:,:,i,j]=compute_heatwave_metrics(np.ascontiguousarray(field[:,i,j]),
            np.ascontiguousarray(threshold[:,i,j]),doy,days,0,0,seasons)
    return result

def baseline():
    d=np.load(OUT/"climate.npz")
    m=measure(d["test"],d["threshold"][0],d["doy"],3)
    np.savez_compressed(OUT/"baseline.npz",HWF=m[0],HWN=m[1],HWD=m[2],HWA=m[3])

def sweep():
    d=np.load(OUT/"climate.npz")
    counts=np.empty((3,3,10,10),dtype=int)
    with (OUT/"sweep.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("percentile","min_days","mean_event_days","mean_events","mean_max_duration"))
        for i,p in enumerate(P):
            for j,l in enumerate(LENGTHS):
                m=measure(d["test"],d["threshold"][i],d["doy"],l)
                counts[i,j]=m[0].sum(axis=0)
                w.writerow((100*p,l,float(counts[i,j].mean()),float(m[1].sum(axis=0).mean()),
                            float(m[2].max(axis=0).mean())))
    np.save(OUT/"sweep-days.npy",counts)

def null():
    d=np.load(OUT/"climate.npz")
    m=measure(d["null"],d["threshold"][0],d["doy"],3)
    emit("null.json",dict(days=int(m[0].sum()),events=int(m[1].sum())))

def report():
    b=np.load(OUT/"baseline.npz");s=np.load(OUT/"sweep-days.npy")
    z=json.loads((OUT/"null.json").read_text())
    exact=(b["HWN"][2]==3)&(b["HWD"][2]==10)&(b["HWF"][2]==22)
    emit("validation.json",dict(checks=dict(known_events=bool(exact.all() and b["HWF"].sum()==2200),
        percentile_monotone=bool((np.diff(s,axis=0)<=0).all()),
        duration_monotone=bool((np.diff(s,axis=1)<=0).all()),null=z==dict(days=0,events=0)),
        recovered_cells=int(exact.sum()),null=z,mean_days=s.mean(axis=(2,3)).tolist()))

def render():
    import matplotlib.pyplot as plt
    d=np.load(OUT/"climate.npz");b=np.load(OUT/"baseline.npz")
    q=d["threshold"];f=d["test"]; t=np.arange(165,235)
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    ax.plot(t,f[t+730,5,5],label="Synthetic daily max")
    ax.plot(t,q[0,t,5,5],label="Seasonal p90")
    ax.plot(t,q[2,t,5,5],label="Seasonal p99")
    for day,length in EVENTS:ax.axvspan(day,day+length-1,alpha=.16,color="#ce4938")
    ax.set(xlabel="Day of year (zero-based)",ylabel="Temperature (°C)",title="Input temperature and planted warm spells")
    ax.legend();fig.savefig(OUT/"input.png",dpi=150);plt.close(fig)
    s=np.load(OUT/"sweep-days.npy")
    fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    for ax,a,title in zip(axes,(b["HWF"][2],s[2,2]),("90th percentile · 3 days","99th percentile · 7 days")):
        im=ax.imshow(a,origin="lower",vmin=0,vmax=22,cmap="inferno")
        ax.set(title=title,xlabel="Longitude grid index",ylabel="Latitude grid index")
    fig.colorbar(im,ax=axes,label="Heatwave days");fig.savefig(OUT/"maps.png",dpi=150);plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,4),layout="constrained")
    m=s.mean(axis=(2,3));im=ax.imshow(m,vmin=0,vmax=22,cmap="magma")
    for i,j in np.ndindex(m.shape):ax.text(j,i,f"{m[i,j]:.1f}",ha="center",va="center",color="black" if m[i,j]>14 else "white")
    ax.set(title="Mean detected heatwave days per grid cell",xlabel="Minimum duration (days)",ylabel="Seasonal percentile",
           xticks=range(3),xticklabels=LENGTHS,yticks=range(3),yticklabels=(90,95,99))
    fig.colorbar(im,ax=ax,label="Days");fig.savefig(OUT/"sweep.png",dpi=150)

if __name__=="__main__":
    globals()[sys.argv[1]]()
