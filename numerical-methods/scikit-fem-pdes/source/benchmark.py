"""Finite element validation on synthetic elliptic and elastic problems."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
import numpy as np
from scipy.sparse.linalg import eigsh
from skfem import (Basis, ElementQuad2, ElementTriP1, ElementTriP2, ElementVector,
                   FacetBasis, Functional, LinearForm, MeshQuad, MeshTri, asm, condense, solve)
from skfem.models import laplace, mass
from skfem.models.elasticity import linear_elasticity

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
SIZES=(8,16,32,64)
TASKS=[f"poisson{n}" for n in SIZES]+["eigen","elastic"]


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def stage():
    write("manifest",dict(poisson_sizes=list(SIZES),eigen_grid=32,
                          eigen_reference=(np.pi**2*np.array([2,5,5,8,10,10])).tolist(),
                          beam=dict(length=10,height=1,young=1e4,nu=.3,tip_force=1,nx=60,ny=8)))


def square(n):
    a=np.linspace(0,1,n+1)
    return MeshTri.init_tensor(a,a)


def exact(x):
    return np.sin(np.pi*x[0])*np.sin(np.pi*x[1])


@LinearForm
def load(v,w):
    return 2*np.pi**2*exact(w.x)*v


@Functional
def l2(w):
    return (w.u-exact(w.x))**2


@Functional
def h1(w):
    x=np.pi*w.x
    grad=np.pi*np.array([np.cos(x[0])*np.sin(x[1]),np.sin(x[0])*np.cos(x[1])])
    return np.sum((w.u.grad-grad)**2,axis=0)


def poisson(name):
    n=int(name[7:])
    mesh=square(n)
    out={}
    for key,element in (("P1",ElementTriP1()),("P2",ElementTriP2())):
        basis=Basis(mesh,element,intorder=8)
        u=solve(*condense(asm(laplace,basis),asm(load,basis),D=basis.get_dofs()))
        ufield=basis.interpolate(u)
        out[key]=dict(l2=float(np.sqrt(l2.assemble(basis,u=ufield))),
                      h1_seminorm=float(np.sqrt(h1.assemble(basis,u=ufield))),dofs=int(basis.N),h=1/n)
    write(name,out)


def eigen():
    cfg=read("manifest")
    basis=Basis(square(cfg["eigen_grid"]),ElementTriP2(),intorder=6)
    a,m,_,interior=condense(asm(laplace,basis),asm(mass,basis),D=basis.get_dofs())
    w,v=eigsh(a,k=6,M=m,sigma=0.,which="LM",v0=np.random.default_rng(42).normal(size=a.shape[0]))
    order=np.argsort(w)
    w,v=w[order],v[:,order]
    u=np.zeros((basis.N,6))
    u[interior,:]=v
    t=np.linspace(0,1,81)
    xy=np.meshgrid(t,t)
    z=(basis.probes(np.array(xy).reshape(2,-1))@u).reshape(81,81,6)
    ref=np.array(cfg["eigen_reference"])
    write("eigen",dict(values=w.tolist(),reference=ref.tolist(),relative_error=(np.abs(w-ref)/ref).tolist(),
                       degeneracy=[float(abs(w[i]-w[i+1])/w[i]) for i in (1,4)]))
    np.savez_compressed(OUT/"eigen.npz",modes=z)


def elastic():
    cfg=read("manifest")["beam"]
    L,H,E,nu,P=(cfg[k] for k in ("length","height","young","nu","tip_force"))
    mu=E/(2*(1+nu))
    lam=E*nu/(1-nu**2)
    mesh=MeshQuad.init_tensor(np.linspace(0,L,cfg["nx"]+1),np.linspace(0,H,cfg["ny"]+1))
    elem=ElementVector(ElementQuad2())
    basis=Basis(mesh,elem,intorder=5)
    right=mesh.facets_satisfying(lambda x:np.isclose(x[0],L))
    clamp=basis.get_dofs(lambda x:np.isclose(x[0],0.)).all()
    @LinearForm
    def traction(v,w):
        return -(P/H)*v[1]
    A=asm(linear_elasticity(lam,mu),basis)
    rhs=asm(traction,FacetBasis(mesh,elem,facets=right,intorder=5))
    u=solve(*condense(A,rhs,D=clamp))
    nodal=u[basis.nodal_dofs]
    mask=np.isclose(mesh.p[1],H/2)
    x=mesh.p[0,mask]
    order=np.argsort(x)
    x,uy=x[order],nodal[1,mask][order]
    I=H**3/12
    prediction=-(P*x*x*(3*L-x)/(6*E*I)+P*x/((5/6)*mu*H))
    grad=basis.interpolate(u).grad
    sx=(lam+2*mu)*grad[0,0]+lam*grad[1,1]
    sy=lam*grad[0,0]+(lam+2*mu)*grad[1,1]
    shear=mu*(grad[0,1]+grad[1,0])
    vm=np.sqrt(sx*sx+sy*sy-sx*sy+3*shear*shear).mean(axis=-1)
    write("elastic",dict(tip=float(uy[-1]),timoshenko=float(prediction[-1]),
                         relative_error=float(abs(uy[-1]/prediction[-1]-1)),clamp=float(np.max(np.abs(u[clamp]))),
                         energy=float(.5*u@(A@u)),max_element_mean_von_mises=float(vm.max())))
    np.savez_compressed(OUT/"elastic.npz",x=x,uy=uy,reference=prediction,
                        polygons=(mesh.p+5*nodal).T[mesh.t.T],stress=vm)


def table(name,fields,rows):
    with (OUT/f"{name}.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(fields)
        w.writerows(rows)


def report():
    rows={k:read(k) for k in TASKS}
    h=np.array([1/n for n in SIZES])
    slopes={}
    checks={}
    for j,(key,limit,tol) in enumerate((("P1",5e-4,2),("P2",5e-6,3))):
        errors=[rows[f"poisson{n}"][key]["l2"] for n in SIZES]
        slope=float(np.polyfit(np.log(h),np.log(errors),1)[0])
        slopes[key]=slope
        checks[f"{key}_slope"]=abs(slope-tol)<=.1
        checks[f"{key}_finest"]=errors[-1]<=limit
        checks[f"{key}_monotonic"]=bool(np.all(np.diff(errors)<0))
    e,b=rows["eigen"],rows["elastic"]
    checks.update(eigen_accuracy=max(e["relative_error"])<=.001,
                  eigen_degeneracy=max(e["degeneracy"])<=1e-4,tip=b["relative_error"]<=.03,
                  clamp=b["clamp"]<=1e-14,energy=b["energy"]>0)
    write("results",dict(slopes=slopes,**rows))
    write("validation",checks)
    table("convergence",["element","axis_spacing","dofs","l2_error","h1_seminorm_error"],
          ((k,r["h"],r["dofs"],r["l2"],r["h1_seminorm"]) for n in SIZES for k,r in rows[f"poisson{n}"].items()))


def render():
    r=read("results")
    h=np.array([1/n for n in SIZES])
    fig,ax=plt.subplots(figsize=(6,4),layout="constrained")
    for k,p in (("P1",2),("P2",3)):
        e=[r[f"poisson{n}"][k]["l2"] for n in SIZES]
        ax.loglog(h,e,"o-",label=f"{k} (slope {r['slopes'][k]:.2f})")
        ax.loglog(h,e[0]*(h/h[0])**p,"--",label=f"Order {p}")
    ax.set(xlabel="Mesh axis spacing",ylabel="L2 error")
    ax.legend()
    fig.savefig(OUT/"poisson.png",dpi=150)
    plt.close(fig)
    with np.load(OUT/"eigen.npz") as d:
        fig,axes=plt.subplots(2,3,figsize=(9,6),layout="constrained")
        for i,ax in enumerate(axes.ravel()):
            z=d["modes"][...,i]
            ax.imshow(z,origin="lower",extent=[0,1,0,1],cmap="coolwarm",vmin=-np.max(abs(z)),vmax=np.max(abs(z)))
            ax.set(title=f"Mode {i+1} · {r['eigen']['values'][i]:.3f} (exact {r['eigen']['reference'][i]:.3f})",
                   xticks=[],yticks=[])
        fig.savefig(OUT/"eigen.png",dpi=150)
        plt.close(fig)
    with np.load(OUT/"elastic.npz") as d:
        fig,axes=plt.subplots(2,1,figsize=(9,6),layout="constrained")
        collection=PolyCollection(d["polygons"],array=d["stress"],cmap="inferno",edgecolors="none")
        axes[0].add_collection(collection)
        axes[0].autoscale()
        axes[0].set(aspect="equal",title="Deformed shape (5× displacement)")
        fig.colorbar(collection,ax=axes[0],label="Element mean von Mises stress")
        axes[1].plot(d["x"],d["uy"],label="Finite element")
        axes[1].plot(d["x"],d["reference"],"--",label="Timoshenko")
        axes[1].set(xlabel="Distance from clamp",ylabel="Centerline displacement")
        axes[1].legend()
        fig.savefig(OUT/"elastic.png",dpi=150)
        plt.close(fig)


if __name__=="__main__":
    key=sys.argv[1]
    if key.startswith("poisson"):
        poisson(key)
    else:
        {f.__name__:f for f in (stage,eigen,elastic,report,render)}[key]()
