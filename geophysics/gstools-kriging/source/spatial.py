"""Seeded anisotropic field, directional variograms, LOOCV, and conditional fields."""
import json
import sys
from pathlib import Path

import gstools as gs
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

out=Path("outputs")
out.mkdir(exist_ok=True)
angle=np.pi/6


def save(n,d):
    (out/f"{n}.json").write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")


def fig(f,n):
    f.savefig(out/f"{n}.png",dpi=140)
    plt.close(f)


def model(nugget=.1):
    return gs.Matern(dim=2,var=2.,len_scale=[20.,8.],angles=angle,nu=1.5,nugget=nugget)


def drift(x,y):
    return .04*x-.025*y


def stage():
    axis=np.linspace(0,100,100)
    xx,yy=np.meshgrid(axis,axis,indexing="ij")
    rng=np.random.default_rng(20220421)
    xy=rng.uniform(0,100,(2,250))
    field=gs.SRF(model(0),seed=20220420)
    x,y=xy
    residual=field((x,y),mesh_type="unstructured",store=False)+rng.normal(0,np.sqrt(.1),250)
    z=residual+drift(x,y)
    reference=field((xx.ravel(),yy.ravel()),mesh_type="unstructured",store=False).reshape(xx.shape)+drift(xx,yy)
    np.savez_compressed(out/"inputs.npz",axis=axis,xy=xy,z=z,residual=residual,reference=reference)
    f,ax=plt.subplots(figsize=(6,5),layout="constrained")
    im=ax.imshow(reference.T,origin="lower",extent=[0,100,0,100],cmap="viridis")
    ax.scatter(x,y,s=6,c="white",alpha=.75,label="250 sampled locations")
    ax.set(xlabel="x",ylabel="y",title="Synthetic anisotropic Matérn field and stations");ax.legend()
    f.colorbar(im,ax=ax,label="Simulated value");fig(f,"inputs")


def variogram(d):
    x,y=d["xy"]; z=d["z"]
    a=np.column_stack((np.ones(len(x)),x,y))
    residual=z-a@np.linalg.lstsq(a,z,rcond=None)[0]
    directions=np.array([[np.cos(angle),np.sin(angle)],[-np.sin(angle),np.cos(angle)]])
    lag,g,count=gs.vario_estimate((x,y),residual,bin_edges=np.arange(0,51,5),direction=directions,angles_tol=np.pi/12,return_counts=True)
    def fitted(p):
        var,major,minor,nug=p
        return np.array([gs.Matern(dim=1,var=var,len_scale=l,nugget=nug,nu=1.5).variogram(lag) for l in (major,minor)])
    weight=np.sqrt(count/np.max(count))
    p=least_squares(lambda p:((fitted(p)-g)*weight).ravel(),[2.,20.,8.,.1],
                    bounds=([.01,1,1,0],[15,100,100,5])).x
    v,major,minor,nug=map(float,p)
    save("variogram",dict(variance=v,major_length=major,minor_length=minor,ratio=major/minor,nugget=nug))
    generated=fitted(p)
    f,ax=plt.subplots(figsize=(7,4),layout="constrained")
    for a,l,label in zip(g,generated,("30°","120°")):
        line=ax.plot(lag,l,label=f"{label} fit")[0]
        ax.scatter(lag,a,color=line.get_color())
    ax.set(xlabel="Lag",ylabel="Semivariance",title="Directional variograms after estimated linear detrending")
    ax.legend();fig(f,"variogram")


def loocv(d,name):
    x,y=d["xy"];z=d["z"]; n=len(z)
    mod=model()
    iso=mod.isometrize((x,y))
    delta=iso[:,:,None]-iso[:,None,:]
    cov=mod.covariance(np.sqrt(np.sum(delta**2,axis=0)))+mod.nugget*np.eye(n)
    f=np.ones((n,1)) if name=="ordinary" else np.column_stack((np.ones(n),(x-50)/50,(y-50)/50))
    k=np.block([[cov,f],[f.T,np.zeros((f.shape[1],f.shape[1]))]])
    inv=np.linalg.inv(k)
    # Leave-one-out residual from the diagonal of the augmented kriging inverse.
    error=(inv[:n,:n]@z)/inv.diagonal()[:n]
    pred=z-error
    r2=1-np.sum(error**2)/np.sum((z-z.mean())**2)
    save(name,dict(rmse=float(np.sqrt(np.mean(error**2))),r2=float(r2)))
    np.savetxt(out/f"{name}.csv",np.c_[x,y,z,pred],delimiter=",",header="x,y,observed,predicted",comments="")


