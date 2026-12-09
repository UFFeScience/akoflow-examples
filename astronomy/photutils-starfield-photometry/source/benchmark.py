"""Compare aperture and PSF photometry against an injected star catalogue."""
import csv
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
from astropy.table import Table
from photutils.aperture import CircularAnnulus, CircularAperture
from photutils.background import Background2D, MedianBackground
from photutils.detection import DAOStarFinder
from photutils.psf import CircularGaussianPRF, PSFPhotometry
from photutils.segmentation import detect_sources
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
N=256
SIGMA=3.
FWHM=3.
YX=np.indices((N,N))
Y,X=YX

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def model(xx,yy,f):
    return CircularGaussianPRF(x_0=xx,y_0=yy,flux=f,fwhm=FWHM)

def stage():
    rng=np.random.default_rng(42)
    px,py=np.meshgrid(np.linspace(24,232,5),np.linspace(24,232,5))
    xy=np.column_stack((px.ravel(),py.ravel()))+rng.uniform(-9,9,(25,2))
    # A single mildly close pair, with separation about 2.5 FWHM.
    xy[1]=xy[0]+[7.8,1.2]
    flux=np.geomspace(500,15000,25);rng.shuffle(flux)
    truth=np.column_stack((xy,flux))
    stars=sum(model(*row)(X,Y) for row in truth)
    sky=100+.05*X+.025*Y+1.5*np.sin(X/65)*np.cos(Y/73)
    noise=rng.normal(0,SIGMA,(N,N))
    null=sky+noise
    image=null+stars
    np.savez_compressed(OUT/"frames.npz",truth=truth,sky=sky,image=image,null=null,stars=stars)
    with (OUT/"truth.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("x","y","flux"));w.writerows(truth)

def bg(image):
    return Background2D(image,(32,32),filter_size=(3,3),bkg_estimator=MedianBackground()).background

def finder(image):
    return DAOStarFinder(threshold=5*SIGMA,fwhm=FWHM,exclude_border=True)(image)

def positions(t):
    if t is None or len(t)==0:
        raise RuntimeError("No stellar detections")
    return np.column_stack((t["x_centroid"],t["y_centroid"]))

def aperture_flux(image,xy):
    values=[]
    for x,y in xy:
        ap=CircularAperture((x,y),r=3.8)
        ann=CircularAnnulus((x,y),r_in=6.,r_out=9.)
        a=ap.to_mask(method="exact")
        b=ann.to_mask(method="exact")
        local=float(np.sum(b.multiply(image))/ann.area)
        # Exact pixel-integrated aperture response for a unit PRF at the measured centroid.
        bb=a.bbox
        xx,yy=np.meshgrid(np.arange(bb.ixmin,bb.ixmax),np.arange(bb.iymin,bb.iymax))
        throughput=float(np.sum(a.data*model(x,y,1.)(xx,yy)))
        values.append((float(np.sum(a.multiply(image)))-local*ap.area)/throughput)
    return np.asarray(values)

def psf_fit(image,xy):
    m=model(0,0,1)
    m.fwhm.fixed=True
    phot=PSFPhotometry(m,fit_shape=(9,9),aperture_radius=3.8)
    t=phot(image,init_params=Table(dict(x_init=xy[:,0],y_init=xy[:,1])))
    return np.column_stack((t["x_fit"],t["y_fit"],t["flux_fit"])),phot.make_residual_image(image,psf_shape=(11,11))

def aperture():
    with np.load(OUT/"frames.npz") as d:
        z=bg(d["image"])
        v=d["image"]-z
        xy=positions(finder(v))
        np.savez_compressed(OUT/"aperture.npz",catalog=np.column_stack((xy,aperture_flux(v,xy))),background=z)

def psf():
    with np.load(OUT/"frames.npz") as d:
        v=d["image"]-bg(d["image"])
        p,r=psf_fit(v,positions(finder(v)))
        np.savez_compressed(OUT/"psf.npz",catalog=p,residual=r)

def controls():
    with np.load(OUT/"frames.npz") as d:
        null=d["null"]-bg(d["null"])
        da=finder(null); seg=detect_sources(null,5*SIGMA,n_pixels=5)
        # Fixed isolated input positions, so scaling measures flux estimation, not detection.
        xy=d["truth"][2:,:2]
        stars=d["stars"]
        a=aperture_flux(stars,xy); b=aperture_flux(2*stars,xy)
        p,_=psf_fit(stars,xy); q,_=psf_fit(2*stars,xy)
        save("controls",dict(null_dao=0 if da is None else len(da),null_seg=0 if seg is None else seg.n_labels,
            aperture_scale_error=float(np.max(abs(b/a-2))),psf_scale_error=float(np.max(abs(q[:,2]/p[:,2]-2)))))

def match(catalog,truth):
    c=catalog[np.isfinite(catalog).all(axis=1)]
    d=cdist(c[:,:2],truth[:,:2])
    j,k=linear_sum_assignment(d)
    within=d[j,k]<=1.
    j,k=j[within],k[within]
    delta=(c[j,2]-truth[k,2])/truth[k,2]
    return dict(matches=len(j),detected=len(c),position_rmse=float(np.sqrt(np.mean(d[j,k]**2))),
        relative_flux_rmse=float(np.sqrt(np.mean(delta**2))),relative_bias=float(np.median(delta)),
        true_flux=truth[k,2].tolist(),relative_error=delta.tolist())

def report():
    q=read("controls")
    with np.load(OUT/"frames.npz") as d,np.load(OUT/"aperture.npz") as a,np.load(OUT/"psf.npz") as b:
        ar=match(a["catalog"],d["truth"]); pr=match(b["catalog"],d["truth"])
        sky_error=float(np.sqrt(np.mean((a["background"]-d["sky"])**2)))
    checks=dict(background=sky_error<=.5*SIGMA,completeness=ar["matches"]>=23,
        astrometry=max(ar["position_rmse"],pr["position_rmse"])<.2,
        psf_flux=pr["relative_flux_rmse"]<=.05 and abs(pr["relative_bias"])<=.02,
        aperture_flux=ar["relative_flux_rmse"]<=.08,
        psf_comparison=pr["relative_flux_rmse"]<=ar["relative_flux_rmse"]+.01,
        null=max(q["null_dao"],q["null_seg"])<=1,
        linearity=max(q["aperture_scale_error"],q["psf_scale_error"])<1e-6)
    save("validation",dict(checks=checks,aperture=ar,psf=pr,sky_rmse=sky_error,controls=q))
    with (OUT/"summary.csv").open("w",newline="") as f:
        fields=("matches","detected","position_rmse","relative_flux_rmse","relative_bias")
        w=csv.writer(f);w.writerow(("method",*fields))
        for k,x in (("aperture",ar),("PSF",pr)):
            w.writerow((k,*(x[j] for j in fields)))

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    with np.load(OUT/"frames.npz") as d,np.load(OUT/"aperture.npz") as a,np.load(OUT/"psf.npz") as b:
        fig,axs=plt.subplots(1,2,figsize=(10,5),layout="constrained")
        for ax,v,k in zip(axs,(d["image"],d["null"]),("Injected star field","Sky-only control")):
            im=ax.imshow(v,origin="lower",cmap="gray",vmin=98,vmax=170);ax.set_title(k)
        axs[0].scatter(*d["truth"][:,:2].T,marker="o",facecolor="none",edgecolor="#62e9ff",s=65)
        fig.colorbar(im,ax=axs,label="ADU");finish(fig,"starfield")
        fig,axs=plt.subplots(1,2,figsize=(10,5),layout="constrained")
        for ax,v,k,lim in zip(axs,(a["background"]-d["sky"],b["residual"]),("Background estimation error","PSF residual"),(2,12)):
            im=ax.imshow(v,origin="lower",cmap="RdBu_r",vmin=-lim,vmax=lim);ax.set_title(k);fig.colorbar(im,ax=ax,label="ADU")
        finish(fig,"residuals")
    r=read("validation")
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    for k in ("aperture","psf"):
        ax.scatter(r[k]["true_flux"],100*np.array(r[k]["relative_error"]),s=27,label=k)
    ax.axhline(0,ls=":",c="gray");ax.set(xscale="log",xlabel="Injected flux (ADU)",ylabel="Relative flux error (%)")
    ax.legend();finish(fig,"flux")

if __name__=="__main__":
    {f.__name__:f for f in (stage,aperture,psf,controls,report,render)}[sys.argv[1]]()
