"""Measure optical line recovery, matched-support rebinning and null controls."""
import csv
import json
from pathlib import Path
import sys
from astropy import units as u
from astropy.modeling.models import Chebyshev1D
import matplotlib.pyplot as plt
import numpy as np
from specutils import Spectrum,SpectralRegion
from specutils.analysis import centroid,equivalent_width,gaussian_fwhm,line_flux
from specutils.fitting import fit_generic_continuum
from specutils.manipulation import FluxConservingResampler,LinearInterpolatedResampler,gaussian_smooth

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
W=np.arange(4000.,7001.)
CENTRES=(4861.33,5006.84,6562.80)
AMPLITUDES=(1.7,3.,4.)
LABELS=("Hβ","[O III]","Hα")
SIGMA=3.
NOISE=.04
UNIT=u.Unit(1e-16*u.erg/(u.cm**2*u.s*u.AA))

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def line(x,c,a):
    return a*np.exp(-.5*((x-c)/SIGMA)**2)

def background(x):
    q=(x-5500)/1500
    return 1+.14*q+.12*q*q

def stage():
    rng=np.random.default_rng(42)
    base=background(W)
    signal=sum(line(W,c,a) for c,a in zip(CENTRES,AMPLITUDES))
    noise=rng.normal(0,NOISE,len(W))
    np.savez_compressed(OUT/"spectra.npz",axis=W,observed=base+signal+noise,
        null=base+noise,base=base,clean=base+signal)
    save("manifest",dict(seed=42,centres=CENTRES,amplitudes=AMPLITUDES,
        sigma_A=SIGMA,noise_sigma=NOISE,flux_density_unit=str(UNIT)))

def sp(y,x=W,unit=UNIT):
    return Spectrum(spectral_axis=x*u.AA,flux=y*unit)

def region(c,half=16):
    return SpectralRegion((c-half)*u.AA,(c+half)*u.AA)

def continuum(y):
    fit=fit_generic_continuum(sp(y),median_window=3,
        model=Chebyshev1D(2,domain=[4000,7000]),exclude_regions=[region(c,24) for c in CENTRES])
    return fit(W*u.AA).to_value(UNIT)

def measure(y,cont):
    sub=sp(y-cont)
    norm=sp(y/cont,unit=u.dimensionless_unscaled)
    out=[]
    for k,c,a in zip(LABELS,CENTRES,AMPLITUDES):
        r=region(c)
        w=np.linspace(c-30,c+30,1601)
        ref_ew=-float(np.trapezoid(line(w,c,a)/background(w),w))
        flux=float(line_flux(sub,regions=r).to_value(UNIT*u.AA))
        cen=float(centroid(sub,regions=r).to_value(u.AA))
        ew=float(equivalent_width(norm,regions=r).to_value(u.AA))
        width=float(gaussian_fwhm(sub,regions=r).to_value(u.AA))
        ref_flux=float(a*SIGMA*np.sqrt(2*np.pi))
        out.append(dict(line=k,centroid_A=cen,centroid_error_A=abs(cen-c),flux=flux,flux_ref=ref_flux,
            flux_relative_error=abs(flux/ref_flux-1),ew_A=ew,ew_ref_A=ref_ew,
            ew_relative_error=abs(ew/ref_ew-1),fwhm_A=width))
    return out

def recovery():
    with np.load(OUT/"spectra.npz") as d:
        y=d["observed"]; c=continuum(y)
        np.savez_compressed(OUT/"recovery.npz",continuum=c)
        save("recovery",dict(lines=measure(y,c),continuum_rmse=float(np.sqrt(np.mean((c-d["base"])**2)))))

def resampling():
    with np.load(OUT/"spectra.npz") as d:y=d["observed"]
    ref=float(y.sum()-.5*(y[0]+y[-1]))
    out=[]; arr={}
    for step in (2.,.5):
        grid=np.arange(4000+step/2,7000,step)
        for cls in (FluxConservingResampler,LinearInterpolatedResampler):
            f=cls()(sp(y),grid*u.AA).flux.to_value(UNIT)
            total=float(np.sum(f)*step)
            k=f"{cls.__name__}-{step}"
            arr[k]=f
            out.append(dict(method=cls.__name__,spacing_A=step,total=total,reference=ref,
                relative_error=abs(total/ref-1)))
        arr[f"x-{step}"]=grid
    smooth=gaussian_smooth(sp(y),2).flux.to_value(UNIT)
    core_slice=slice(20,-20)
    np.savez_compressed(OUT/"resampling.npz",smooth=smooth,**arr)
    save("resampling",dict(rows=out,smooth_interior_relative_error=float(abs(smooth[core_slice].sum()/y[core_slice].sum()-1))))