def ensemble(d,batch):
    xy,z,axis=d["xy"],d["z"],d["axis"]
    xx,yy=np.meshgrid(axis,axis,indexing="ij")
    x=np.r_[xx.ravel(),xy[0]];y=np.r_[yy.ravel(),xy[1]]
    kr=gs.krige.Universal(model(),cond_pos=tuple(xy),cond_val=z,drift_functions="linear",exact=True)
    cond=gs.CondSRF(kr)
    fields=[];maxerr=0.
    for seed in range(20220422+batch*8,20220430+batch*8):
        values=cond((x,y),mesh_type="unstructured",seed=seed,store=False)
        maxerr=max(maxerr,float(np.max(abs(values[-len(z):]-z))))
        fields.append(values[:xx.size].reshape(xx.shape))
    np.savez_compressed(out/f"ensemble-{batch}.npz",fields=np.asarray(fields),maxerr=maxerr)


def report(d):
    diag={n:json.loads((out/f"{n}.json").read_text()) for n in ("variogram","ordinary","universal")}
    chunks=[np.load(out/f"ensemble-{b}.npz") for b in range(4)]
    fields=np.concatenate([x["fields"] for x in chunks])
    maxerr=max(float(x["maxerr"]) for x in chunks)
    for x in chunks:x.close()
    axis=d["axis"]; xy=d["xy"];z=d["z"]
    xx,yy=np.meshgrid(axis,axis,indexing="ij")
    distances=cKDTree(xy.T).query(np.column_stack((xx.ravel(),yy.ravel())))[0]
    mean,var=fields.mean(axis=0),fields.var(axis=0,ddof=1)
    kr=gs.krige.Universal(model(),cond_pos=tuple(xy),cond_val=z,drift_functions="linear",exact=True)
    kr_mean,_=kr((xx.ravel(),yy.ravel()),mesh_type="unstructured",store=False)
    diag["ensemble"]=dict(realizations=len(fields),conditioning_max_residual=maxerr,
         near_station_variance=float(np.mean(var.ravel()[distances<1.5])),
         farther_variance=float(np.mean(var.ravel()[distances>5])),
         mean_vs_kriging_rmse=float(np.sqrt(np.mean((mean.ravel()-kr_mean)**2))))
    v,o,u,e=diag.values()
    save("results",diag)
    save("validation",dict(anisotropy=v["ratio"]>=1.5,variance_range=1<=v["variance"]<=4,
        universal_improvement=u["rmse"]<o["rmse"],universal_r2=u["r2"]>=.70,exact_conditioning=maxerr<=1e-6,
        variance_away_increases=e["farther_variance"]>e["near_station_variance"]))
    f,axes=plt.subplots(1,3,figsize=(12,3.8),layout="constrained")
    for ax,vv,title in zip(axes,(fields[0],mean,var),("Conditional draw 1","Ensemble mean","Ensemble variance")):
        im=ax.imshow(vv.T,origin="lower",extent=[0,100,0,100],cmap="viridis")
        ax.scatter(*xy,s=2,c="white",alpha=.5)
        ax.set(title=title,xlabel="x",ylabel="y");f.colorbar(im,ax=ax,shrink=.8)
    fig(f,"ensemble")
    np.savez_compressed(out/"summary-fields.npz",mean=mean,variance=var,kriging_mean=kr_mean.reshape(mean.shape))


mode=sys.argv[1]
if mode=="stage":stage()
else:
    with np.load(out/"inputs.npz") as data:
        if mode=="variogram":variogram(data)
        elif mode in ("ordinary","universal"):loocv(data,mode)
        elif mode=="ensemble":ensemble(data,int(sys.argv[2]))
        elif mode=="report":report(data)
        else:raise ValueError(mode)
