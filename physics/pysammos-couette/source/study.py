"""Synthetic Couette shear with Pysammos's compact Gaussian and scalar reducer."""
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from pysammos.spatial_weights.kernels import gaussian
from pysammos.macroscopic_fields.gridded.scalars import scalar_monodisperse

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
D=.002
RATE=20.
WIDTHS=(1.,2.,3.5)
SPACINGS=(.5,1.,2.)

def generate():
    rng=np.random.default_rng(20261209)
    lattice=np.indices((16,10,25)).reshape(3,-1).T
    points=(lattice+.5+rng.uniform(-.26,.26,lattice.shape))*D
    mass=np.full(len(points),2500*np.pi*D**3/6,dtype=np.float32)
    stream=(RATE*points[:,2]).astype(np.float32)
    np.savez_compressed(OUT/"particles.npz",position=points,mass=mass,velocity_x=stream)

def evaluate(points,mass,velocity,width,spacing):
    w=width*D
    dx=spacing*D
    cutoff=3*w
    edges=[np.arange(-11*D,(top+11)*D+dx*.1,dx)+dx/2 for top in (16,10,25)]
    grid=np.stack(np.meshgrid(*edges,indexing="ij"),axis=-1)
    query=grid.reshape(-1,3)
    tree=cKDTree(points)
    rho=np.zeros(len(query))
    momentum=np.zeros_like(rho)
    second=np.zeros_like(rho)
    w0=gaussian(cutoff,0.)
    for start in range(0,len(query),2048):
        stop=min(start+2048,len(query))
        z=query[start:stop]
        near=tree.query_ball_point(z,cutoff,workers=1)
        sizes=np.fromiter(map(len,near),np.int32,len(near))
        ind=np.fromiter((i for group in near for i in group),np.int32,int(sizes.sum()))
        if not len(ind):
            continue
        indptr=np.r_[0,np.cumsum(sizes,dtype=np.int32),len(ind)].astype(np.int32)
        delta=points[ind]-np.repeat(z,sizes,axis=0)
        weights=w0*np.exp(-np.einsum("ij,ij->i",delta,delta)/(2*w*w))
        sl=slice(start,stop)
        rho[sl]=scalar_monodisperse(weights,ind,indptr,mass)
        momentum[sl]=scalar_monodisperse(weights,ind,indptr,mass*velocity)
        second[sl]=scalar_monodisperse(weights,ind,indptr,mass*velocity**2)
    u=np.divide(momentum,rho,out=np.zeros_like(rho),where=rho>0)
    stress=np.maximum(second-momentum*u,0)
    return edges,rho.reshape(grid.shape[:-1]),u.reshape(grid.shape[:-1]),stress.reshape(grid.shape[:-1])

def artifact(name):
    local=OUT/name
    if local.exists():
        return local
    found=sorted(Path("inputs").rglob(name))
    if len(found)!=1:
        raise ValueError(f"Expected one {name}: {found}")
    return found[0]

def load(name):
    with np.load(artifact(name)) as z:
        return dict(z)

def measure(points,mass,velocity,width,spacing):
    edges,rho,u,k=evaluate(points,mass,velocity,width,spacing)
    x,y,z=edges
    interior=np.ix_((x>3*D)&(x<13*D),(y>2*D)&(y<8*D),(z>6*D)&(z<19*D))
    zi=z[interior[2].ravel()]
    r=rho[interior]
    profile=np.sum(r*u[interior],axis=(0,1))/np.sum(r,axis=(0,1))
    fit=np.polyfit(zi,profile,1)
    prediction=np.polyval(fit,zi)
    denom=np.sum((profile-profile.mean())**2)
    grad=np.gradient(u,spacing*D,axis=2)
    relative_mass=abs(rho.sum()*(spacing*D)**3/np.sum(mass,dtype=float)-1)
    from scipy.ndimage import gaussian_filter
    residual=r-gaussian_filter(r,1.,mode="nearest")
    values=dict(width=width,spacing=spacing,mass_error=float(relative_mass),
                shear_rate=float(fit[0]),shear_error=float(abs(fit[0]/RATE-1)),
                r_squared=float(1-np.sum((profile-prediction)**2)/denom) if denom>0 else None,
                density_high_frequency_variance=float(np.var(residual)),
                rate_rmse=float(np.sqrt(np.mean((grad[interior]-RATE)**2))),
                max_velocity=float(np.abs(u).max()),max_strain=float(np.abs(grad).max()),
                max_kinetic_stress=float(k.max()),
                finite=bool(np.isfinite(rho).all() and np.isfinite(u).all() and np.isfinite(k).all()))
    return values,dict(z=zi,velocity=profile,density=r.mean(axis=(0,1)),kinetic=k[interior].mean(axis=(0,1)))

