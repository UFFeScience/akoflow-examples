"""Synthetic scattering matrix decomposition using Molass numerical components."""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import exponnorm
from molass.SEC.Models.Simple import egh
from molass.Baseline.IntegralBaseline import compute_integral_baseline
from molass.Baseline.LpmBaseline import compute_lpm_baseline
from molass.Guinier.SimpleFallback import compute_rg

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
MODES=("linear","integral","lpm")

def artifact(name):
    local=OUT/name
    if local.exists():
        return local
    found=sorted(Path("inputs").rglob(name))
    if len(found)!=1:
        raise ValueError(f"Expected one {name}: {found}")
    return found[0]

def dump(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")

def load(name):
    with np.load(artifact(name)) as z:
        return dict(z)

def generate():
    rng=np.random.default_rng(42)
    t=np.arange(120,dtype=float)
    q=np.linspace(.008,.20,150)
    rg=np.array([18.,30.])
    peaks=np.column_stack([exponnorm.pdf(t,k,loc=mu,scale=sig)
                          for k,mu,sig in ((.30,39,7),(.35,59,8))])
    peaks/=peaks.max(axis=0)
    spectra=np.array([1.,.78])[:,None]*np.exp(-rg[:,None]**2*q[None,:]**2/3)
    bg=(.12+.015*t[:,None]/t.max())*(1+.2*np.cos(10*q[None,:]))
    measured=peaks@spectra + bg + rng.normal(0,.0006,(len(t),len(q)))
    np.savez_compressed(OUT/"elution.npz",t=t,q=q,signal=measured,truth_peaks=peaks,
                        truth_spectra=spectra,truth_rg=rg,truth_centers=np.argmax(peaks,axis=0),
                        null=np.broadcast_to(bg[0],measured.shape))

def background(t,y,mode):
    if mode=="linear":
        edge=np.r_[0:10,len(t)-10:len(t)]
        a=np.column_stack((np.ones_like(t),t))
        return a @ np.linalg.lstsq(a[edge],y[edge],rcond=None)[0]
    f=compute_integral_baseline if mode=="integral" else compute_lpm_baseline
    return np.column_stack([f(t,v) for v in y.T])

def fit(t,y,k,mode):
    clean=y-background(t,y,mode)
    # Fit elution shape by variable projection, solving each q-bin's amplitude.
    target=clean[:,::6]
    def parts(p):
        return np.column_stack([egh(t,1.,mu,sigma,tau) for mu,sigma,tau in p.reshape(k,3)])
    def residual(p):
        c=parts(p)
        return (c@np.linalg.lstsq(c,target,rcond=None)[0]-target).ravel()
    if float(np.max(np.abs(clean)))<1e-12:
        return clean,np.zeros((len(t),0)),np.zeros((0,y.shape[1])),[],0.
    seeds={1:[[50]],2:[[34,67],[41,61],[28,55]],3:[[31,51,68],[36,58,77]]}
    bounds=(np.tile([8,3,-4],k),np.tile([111,24,12],k))
    all_fits=[least_squares(residual,np.c_[centers,np.full(k,8),np.full(k,2)].ravel(),
                            bounds=bounds,max_nfev=65) for centers in seeds[k]]
    best=min(all_fits,key=lambda f:f.cost)
    pars=best.x.reshape(k,3)
    pars=pars[np.argsort(pars[:,0])]
    c=parts(pars.ravel())
    spectra=np.linalg.lstsq(c,clean,rcond=None)[0]
    err=float(np.sqrt(np.mean((c@spectra-clean)**2)))
    return clean,c,spectra,pars[:,0].tolist(),err

def estimate(q,spectrum):
    mask=(q<=.032)&(spectrum>0)
    if np.count_nonzero(mask)<5:
        return None
    rg=float(compute_rg(q[mask]**2,np.log(spectrum[mask]),np.ones(mask.sum())))
    return rg if np.isfinite(rg) else None

if __name__=="__main__":
    stage=sys.argv[1]
    if stage=="prepare":
        generate()
    else:
        data=load("elution.npz")
        t,q,y=[data[k] for k in ("t","q","signal")]
        if stage=="baseline":
            clean,c,s,centers,error=fit(t,y,2,"linear")
            np.savez_compressed(OUT/"decomposition.npz",corrected=clean,components=c,spectra=s)
            dump("baseline.json",dict(centers=centers,rg=[estimate(q,v) for v in s],
                                     residual_rms=error,finite=bool(np.isfinite(s).all()),
                                     low_q_nonnegative=bool((s[:,q<=.032]>=0).all())))
        elif stage=="sweep":
            with (OUT/"sweep.csv").open("w",newline="") as f:
                w=csv.writer(f)
                w.writerow(["mode","components","residual_rms"])
                for mode in MODES:
                    for k in (1,2,3):
                        w.writerow([mode,k,fit(t,y,k,mode)[-1]])
        elif stage=="null":
            clean,c,s,_,rms=fit(t,data["null"],2,"linear")
            dump("null.json",dict(peaks=c.shape[1],max_signal=float(abs(clean).max()),
                                 integrated_residual=float(np.abs(clean).sum()),residual_rms=rms))
        elif stage in ("report","render"):
            baseline=json.loads(artifact("baseline.json").read_text())
            null=json.loads(artifact("null.json").read_text())
            with artifact("sweep.csv").open() as f:
                sweep=list(csv.DictReader(f))
            errors={(r["mode"],int(r["components"])):float(r["residual_rms"]) for r in sweep}
            if stage=="report":
                peak_error=float(max(abs(np.asarray(baseline["centers"])-data["truth_centers"])))
                rg_error=(float(max(abs(np.asarray(baseline["rg"])/data["truth_rg"]-1)))
                          if None not in baseline["rg"] else None)
                checks=dict(peak_centers=peak_error<=2,radius=rg_error is not None and rg_error<=.05,
                            finite_positive=baseline["finite"] and baseline["low_q_nonnegative"],
                            two_improves_one=errors["linear",2]<errors["linear",1],
                            all_nine_finite=len(errors)==9 and bool(np.isfinite(list(errors.values())).all()),
                            flat_null=null["peaks"]==0 and null["max_signal"]<.05
                            and null["integrated_residual"]<1e-8)
                dump("validation.json",dict(checks=checks,peak_error_frames=peak_error,
                     rg_relative_error=rg_error,baseline=baseline,null=null,truth_rg=data["truth_rg"].tolist(),
                     truth_centers=data["truth_centers"].tolist(),one_component_rms=errors["linear",1]))
            else:
                import matplotlib.pyplot as plt
                z=load("decomposition.npz")
                fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
                image=ax.imshow(y.T,origin="lower",aspect="auto",extent=[t[0],t[-1],q[0],q[-1]],cmap="magma")
                fig.colorbar(image,ax=ax,label="Synthetic intensity")
                ax.set(title="Synthetic input • overlapping elution peaks",xlabel="Frame",ylabel="q (Å⁻¹)")
                fig.savefig(OUT/"input.png",dpi=150)
                plt.close(fig)
                fig,ax=plt.subplots(1,2,figsize=(10,4),layout="constrained")
                for i,color in enumerate(("#166a8f","#cb5732")):
                    ax[0].plot(t,data["truth_peaks"][:,i],color=color,ls=":",label=f"Truth {i+1}")
                    ax[0].plot(t,z["components"][:,i],color=color,label=f"Fit {i+1}")
                    ax[1].semilogy(q,np.maximum(z["spectra"][i],1e-6),color=color,label=f"Fit {i+1}")
                    ax[1].semilogy(q,data["truth_spectra"][i],color=color,ls=":")
                ax[0].set(title="Recovered chromatogram",xlabel="Frame",ylabel="Normalized peak")
                ax[0].legend()
                ax[1].set(title="Recovered scattering spectra",xlabel="q (Å⁻¹)",ylabel="Intensity")
                fig.savefig(OUT/"decomposition.png",dpi=150)
                plt.close(fig)
                fig,ax=plt.subplots(figsize=(7,4),layout="constrained")
                for mode in MODES:
                    ax.semilogy([1,2,3],[errors[mode,k] for k in (1,2,3)],"o-",label=mode)
                ax.set(title="Model sensitivity • residual error",xlabel="Component count",ylabel="RMS residual",xticks=[1,2,3])
                ax.legend()
                fig.savefig(OUT/"sweep.png",dpi=150)
                plt.close(fig)
        else:
            raise ValueError(stage)
