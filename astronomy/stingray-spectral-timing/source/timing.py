"""Synthetic two-band X-ray timing with Stingray."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import curve_fit
from stingray import AveragedCrossspectrum, AveragedPowerspectrum, Lightcurve

out=Path("outputs")
out.mkdir(exist_ok=True)
dt=1/16
duration=1024
segment=32
true_lag=.05


def save(n,d):
    (out/f"{n}.json").write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")


def fig(f,n):
    f.savefig(out/f"{n}.png",dpi=145)
    plt.close(f)


def stage():
    rng=np.random.default_rng(2026)
    t=(np.arange(int(duration/dt))+.5)*dt
    f=np.fft.rfftfreq(t.size,dt)
    def draw(psd,lag=0):
        sp=(rng.normal(size=f.size)+1j*rng.normal(size=f.size))*np.sqrt(psd)
        sp[0]=0
        norm=np.std(np.fft.irfft(sp,n=t.size))
        return [np.fft.irfft(sp*np.exp(-2j*np.pi*f*q),n=t.size)/norm for q in (0,lag)]
    qpo_s,qpo_h=draw(1/(1+((f-1.5)/.1)**2),true_lag)
    red,red_h=draw(1/(1+(f/.18)**2))
    soft=rng.poisson(140*np.maximum(.01,1+.16*qpo_s+.025*red))
    hard=rng.poisson(110*np.maximum(.01,1+.16*qpo_h+.025*red_h))
    np.savez_compressed(out/"input.npz",t=t,soft=soft,hard=hard)
    save("manifest",dict(seed=2026,synthetic=True,dt=dt,duration=duration,segment=segment,
                         centroid_hz=1.5,fwhm_hz=.2,hard_lag_seconds=true_lag))
    p,axes=plt.subplots(2,1,sharex=True,figsize=(9,4),layout="constrained")
    pick=(t>10)&(t<18)
    for ax,x,name in zip(axes,[soft,hard],["Soft band","Hard band"]):
        ax.step(t[pick],x[pick],where="mid",lw=.9);ax.set_ylabel("Counts/bin");ax.set_title(name)
    axes[-1].set_xlabel("Time (s)")
    fig(p,"inputs")


def curves(d):
    return [Lightcurve(d["t"],d[key],dt=dt,skip_checks=True) for key in ("soft","hard")]


def power(d):
    soft,hard=curves(d)
    ps=[AveragedPowerspectrum(x,segment_size=segment,norm="leahy",silent=True) for x in (soft,hard)]
    f=ps[0].freq
    mask=(f>=4)&(f<=7.5)
    save("noise",dict(soft_high_mean=float(np.mean(ps[0].power[mask])),
                      hard_high_mean=float(np.mean(ps[1].power[mask])),segments=int(ps[0].m)))
    np.savetxt(out/"power.csv",np.c_[f,ps[0].power,ps[1].power],delimiter=",",header="frequency_hz,soft_leahy,hard_leahy",comments="")
    p,ax=plt.subplots(figsize=(8,4),layout="constrained")
    for x,name in zip(ps,("Soft","Hard")):
        ax.plot(f,x.power,label=name,lw=.8)
    ax.axhline(2,ls=":",color="black",label="Poisson expectation")
    ax.axvspan(4,7.5,alpha=.12,color="gray")
    ax.set(xlabel="Frequency (Hz)",ylabel="Leahy power",yscale="log",title="Segment-averaged power");ax.legend()
    fig(p,"power")


def qpo(d):
    soft,_=curves(d)
    ps=AveragedPowerspectrum(soft,segment_size=segment,norm="leahy",silent=True)
    mask=(ps.freq>=.45)&(ps.freq<=3.9)
    f,p=ps.freq[mask],ps.power[mask]
    def lorentz(f,white,red,amp,center,width):
        return white+red/(1+(f/.18)**2)+amp/(1+4*((f-center)/width)**2)
    par,cov=curve_fit(lorentz,f,p,p0=[2,3,float(np.max(p)-2),1.5,.2],
        bounds=([.1,0,0,1.,.04],[10,1000,1e4,2.,1.]),sigma=np.maximum(p/np.sqrt(ps.m),.2),absolute_sigma=True)
    uncertainty=np.sqrt(np.diag(cov))
    save("qpo",dict(centroid_hz=float(par[3]),fwhm_hz=float(par[4]),amplitude=float(par[2]),
                    centroid_uncertainty_hz=float(uncertainty[3]),width_uncertainty_hz=float(uncertainty[4])))
    g,ax=plt.subplots(figsize=(8,4),layout="constrained")
    ax.plot(f,p,".",label="Soft band")
    ax.plot(f,lorentz(f,*par),label="Continuum + Lorentzian")
    ax.axvline(1.5,c=".4",ls=":",label="Injected centroid")
    ax.set(xlabel="Frequency (Hz)",ylabel="Leahy power",title="QPO fit");ax.legend()
    fig(g,"qpo")


def cross(d):
    soft,hard=curves(d)
    # Stingray forms conj(FFT(first)) * FFT(second). Hard first yields positive hard lag.
    x=AveragedCrossspectrum(hard,soft,segment_size=segment,norm="none",silent=True)
    lag,err=x.time_lag()
    raw,_=x.raw_coherence()
    intrinsic,_=x.intrinsic_coherence()
    f=x.freq
    band=(f>=1.2)&(f<=1.8)
    weights=abs(x.power[band])
    value=float(np.average(lag[band],weights=weights))
    save("cross",dict(hard_lag_seconds=value,raw_coherence_min=float(np.min(raw)),
         raw_coherence_max=float(np.max(raw)),qpo_band_raw_coherence=float(np.average(raw[band],weights=weights)),
         finite_intrinsic_bins=int(np.count_nonzero(np.isfinite(intrinsic)))))
    np.savetxt(out/"cross.csv",np.c_[f,lag,err,raw,intrinsic],delimiter=",",
        header="frequency_hz,hard_lag_s,lag_error_s,raw_coherence,intrinsic_coherence",comments="")
    p,axes=plt.subplots(2,1,figsize=(8,5),sharex=True,layout="constrained")
    axes[0].plot(f,lag,lw=.8);axes[0].axhline(true_lag,c=".5",ls=":")
    axes[0].set(ylabel="Hard delay (s)",ylim=(-.2,.2),title="Cross-spectrum: hard band lags soft band")
    axes[1].plot(f,raw,label="Raw coherence");axes[1].plot(f,intrinsic,alpha=.55,label="Intrinsic estimate")
    axes[1].set(ylabel="Coherence",xlabel="Frequency (Hz)",ylim=(-.04,1.1));axes[1].legend()
    for ax in axes:ax.axvspan(1.2,1.8,alpha=.12,color="orange");ax.set_xlim(.4,4)
    fig(p,"cross")


def report():
    d={n:json.loads((out/f"{n}.json").read_text()) for n in ("noise","qpo","cross")}
    n,q,c=d.values()
    save("results",d)
    save("validation",dict(centroid=abs(q["centroid_hz"]-1.5)<=.15 and q["amplitude"]>0,
         white_noise=all(abs(n[k]-2)<=.25 for k in ("soft_high_mean","hard_high_mean")),
         hard_lag=c["hard_lag_seconds"]>0 and abs(c["hard_lag_seconds"]-true_lag)<=.02,
         raw_coherence_bounds=0<=c["raw_coherence_min"]<=c["raw_coherence_max"]<=1))


mode=sys.argv[1]
if mode=="stage":stage()
elif mode=="report":report()
else:
    with np.load(out/"input.npz") as data:
        {"power":power,"qpo":qpo,"cross":cross}[mode](data)