if __name__=="__main__":
    import csv
    import json
    import sys
    stage=sys.argv[1]
    def dump(name,data):
        (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")

    if stage=="prepare":
        generate()
    else:
        p=load("particles.npz")
        args=(p["position"],p["mass"],p["velocity_x"])
        if stage=="baseline":
            row,profiles=measure(*args,2.,1.)
            np.savez_compressed(OUT/"profiles.npz",**profiles)
            dump("baseline.json",row)
        elif stage=="sweep":
            rows=[measure(*args,w,h)[0] for w in WIDTHS for h in SPACINGS]
            with (OUT/"sweep.csv").open("w",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
        elif stage=="null":
            row,_=measure(args[0],args[1],np.zeros_like(args[2]),2.,1.)
            dump("null.json",row)
        elif stage in ("report","render"):
            baseline=json.loads(artifact("baseline.json").read_text())
            null=json.loads(artifact("null.json").read_text())
            with artifact("sweep.csv").open() as f:
                rows=list(csv.DictReader(f))
            numeric=lambda name:np.asarray([float(row[name]) for row in rows]).reshape(3,3)
            variance=numeric("density_high_frequency_variance")
            mass=numeric("mass_error")
            checks=dict(finite=len(rows)==9 and baseline["finite"] and null["finite"] and all(r["finite"]=="True" for r in rows),
                        mass_conserved=bool(mass.max()<=.02),
                        shear_recovered=baseline["shear_error"]<=.05 and baseline["r_squared"]>=.98,
                        smoothing_monotonic=bool((np.diff(variance[:,1])<0).all()),
                        static_null=max(null[key] for key in ("max_velocity","max_strain","max_kinetic_stress"))<=1e-12)
            if stage=="report":
                dump("validation.json",dict(checks=checks,baseline=baseline,null=null,
                                            max_mass_error=float(mass.max()),variance_at_unit_spacing=variance[:,1].tolist()))
            else:
                import matplotlib.pyplot as plt
                pts=p["position"]/D
                fig,ax=plt.subplots(figsize=(6,5),layout="constrained")
                points=ax.scatter(pts[:,0],pts[:,2],c=p["velocity_x"],s=3,cmap="viridis")
                fig.colorbar(points,ax=ax,label="Particle velocity (m/s)")
                ax.set(title="Synthetic particle positions and Couette shear",xlabel="x / d",ylabel="z / d")
                fig.savefig(OUT/"input.png",dpi=150)
                plt.close(fig)
                prof=load("profiles.npz")
                fig,ax=plt.subplots(1,3,sharey=True,figsize=(11,4),layout="constrained")
                ax[0].plot(prof["z"]*RATE,prof["z"]/D,label="Prescribed",ls="--")
                ax[0].plot(prof["velocity"],prof["z"]/D,label="Computed")
                ax[0].plot(np.zeros_like(prof["z"]),prof["z"]/D,label="Static null",ls=":")
                ax[0].legend()
                ax[0].set(xlabel="Velocity (m/s)",ylabel="z / d")
                ax[1].plot(prof["density"],prof["z"]/D)
                ax[1].set(xlabel="Density (kg/m³)")
                ax[2].plot(prof["kinetic"],prof["z"]/D)
                ax[2].set(xlabel="Kinetic stress xx (Pa)")
                fig.savefig(OUT/"profiles.png",dpi=150)
                plt.close(fig)
                fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
                for ax,data,title in zip(axes,(np.log10(variance),numeric("rate_rmse")),
                                         ("Log₁₀ high-frequency density variance","Shear-rate RMSE (s⁻¹)")):
                    img=ax.imshow(data,cmap="viridis")
                    fig.colorbar(img,ax=ax)
                    ax.set(title=title,xlabel="Mesh spacing / d",ylabel="Kernel width / d",
                           xticks=range(3),yticks=range(3),xticklabels=SPACINGS,yticklabels=WIDTHS)
                fig.savefig(OUT/"sweep.png",dpi=150)
                plt.close(fig)
        else:
            raise ValueError(stage)
