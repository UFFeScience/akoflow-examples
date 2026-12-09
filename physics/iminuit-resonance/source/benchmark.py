"""Reproducible Gaussian-resonance fits and likelihood profiles."""
import csv
import json
from pathlib import Path
import sys

from iminuit import Minuit
from iminuit.cost import ExtendedBinnedNLL, ExtendedUnbinnedNLL, LeastSquares
import matplotlib.pyplot as plt
import numpy as np
from scipy.special import ndtr, ndtri

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
LO,HI=70.,120.
MU=91.19
START=dict(mu=91.,sigma=2.6,ns=750.,rate=.035,nb=4250.)
TASKS=("unbinned","binned","joint")


def write(name,v):
    (OUT/f"{name}.json").write_text(json.dumps(v,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def sample(rng,sigma,ns,nb,rate=.04):
    a,b=ndtr((np.array([LO,HI])-MU)/sigma)
    sig=MU+sigma*ndtri(rng.uniform(a,b,ns))
    bg=LO-np.log1p(-rng.uniform(size=nb)*(-np.expm1(-rate*(HI-LO))))/rate
    return rng.permutation(np.r_[sig,bg])


def stage():
    rng=np.random.default_rng(42)
    np.savez_compressed(OUT/"events.npz",main=sample(rng,2.5,800,4200),
                        high=sample(rng,2,600,2000),low=sample(rng,4,550,2200))
    write("manifest",dict(seed=42,range_gev=[LO,HI],mu=MU,width=2.5,signal=800,background=4200,
                          rate=.04,bins=[25,50,100],channel_widths=[2.,4.]))


def pdf(x,mu,sigma,ns,rate,nb):
    a,b=ndtr((np.array([LO,HI])-mu)/sigma)
    s=np.exp(-.5*((x-mu)/sigma)**2)/(np.sqrt(2*np.pi)*sigma*(b-a))
    g=rate*np.exp(-rate*(x-LO))/(-np.expm1(-rate*(HI-LO)))
    return ns+nb,ns*s+nb*g


def cdf(x,mu,sigma,ns,rate,nb):
    a,b=ndtr((np.array([LO,HI])-mu)/sigma)
    s=(ndtr((x-mu)/sigma)-a)/(b-a)
    g=np.expm1(-rate*(x-LO))/np.expm1(-rate*(HI-LO))
    return ns*s+nb*g


def fit(cost,start):
    m=Minuit(cost,**start)
    for name in m.parameters:
        bounds={"mu":(85,98),"sigma":(.5,8),"ns":(1,1e5),"rate":(.001,.3),"nb":(1,1e5)}
        m.limits[name]=bounds[name.rstrip("12")]
    m.migrad()
    m.hesse()
    return m


def summary(m):
    cov=np.asarray(m.covariance)
    return dict(values=m.values.to_dict(),errors=m.errors.to_dict(),valid=bool(m.valid),
                accurate=bool(m.accurate),cov_min_eigenvalue=float(np.linalg.eigvalsh(cov)[0]),
                fval=float(m.fval),nfcn=int(m.nfcn))


def unbinned():
    with np.load(OUT/"events.npz") as d:
        x=d["main"]
    m=fit(ExtendedUnbinnedNLL(x,pdf),START)
    m.minos("mu","ns")
    rec=summary(m)
    rec["minos"]={k:dict(low=m.merrors[k].lower,high=m.merrors[k].upper,
                        valid=bool(m.merrors[k].is_valid)) for k in ("mu","ns")}
    contour1=m.mncontour("mu","ns",cl=.683,size=40)
    contour2=m.mncontour("mu","ns",cl=.954,size=40)
    np.savez_compressed(OUT/"contour.npz",inner=contour1,outer=contour2)
    write("unbinned",rec)


def binned():
    with np.load(OUT/"events.npz") as d:
        x=d["main"]
    out={}
    for n in (25,50,100):
        counts,edges=np.histogram(x,bins=n,range=(LO,HI))
        c=ExtendedBinnedNLL(counts,edges,cdf)
        ml=fit(c,START)
        def model(index,mu,sigma,ns,rate,nb):
            return np.diff(cdf(edges,mu,sigma,ns,rate,nb))[np.asarray(index,dtype=int)]
        ls=fit(LeastSquares(np.arange(n),counts,np.sqrt(np.maximum(1,counts)),model),START)
        expected=np.diff(cdf(edges,*ml.values))
        out[str(n)]=dict(mle=summary(ml),least_squares=summary(ls),
                         pearson_reduced=float(np.sum((counts-expected)**2/expected)/(n-len(ml.parameters))),
                         least_squares_reduced=float(ls.fval/(n-len(ls.parameters))))
        if n==100:
            np.savez(OUT/"spectrum.npz",counts=counts,edges=edges)
    write("binned",out)


def joint():
    with np.load(OUT/"events.npz") as d:
        high,low=d["high"],d["low"]
    costs=[]
    models=[]
    for values,width,sig,bg in ((high,2.,600,2000),(low,4.,550,2200)):
        y,e=np.histogram(values,bins=70,range=(LO,HI))
        c=ExtendedBinnedNLL(y,e,cdf)
        costs.append(c)
        models.append(fit(c,dict(START,sigma=width,ns=sig,nb=bg)))
    def simultaneous(mu,sigma1,ns1,rate1,nb1,sigma2,ns2,rate2,nb2):
        return costs[0](mu,sigma1,ns1,rate1,nb1)+costs[1](mu,sigma2,ns2,rate2,nb2)
    simultaneous.errordef=1.
    start={"mu":91.}
    for i,m in enumerate(models,1):
        start.update({f"{k}{i}":m.values[k] for k in ("sigma","ns","rate","nb")})
    m=fit(simultaneous,start)
    profiles={}
    out={}
    for k,z in zip(("high","low","joint"),[*models,m]):
        x,y,valid=z.mnprofile("mu",size=50,bound=(90.2,92.2),subtract_min=True)
        profiles[k]=np.stack([x,y,valid])
        out[k]=dict(summary(z),profile_valid=bool(np.all(valid)))
    np.savez(OUT/"profiles.npz",**profiles)
    write("joint",out)


def report():
    r={k:read(k) for k in TASKS}
    a,b,c=(r[k] for k in TASKS)
    all_fits=[a,*c.values(),*(row[k] for row in b.values() for k in ("mle","least_squares"))]
    joint=c["joint"]
    best=b["100"]
    val=a["values"]
    err=joint["errors"]["mu"]
    checks=dict(fit_quality=all(x["valid"] and x["accurate"] and x["cov_min_eigenvalue"]>0 for x in all_fits),
                minos=all(z["valid"] for z in a["minos"].values()),
                unbinned_mu=abs(val["mu"]-MU)<=.30,unbinned_width=abs(val["sigma"]-2.5)<=.30,
                unbinned_yield=abs(val["ns"]-800)<=100,
                binned_mu=abs(best["mle"]["values"]["mu"]-val["mu"])<=.05,
                binned_chi2=.6<=best["pearson_reduced"]<=1.5,
                joint_precision=err<min(c["high"]["errors"]["mu"],c["low"]["errors"]["mu"]),
                joint_mass=abs(joint["values"]["mu"]-MU)<=3*err)
    write("results",r)
    write("validation",checks)
    with (OUT/"metrics.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["check","passed"])
        w.writerows(checks.items())


def render():
    a,b,c=(read("results")[k] for k in TASKS)
    with np.load(OUT/"spectrum.npz") as d:
        counts,edges=d["counts"],d["edges"]
    widths=np.diff(edges)
    mid=(edges[:-1]+edges[1:])/2
    expected=np.diff(cdf(edges,**a["values"]))
    binned=np.diff(cdf(edges,**b["100"]["mle"]["values"]))
    bg=np.diff(cdf(edges,**dict(a["values"],ns=0.)))
    fig,axes=plt.subplots(2,1,figsize=(8,6),layout="constrained",sharex=True,height_ratios=[3,1])
    axes[0].errorbar(mid,counts,yerr=np.sqrt(counts),fmt=".",ms=3,label="Synthetic counts")
    for y,label,style in ((expected,"Unbinned MLE","-"),(binned,"Binned MLE","--"),(bg,"Background",":"),(expected-bg,"Signal",":")):
        axes[0].stairs(y,edges,label=label,linestyle=style)
    axes[0].set_ylabel(f"Events per {widths[0]:g} GeV")
    axes[0].legend(ncol=2)
    axes[1].plot(mid,(counts-expected)/np.sqrt(expected),".")
    axes[1].axhline(0,color="gray",ls=":")
    axes[1].set(xlabel="Invariant mass (GeV)",ylabel="Pearson pull")
    fig.savefig(OUT/"spectrum.png",dpi=150)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,4),layout="constrained")
    with np.load(OUT/"contour.npz") as d:
        for k,cl in (("inner","68.3%"),("outer","95.4%")):
            ax.plot(*d[k].T,label=cl)
    ax.scatter(MU,800,label="Generating value",marker="x")
    ax.scatter(a["values"]["mu"],a["values"]["ns"],label="Maximum likelihood")
    ax.set(xlabel="Resonance mass (GeV)",ylabel="Signal yield")
    ax.legend()
    fig.savefig(OUT/"contours.png",dpi=150)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4),layout="constrained")
    with np.load(OUT/"profiles.npz") as d:
        for k in ("high","low","joint"):
            x,y,ok=d[k]
            ax.plot(x,np.where(ok,y,np.nan),label=k.capitalize())
    ax.axvline(MU,color="gray",ls=":",label="Generating value")
    ax.axhline(1,color="gray",ls="--")
    ax.set(xlabel="Shared mass (GeV)",ylabel="Profile −2Δ log likelihood",ylim=(0,15))
    ax.legend()
    fig.savefig(OUT/"profile.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    {f.__name__:f for f in (stage,unbinned,binned,joint,report,render)}[sys.argv[1]]()
