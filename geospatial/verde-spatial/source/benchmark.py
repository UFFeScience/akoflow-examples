"""Verde gridding on a synthetic survey with known scalar and vector fields."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
from scipy.interpolate import LinearNDInterpolator
from sklearn.metrics import r2_score
from sklearn.model_selection import KFold
import verde as vd

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
DAMP=(1e-7,1e-4,1e-2)
MINDIST=(.3,2.)
TASKS=("scalar","spatial","random","vector")


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def inputs():
    with np.load(OUT/"survey.npz") as d:
        return {k:d[k] for k in d.files}


def field(x,y):
    return (9*np.exp(-((x-23)**2+(y-34)**2)/300)
            -7*np.exp(-((x-72)**2+(y-67)**2)/550)
            +4*np.exp(-((x-43)**2+(y-76)**2)/240)+.085*x-.045*y)


def vectors(x,y):
    dx,dy=x-48,y-55
    g=np.exp(-(dx*dx+dy*dy)/1300)
    return -dy*g/10+.023*x,dx*g/10-.016*y


def stage():
    rng=np.random.default_rng(2018)
    lines=np.repeat(np.linspace(.5,99.5,18),46)
    x=np.clip(lines+rng.normal(0,.45,len(lines)),0,100)
    y=np.clip(np.tile(np.linspace(0,100,46),18)+rng.normal(0,.4,len(lines)),0,100)
    x=np.r_[x,0,0,100,100]
    y=np.r_[y,0,100,0,100]
    noise=rng.normal(0,.33,len(x))
    # Track-level offsets make nearby random-fold training observations correlated.
    bias=np.r_[np.repeat(rng.normal(0,.33,18),46),np.zeros(4)]
    data=field(x,y)+noise+bias
    g=np.linspace(0,100,50)
    gx,gy=np.meshgrid(g,g)
    vx,vy=rng.uniform(0,100,(2,420))
    ve,vn=vectors(vx,vy)
    u,v=vectors(gx,gy)
    np.savez_compressed(OUT/"survey.npz",x=x,y=y,data=data,gx=gx,gy=gy,
                        truth=field(gx,gy),vx=vx,vy=vy,ve=ve+rng.normal(0,.08,len(ve)),
                        vn=vn+rng.normal(0,.08,len(vn)),u=u,v=v)
    write("manifest",dict(seed=2018,units="km",scalar_points=len(x),vector_points=len(vx),
                          grid_shape=list(gx.shape),damping=DAMP,mindist_km=MINDIST,cv_block_km=20))


def score(y,q):
    y=np.asarray(y)
    q=np.asarray(q)
    return dict(rmse=float(np.sqrt(np.mean((q-y)**2))),r2=float(r2_score(y.ravel(),q.ravel())))


def scalar():
    d=inputs()
    coords=(d["x"],d["y"])
    grid=(d["gx"],d["gy"])
    data=d["data"]
    truth=d["truth"]
    block=vd.BlockMean(spacing=5)
    reduced=block.filter(coords,data)
    chain=vd.Chain([("trend",vd.Trend(degree=1)),("block",vd.BlockMean(spacing=5)),
                    ("spline",vd.Spline(damping=1e-4,mindist=.3))])
    blocked=chain.fit(coords,data).predict(grid)
    raw=vd.Spline(damping=1e-4,mindist=.3).fit(coords,data).predict(grid)
    linear=LinearNDInterpolator(np.column_stack(coords),data)(*grid)
    mask=np.isfinite(linear)
    write("scalar",dict(block=score(truth,blocked),spline=score(truth,raw),
                       linear=score(truth[mask],linear[mask]),block_common=score(truth[mask],blocked[mask]),
                       reduction=1-len(reduced[1])/len(data),n_reduced=len(reduced[1]),linear_coverage=float(mask.mean()),
                       normalized_rmse=score(truth,blocked)["rmse"]/float(np.std(truth))))
    np.savez_compressed(OUT/"scalar.npz",blocked=blocked,linear=linear,raw=raw)


def cv(name):
    d=inputs()
    xy=(d["x"],d["y"])
    y=d["data"]
    grid=(d["gx"],d["gy"])
    truth=d["truth"]
    splitter=(vd.BlockKFold(spacing=20,n_splits=5,shuffle=True,random_state=2018)
              if name=="spatial" else KFold(n_splits=5,shuffle=True,random_state=2018))
    rows=[]
    for damping in DAMP:
        for mindist in MINDIST:
            m=vd.Spline(damping=damping,mindist=mindist)
            scores=vd.cross_val_score(m,xy,y,cv=splitter,scoring="r2")
            q=m.fit(xy,y).predict(grid)
            rows.append(dict(damping=damping,mindist=mindist,cv_r2=float(np.mean(scores)),
                             cv_folds=np.asarray(scores).tolist(),grid=score(truth,q)))
    model=vd.SplineCV(dampings=DAMP,mindists=MINDIST,cv=splitter,scoring="r2").fit(xy,y)
    predicted=model.predict(grid)
    best=max(rows,key=lambda r:r["cv_r2"])
    write(name,dict(candidates=rows,best=best,selected_grid=score(truth,predicted),
                    oracle_rmse=min(row["grid"]["rmse"] for row in rows)))
    np.savez_compressed(OUT/f"{name}.npz",prediction=predicted)


def vector():
    d=inputs()
    xyz=(d["vx"],d["vy"])
    uv=(d["ve"],d["vn"])
    xy=(d["gx"],d["gy"])
    models={"coupled":vd.VectorSpline2D(poisson=.35,mindist=.3,damping=1e-4),
            "separate":vd.Vector([vd.Spline(mindist=.3,damping=1e-4),vd.Spline(mindist=.3,damping=1e-4)])}
    data={}
    metrics={}
    for name,m in models.items():
        u,v=m.fit(xyz,uv).predict(xy)
        data[name+"_u"]=u
        data[name+"_v"]=v
        metrics[name]=dict(east=score(d["u"],u),north=score(d["v"],v),
                           vector_rmse=float(np.sqrt(np.mean((d["u"]-u)**2+(d["v"]-v)**2))))
    write("vector",metrics)
    np.savez_compressed(OUT/"vector.npz",**data)


def report():
    r={k:read(k) for k in TASKS}
    a,b,c,v=(r[k] for k in TASKS)
    checks=dict(block_r2=a["block"]["r2"]>=.98,block_normalized_rmse=a["normalized_rmse"]<=.05,
                reduction=a["reduction"]>=.5,block_vs_linear=a["block_common"]["rmse"]<=.85*a["linear"]["rmse"],
                spatial_grid_r2=b["selected_grid"]["r2"]>=.95,cv_optimism=c["best"]["cv_r2"]>b["best"]["cv_r2"],
                spatial_vs_oracle=b["selected_grid"]["rmse"]<=1.05*b["oracle_rmse"],
                vector_r2=min(v["coupled"][key]["r2"] for key in ("east","north"))>=.97,
                vector_vs_separate=v["coupled"]["vector_rmse"]<=v["separate"]["vector_rmse"])
    write("validation",checks)
    write("results",r)
    with (OUT/"metrics.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["cv","damping","mindist_km","cv_r2","truth_rmse"])
        w.writerows((k,p["damping"],p["mindist"],p["cv_r2"],p["grid"]["rmse"]) for k in ("spatial","random")
                    for p in r[k]["candidates"])


def render():
    d=inputs()
    r=read("results")
    with np.load(OUT/"scalar.npz") as s:
        fig,axes=plt.subplots(2,2,figsize=(8,7),layout="constrained")
        m=axes[0,0].imshow(d["truth"],origin="lower",extent=[0,100,0,100],cmap="viridis")
        axes[0,1].scatter(d["x"],d["y"],c=d["data"],s=5,cmap="viridis",norm=m.norm)
        axes[1,0].imshow(s["blocked"],origin="lower",extent=[0,100,0,100],cmap="viridis",norm=m.norm)
        err=s["blocked"]-d["truth"]
        q=axes[1,1].imshow(err,origin="lower",extent=[0,100,0,100],cmap="coolwarm",vmin=-abs(err).max(),vmax=abs(err).max())
        for ax,label in zip(axes.ravel(),("True anomaly","Synthetic survey","Trend + blocks + spline","Residual")):
            ax.set(title=label,aspect="equal",xlabel="East (km)",ylabel="North (km)")
        fig.colorbar(m,ax=[axes[0,0],axes[0,1],axes[1,0]],label="Anomaly")
        fig.colorbar(q,ax=axes[1,1],label="Error")
        fig.savefig(OUT/"scalar.png",dpi=150)
        plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(9,3.5),layout="constrained")
    for k,label in (("spatial","Spatial blocks"),("random","Random folds")):
        rows=r[k]["candidates"]
        axes[0].plot([a["cv_r2"] for a in rows],"o-",label=label)
    rows=r["spatial"]["candidates"]
    axes[1].plot([a["grid"]["rmse"] for a in rows],"o-")
    for ax,y in zip(axes,("Held-out R²","Noiseless grid RMSE")):
        ax.set(ylabel=y,xticks=range(len(rows)),xticklabels=[f"{a['damping']:g}\n{a['mindist']:g}" for a in rows],
               xlabel="Damping (upper) and mindist in km (lower)")
    axes[0].legend()
    fig.savefig(OUT/"cv.png",dpi=150)
    plt.close(fig)
    with np.load(OUT/"vector.npz") as v:
        fig,axes=plt.subplots(1,3,figsize=(10,3.6),layout="constrained")
        s=(slice(None,None,4),slice(None,None,4))
        for ax,(u,n,title) in zip(axes,((d["u"],d["v"],"True"),(v["coupled_u"],v["coupled_v"],"Coupled spline"))):
            ax.quiver(d["gx"][s],d["gy"][s],u[s],n[s],scale=28)
            ax.set(title=title,aspect="equal",xlim=(0,100),ylim=(0,100))
        err=np.hypot(v["coupled_u"]-d["u"],v["coupled_v"]-d["v"])
        im=axes[2].imshow(err,origin="lower",extent=[0,100,0,100],cmap="magma")
        axes[2].set(title="Vector error magnitude")
        fig.colorbar(im,ax=axes[2])
        fig.savefig(OUT/"vector.png",dpi=150)
        plt.close(fig)


if __name__=="__main__":
    name=sys.argv[1]
    if name in ("spatial","random"):
        cv(name)
    else:
        {f.__name__:f for f in (stage,scalar,vector,report,render)}[name]()
