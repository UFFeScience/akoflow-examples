"""Check potential-field identities for a buried rectangular prism."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from choclo import point, prism
from choclo.constants import GRAVITATIONAL_CONST as G, VACUUM_MAGNETIC_PERMEABILITY as MU

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
COMP=("ee","nn","uu","en","eu","nu")


def save(name,x):
    (OUT/(name+".json")).write_text(json.dumps(x,indent=2,allow_nan=False))


def load(name):
    return json.loads((OUT/(name+".json")).read_text())


def geometry():
    return load("geometry")


def stage():
    save("geometry",dict(bounds=[-1000,1000,-1000,1000,-2000,-1000],
         center=[0,0,-1500],density=500,magnetization=[1.5,.5,-2],altitude=500,
         grid=[-4500,4500,61],altitude_sweep=[500,20000,50]))


def grid(a):
    x=np.linspace(*a["grid"])
    xx,yy=np.meshgrid(x,x)
    return xx,yy,np.full(xx.shape,a["altitude"],dtype=float)


def compute(fn,xyz,args):
    return np.asarray([fn(*p,*args) for p in zip(*(x.flat for x in xyz))]).reshape(
        xyz[0].shape+((-1,) if fn is prism.magnetic_field else ()))


def gravity():
    a=geometry()
    west,east,south,north,bottom,top=a["bounds"]
    mass=(east-west)*(north-south)*(top-bottom)*a["density"]
    args=[*a["bounds"],a["density"]]
    alt=np.geomspace(*a["altitude_sweep"])
    zz=(np.zeros_like(alt),np.zeros_like(alt),alt)
    p_u=compute(prism.gravity_u,zz,args)
    q_u=compute(point.gravity_u,zz,[*a["center"],mass])
    p_v=compute(prism.gravity_pot,zz,args)
    q_v=compute(point.gravity_pot,zz,[*a["center"],mass])
    rel=np.abs((p_u-q_u)/q_u)
    # Composite midpoint rule, integrating outward flux over a cube.
    rows=[]
    for n in [20,40,80]:
        h=5000.
        step=2*h/n
        axis=-h+(np.arange(n)+.5)*step
        u,v=np.meshgrid(axis,axis)
        flux=0.
        for k,fn in enumerate((prism.gravity_e,prism.gravity_n,prism.gravity_u)):
            for sign in [-1,1]:
                xyz=[u,v];xyz.insert(k,np.full(u.shape,sign*h))
                xyz=[arr+origin for arr,origin in zip(xyz,a["center"])]
                flux+=sign*step**2*compute(fn,xyz,args).sum()
        expected=-4*np.pi*G*mass
        rows.append(dict(cells_per_face=n*n,flux=float(flux),relative_error=float(abs((flux-expected)/expected))))
    np.savez_compressed(OUT/"gravity.npz",altitude=alt,relative_error=rel,
        relative_potential_error=abs((p_v-q_v)/q_v),gravity_map=compute(prism.gravity_u,grid(a),args),
        prism_gravity=p_u,point_gravity=q_u,prism_potential=p_v,point_potential=q_v)
    save("gravity",dict(far_error=float(rel[-1]),monotonic=bool(np.all(np.diff(rel)<0)),
                       expected_flux=float(expected),gauss=rows))


def tensor(a):
    xyz=grid(a)
    args=[*a["bounds"],a["density"]]
    return [compute(getattr(prism,"gravity_"+c),xyz,args) for c in COMP]


def gradients():
    a=geometry()
    fields=tensor(a)
    residual=sum(fields[:3])
    xyz=list(grid(a)); step=1.
    args=[*a["bounds"],a["density"]]
    # Mixed derivatives evaluated independently, not by copying matrix entries.
    diffs={}
    for i,j in [(0,1),(0,2),(1,2)]:
        estimates=[]
        for k,l in [(i,j),(j,i)]:
            hi=xyz.copy();lo=xyz.copy()
            hi[l]=xyz[l]+step;lo[l]=xyz[l]-step
            f=getattr(prism,"gravity_"+"enu"[k])
            estimates.append((compute(f,hi,args)-compute(f,lo,args))/(2*step))
        diffs["enu"[i]+"enu"[j]]=float(np.max(abs(estimates[0]-estimates[1])))
    np.savez_compressed(OUT/"gradients.npz",trace=residual,**dict(zip(COMP,fields)))
    save("gradients",dict(trace_max=float(np.max(abs(residual))),mixed_derivative_differences=diffs))


def magnetic():
    a=geometry()
    ee,nn,uu,en,eu,nu=tensor(a)
    m=np.asarray(a["magnetization"])
    q=MU/(4*np.pi*G*a["density"])
    inferred=q*np.stack([ee*m[0]+en*m[1]+eu*m[2],
                         en*m[0]+nn*m[1]+nu*m[2],
                         eu*m[0]+nu*m[1]+uu*m[2]],axis=-1)
    direct=compute(prism.magnetic_field,grid(a),[*a["bounds"],*m])
    residual=direct-inferred
    np.savez_compressed(OUT/"magnetic.npz",direct=direct,inferred=inferred,residual=residual)
    save("magnetic",dict(relative_max=float(np.max(abs(residual))/np.max(abs(direct))),
        absolute_max_T=float(np.max(abs(residual)))))


def validate():
    g,t,m=[load(x) for x in ("gravity","gradients","magnetic")]
    save("validation",dict(checks=dict(farfield=g["monotonic"] and g["far_error"]<=.01,
        gauss=g["gauss"][-1]["relative_error"]<=1e-3,
        laplace=t["trace_max"]<=1e-12,
        symmetry=max(t["mixed_derivative_differences"].values())<=1e-12,
        poisson=m["relative_max"]<=1e-10),gravity=g,gradients=t,magnetic=m))


def render():
    a=geometry()
    g,t,m=[np.load(OUT/(x+".npz")) for x in ("gravity","gradients","magnetic")]
    lo,hi,_=a["grid"]
    extent=[lo/1000,hi/1000,lo/1000,hi/1000]
    def panel(fig,ax,values,title,units):
        mx=np.max(abs(values))
        b=ax.imshow(values,origin="lower",extent=extent,cmap="RdBu_r",vmin=-mx,vmax=mx)
        ax.set(xlabel="East (km)",ylabel="North (km)",title=title)
        fig.colorbar(b,ax=ax,label=units,shrink=.78)
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    panel(fig,axes[0],g["gravity_map"]*1e5,"Upward gravity","mGal")
    axes[0].add_patch(plt.Rectangle((-1,-1),2,2,fill=False,ls="--",color="black",label="Buried footprint"))
    axes[0].legend(loc="upper right",fontsize=8)
    ax=axes[1]
    ax.loglog(g["altitude"]/1000,100*g["relative_error"],label="Vertical acceleration")
    ax.loglog(g["altitude"]/1000,100*g["relative_potential_error"],label="Potential")
    ax.set(xlabel="Observation altitude (km)",ylabel="Prism vs point error (%)");ax.legend()
    fig.savefig(OUT/"gravity.png",dpi=150);plt.close(fig)
    fig,axes=plt.subplots(2,4,figsize=(13,6.2),layout="constrained")
    for ax,c in zip(axes.flat,COMP):
        panel(fig,ax,t[c]*1e9,"Tensor "+c.upper(),"E")
    panel(fig,axes.flat[6],t["trace"]*1e9,"Tensor trace residual","E")
    axes.flat[7].axis("off")
    fig.savefig(OUT/"tensor.png",dpi=150);plt.close(fig)
    fig,axes=plt.subplots(2,3,figsize=(10,6.2),layout="constrained")
    for k,c in enumerate("ENU"):
        panel(fig,axes[0,k],m["direct"][:,:,k]*1e9,"Magnetic "+c,"nT")
        panel(fig,axes[1,k],m["residual"][:,:,k]*1e9,"Poisson residual "+c,"nT")
    fig.savefig(OUT/"magnetic.png",dpi=150)


{"stage":stage,"gravity":gravity,"gradients":gradients,"magnetic":magnetic,
 "validate":validate,"render":render}[sys.argv[1]]()