def controls():
    with np.load(OUT/"spectra.npz") as d:
        y=d["observed"];n=d["null"]
    null=sp(n-continuum(n))
    rows=[]
    for k,c in zip(LABELS,CENTRES):
        count=np.count_nonzero(abs(W-c)<=16)
        f=float(line_flux(null,regions=region(c)).to_value(UNIT*u.AA))
        rows.append(dict(line=k,flux=f,noise_sigma=NOISE*np.sqrt(int(count)),z=float(f/(NOISE*np.sqrt(int(count))))))
    a,b=(measure(v,continuum(v)) for v in (y,2*y))
    scale=dict(flux_ratio=max(abs(q["flux"]/p["flux"]-2) for p,q in zip(a,b)),
        centroid_relative=max(abs(q["centroid_A"]/p["centroid_A"]-1) for p,q in zip(a,b)),
        ew_relative=max(abs(q["ew_A"]/p["ew_A"]-1) for p,q in zip(a,b)))
    save("controls",dict(null=rows,scaling=scale))

def report():
    a,b,c=map(read,("recovery","resampling","controls"))
    d=b["rows"]
    checks=dict(centroids=all(x["centroid_error_A"]<=.25 for x in a["lines"]),
        flux_and_ew=all(max(x["flux_relative_error"],x["ew_relative_error"])<=.05 for x in a["lines"]),
        rebin_conservation=all(d[i]["relative_error"]<=.005 and d[i]["relative_error"]<=d[i+1]["relative_error"]+1e-12 for i in (0,2)),
        null=all(abs(x["z"])<=3 for x in c["null"]),
        scaling=max(c["scaling"].values())<=1e-6)
    save("validation",dict(checks=checks,recovery=a,resampling=b,controls=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(a["lines"][0]));w.writeheader();w.writerows(a["lines"])

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    with np.load(OUT/"spectra.npz") as d,np.load(OUT/"recovery.npz") as r:
        y=d["observed"];c=r["continuum"];n=d["null"]
    fig,ax=plt.subplots(figsize=(10,4),layout="constrained")
    ax.plot(W,n,alpha=.55,lw=.6,label="Continuum-only control")
    ax.plot(W,y,lw=.65,label="Injected noisy spectrum");ax.plot(W,c,ls="--",label="Estimated continuum")
    ax.set(xlabel="Wavelength (Å)",ylabel="Flux density (scaled cgs)");ax.legend();finish(fig,"spectrum")
    fig,axs=plt.subplots(1,3,figsize=(11,4),layout="constrained")
    for ax,k,x,a in zip(axs,LABELS,CENTRES,AMPLITUDES):
        m=abs(W-x)<20
        ax.step(W[m],(y-c)[m],where="mid",label="Continuum-subtracted")
        ax.plot(W[m],line(W[m],x,a),ls="--",label="Injected profile")
        ax.set(title=k,xlabel="Wavelength (Å)")
    axs[0].set_ylabel("Flux density (scaled cgs)");axs[-1].legend();finish(fig,"lines")
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    with np.load(OUT/"resampling.npz") as r:
        m=abs(W-CENTRES[2])<18
        axs[0].plot(W[m],y[m],label="Original")
        for cls in ("FluxConservingResampler","LinearInterpolatedResampler"):
            h=r["x-2.0"];q=abs(h-CENTRES[2])<18
            axs[0].step(h[q],r[f"{cls}-2.0"][q],where="mid",label=cls.replace("Resampler",""))
    axs[0].set(xlabel="Wavelength (Å)",ylabel="Flux density (scaled cgs)");axs[0].legend()
    b=read("resampling")["rows"]
    for j,k in enumerate(("FluxConserving","LinearInterpolated")):
        axs[1].bar(np.arange(2)+(j-.5)*.34,[max(1e-16,b[i+j]["relative_error"]) for i in (0,2)],.34,label=k)
    axs[1].set(xticks=[0,1],xticklabels=["2 Å","0.5 Å"],yscale="log",ylabel="Relative integral error (floor 1e-16)")
    axs[1].legend();finish(fig,"resampling")

if __name__=="__main__":
    {f.__name__:f for f in (stage,recovery,resampling,controls,report,render)}[sys.argv[1]]()
