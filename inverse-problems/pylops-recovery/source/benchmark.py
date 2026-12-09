"""Matrix-free inversion of deterministic signals and a piecewise constant image."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
from pylops import Gradient, Identity, Restriction, SecondDerivative
from pylops.optimization.leastsquares import normal_equations_inversion, regularized_inversion
from pylops.optimization.sparsity import fista, splitbregman
from pylops.signalprocessing import Convolve1D, FFT
from pylops.utils import dottest

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
BRANCHES=("deconvolution","spectral","tv")


def write(name,value):
    (OUT/f"{name}.json").write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def rmse(a,b):
    return float(np.sqrt(np.mean(np.abs(a-b)**2)))


def stage():
    rng=np.random.default_rng(2026)
    n=512
    reflectivity=np.zeros(n)
    idx=np.array([39,81,117,165,220,272,320,366,415,474])
    reflectivity[idx]=rng.choice([-1,1],len(idx))*rng.uniform(.45,1,len(idx))
    t=np.arange(-45,46)*.002
    z=np.pi*25*t
    wav=(1-2*z*z)*np.exp(-z*z)
    conv=Convolve1D(n,h=wav,offset=len(wav)//2,dtype="float64")
    trace=conv@reflectivity+rng.normal(0,.015,n)
    bins=np.array([19,71,163])
    spectrum=np.zeros(n,dtype=complex)
    spectrum[bins]=np.sqrt(n)*np.array([1,.7,.45])*np.exp(1j*np.array([.2,.8,-.4]))
    signal=np.fft.ifft(spectrum,norm="ortho")
    sample=np.sort(rng.choice(n,size=round(.30*n),replace=False))
    yy,xx=np.mgrid[:128,:128]/127
    phantom=np.full((128,128),.15)
    phantom[((xx-.37)/.22)**2+((yy-.54)/.32)**2<=1]=.80
    phantom[(xx>.61)&(xx<.88)&(yy>.17)&(yy<.64)]=.52
    phantom[(xx-.70)**2+(yy-.72)**2<.08**2]=1
    noisy=phantom+rng.normal(0,.15,phantom.shape)
    np.savez_compressed(OUT/"inputs.npz",reflectivity=reflectivity,wavelet=wav,trace=trace,
                        bins=bins,signal=signal,sample=sample,phantom=phantom,noisy=noisy)
    write("manifest",dict(seed=2026,trace_length=n,trace_spacing_seconds=.002,ricker_hz=25,
                          samples=len(sample),phantom_shape=list(phantom.shape),phantom_noise=.15))


def deconvolution():
    with np.load(OUT/"inputs.npz") as d:
        x,h,y=(d[k] for k in ("reflectivity","wavelet","trace"))
    n=len(x)
    a=Convolve1D(n,h=h,offset=len(h)//2,dtype="float64")
    deriv=SecondDerivative(n,dtype="float64")
    rng=np.random.default_rng(2026)
    errs={}
    for key,op in (("convolution",a),("second_derivative",deriv)):
        dottest(op,rtol=1e-11,atol=1e-11,raiseerror=True)
        u,v=rng.normal(size=(2,n))
        lhs,rhs=np.vdot(op@u,v),np.vdot(u,op.H@v)
        errs[key]=float(abs(lhs-rhs)/max(1,abs(lhs)))
    m,*_=regularized_inversion(a,y,[deriv],epsRs=[.08],iter_lim=500,atol=1e-10,btol=1e-10)
    q,status=normal_equations_inversion(a,y,[deriv],epsRs=[.08],maxiter=750,rtol=1e-9)
    before,after=rmse(x,y),rmse(x,m)
    write("deconvolution",dict(dot_errors=errs,rmse_noisy=before,rmse_regularized=after,
          rmse_reduction=1-after/before,pearson=float(np.corrcoef(x,m)[0,1]),
          normal_equation_status=int(status),solution_difference=rmse(m,q)))
    np.savez(OUT/"deconvolution.npz",truth=x,noisy=y,regularized=m,normal=q)


def spectral():
    with np.load(OUT/"inputs.npz") as d:
        x,sample,bins=(d[k] for k in ("signal","sample","bins"))
    n=len(x)
    fft=FFT(n,dtype="complex128")
    restriction=Restriction(n,sample,dtype="complex128")
    op=restriction@fft.H
    y=restriction@x
    spec,it,_=fista(op,y,niter=500,alpha=1.,eps=.018,tol=1e-10)
    m=fft.H@spec
    zero=restriction.H@y
    detected=np.sort(np.argsort(np.abs(spec))[-3:])
    before,after=rmse(x,zero),rmse(x,m)
    write("spectral",dict(bins=bins.tolist(),estimated_bins=detected.tolist(),
          bin_error=int(np.max(np.abs(detected-bins))),rmse_zero_filled=before,rmse_fista=after,
          rmse_reduction=1-after/before,snr_db=float(20*np.log10(np.linalg.norm(x)/np.linalg.norm(x-m))),
          iterations=int(it)))
    np.savez(OUT/"spectral.npz",time=x,sample=sample,zero_spectrum=fft@zero,spectrum=spec,estimate=m)


def tv():
    with np.load(OUT/"inputs.npz") as d:
        x,y=d["phantom"],d["noisy"]
    op=Identity(x.size,dtype="float64")
    grad=Gradient(x.shape,kind="forward",edge=False,dtype="float64")
    m,it,_=splitbregman(op,y.ravel(),[grad],niter_outer=35,niter_inner=3,
                         mu=1.,epsRL1s=[.16],kwargs_solver=dict(iter_lim=35,atol=1e-6,btol=1e-6))
    m=m.reshape(x.shape)
    before,after=rmse(x,y),rmse(x,m)
    edge=np.zeros_like(x,dtype=bool)
    edge[:,1:] |= np.diff(x,axis=1)!=0
    edge[1:,:] |= np.diff(x,axis=0)!=0
    write("tv",dict(rmse_noisy=before,rmse_tv=after,rmse_reduction=1-after/before,
                    psnr_gain_db=float(20*np.log10(before/after)),
                    mean_error=float(abs(m.mean()-x.mean())/abs(x.mean())),
                    edge_rmse_noisy=rmse(x[edge],y[edge]),edge_rmse_tv=rmse(x[edge],m[edge]),
                    iterations=int(it)))
    np.savez(OUT/"tv.npz",truth=x,noisy=y,recovered=m)


def report():
    r={k:read(k) for k in BRANCHES}
    a,b,c=(r[k] for k in BRANCHES)
    checks=dict(adjoint=max(a["dot_errors"].values())<=1e-11,deconvolution_rmse=a["rmse_reduction"]>=.45,
                deconvolution_correlation=a["pearson"]>=.85,bins=b["bin_error"]<=1,
                spectral_snr=b["snr_db"]>=18,spectral_rmse=b["rmse_reduction"]>=.70,
                tv_psnr=c["psnr_gain_db"]>=6,tv_rmse=c["rmse_reduction"]>=.50,tv_mean=c["mean_error"]<=.01)
    write("results",r)
    write("validation",checks)
    with (OUT/"metrics.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["branch","metric","value"])
        w.writerows((branch,metric,value) for branch,metrics in r.items() for metric,value in metrics.items()
                    if isinstance(value,(int,float)))


def render():
    with np.load(OUT/"deconvolution.npz") as d:
        fig,axes=plt.subplots(3,1,figsize=(10,5),layout="constrained",sharex=True)
        for ax,key,title in zip(axes,("truth","noisy","regularized"),("True reflectivity","Noisy convolved trace","Tikhonov estimate")):
            ax.plot(.002*np.arange(len(d[key])),d[key],lw=1)
            ax.set_ylabel(title)
        axes[-1].set_xlabel("Time (s)")
        fig.savefig(OUT/"deconvolution.png",dpi=150)
        plt.close(fig)
    with np.load(OUT/"spectral.npz") as d:
        fig,axes=plt.subplots(2,1,figsize=(10,6),layout="constrained")
        s=d["time"].real
        i=d["sample"]
        axes[0].plot(s,alpha=.45,label="True signal (real part)")
        axes[0].scatter(i,s[i],s=8,label="Observed samples")
        axes[0].legend()
        axes[0].set_xlabel("Sample")
        for k,label in (("zero_spectrum","Zero-filled"),("spectrum","FISTA")):
            axes[1].plot(np.abs(d[k]),label=label)
        axes[1].set(xlabel="FFT bin",ylabel="Magnitude")
        axes[1].legend()
        fig.savefig(OUT/"spectral.png",dpi=150)
        plt.close(fig)
    with np.load(OUT/"tv.npz") as d:
        fig,axes=plt.subplots(1,4,figsize=(11,3),layout="constrained")
        for ax,k in zip(axes[:3],("truth","noisy","recovered")):
            ax.imshow(d[k],cmap="gray",vmin=0,vmax=1)
            ax.set_title(k.capitalize())
        im=axes[3].imshow(np.abs(d["recovered"]-d["truth"]),cmap="magma",vmin=0,vmax=.35)
        axes[3].set_title("Absolute error")
        for ax in axes:
            ax.set(xticks=[],yticks=[])
        fig.colorbar(im,ax=axes[3],shrink=.7)
        fig.savefig(OUT/"tv.png",dpi=150)
        plt.close(fig)


if __name__=="__main__":
    {f.__name__:f for f in (stage,deconvolution,spectral,tv,report,render)}[sys.argv[1]]()
