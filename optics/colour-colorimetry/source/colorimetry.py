"""Spectral reflectance, chromatic adaptation, and colour difference."""
import json
import sys
from pathlib import Path
import colour as c
import matplotlib.pyplot as plt
import numpy as np

out=Path("outputs");out.mkdir(exist_ok=True)
wl=np.arange(380,781,5)
shape=c.SpectralShape(380,780,5)
observer="CIE 1931 2 Degree Standard Observer"
d65=c.CCS_ILLUMINANTS[observer]["D65"]
a_white=c.CCS_ILLUMINANTS[observer]["A"]
cmfs=c.MSDS_CMFS[observer].copy().align(shape)
illuminant=c.SDS_ILLUMINANTS["D65"].copy().align(shape)


def xyz(spectra):
    return np.array([c.sd_to_XYZ(c.SpectralDistribution(r,wl),cmfs,illuminant,method="Integration")/100 for r in spectra])


def save(n,d):
    (out/f"{n}.json").write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")


def read(n):
    return json.loads((out/f"{n}.json").read_text())


def fig(f,n):
    f.savefig(out/f"{n}.png",dpi=145)
    plt.close(f)


def table(n,data,cols):
    np.savetxt(out/f"{n}.csv",data,delimiter=",",header=cols,comments="")


def stage():
    rng=np.random.default_rng(42)
    spectra=[]
    for i in range(24):
        lo=rng.uniform(.06,.31)
        amp=rng.uniform(.26,.65)
        center=rng.uniform(420,700)
        width=rng.uniform(18,75)
        curve=np.exp(-.5*((wl-center)/width)**2) if i<16 else 1/(1+np.exp(-(wl-center)/width))
        spectra.append(lo+amp*curve)
    spectra=np.array(spectra)
    white=xyz([np.ones(len(wl))])[0]
    XYZ=xyz(spectra)
    np.savez_compressed(out/"spectra.npz",reflectance=spectra)
    save("manifest",dict(seed=42,patches=24,wavelength_nm=[380,780,5],illuminant="D65",observer=observer))
    table("reflectance",np.c_[wl,spectra.T],"wavelength_nm,"+",".join(f"patch_{i+1}" for i in range(24)))
    f,(ax,b)=plt.subplots(1,2,figsize=(10,3.6),layout="constrained",gridspec_kw={"width_ratios":[1.7,1]})
    rgb=np.clip(c.XYZ_to_sRGB(XYZ),0,1)
    for r,v in zip(spectra,rgb):ax.plot(wl,r,color=v,lw=1.2)
    ax.set(xlabel="Wavelength (nm)",ylabel="Reflectance",title="24 synthetic spectra")
    b.imshow(rgb.reshape(4,6,3));b.set(title="Approximate sRGB swatches",xticks=[],yticks=[])
    fig(f,"inputs")


def conversion(spec):
    v=xyz(spec)
    wxy=c.XYZ_to_xy(xyz([np.ones(len(wl))])[0])
    lab=c.XYZ_to_Lab(v,illuminant=d65)
    back=c.Lab_to_XYZ(lab,illuminant=d65)
    rgb=c.XYZ_to_sRGB(v)
    xyz_rt=c.sRGB_to_XYZ(rgb)
    save("conversion",dict(white_xy=wxy.tolist(),lab_roundtrip=float(np.max(abs(back-v))),
         srgb_roundtrip=float(np.max(abs(xyz_rt-v))),out_of_gamut=int(np.count_nonzero(np.any((rgb<0)|(rgb>1),axis=1)))))
    table("patches",np.c_[np.arange(1,25),v,lab,rgb],"patch,X,Y,Z,L,a,b,R,G,B")
    f,ax=plt.subplots(figsize=(6,5),layout="constrained")
    spectral=c.XYZ_to_xy(cmfs.values)
    spectral=np.vstack([spectral,spectral[0]])
    ax.plot(*spectral.T,c=".6")
    primaries=c.RGB_COLOURSPACES["sRGB"].primaries
    ax.plot(*np.vstack([primaries,primaries[0]]).T,"k--",label="sRGB triangle")
    p=c.XYZ_to_xy(v)
    ax.scatter(*p.T,c=np.clip(rgb,0,1),edgecolors=".3",label="Synthetic patches")
    ax.scatter([d65[0],a_white[0]],[d65[1],a_white[1]],marker="+",c="black",label="D65 and A")
    ax.set(xlabel="CIE x",ylabel="CIE y",xlim=(0,.76),ylim=(0,.88),title="CIE 1931 chromaticities");ax.legend()
    fig(f,"conversion")


def adaptation(spec):
    v=xyz(spec)
    xy=c.XYZ_to_xy(v)
    d,a=(c.xy_to_XYZ(k) for k in (d65,a_white))
    result={};rows=[]
    f,axes=plt.subplots(1,3,figsize=(11,3.9),layout="constrained",sharex=True,sharey=True)
    for i,(ax,cat) in enumerate(zip(axes,("Von Kries","Bradford","CAT02"))):
        uv=c.adaptation.chromatic_adaptation_VonKries(v,d,a,transform=cat)
        ret=c.adaptation.chromatic_adaptation_VonKries(uv,a,d,transform=cat)
        adapted_white=c.adaptation.chromatic_adaptation_VonKries(d,d,a,transform=cat)
        uxy=c.XYZ_to_xy(uv)
        shift=uxy-xy
        result[cat]=dict(roundtrip=float(np.max(abs(ret-v))),white_error=float(np.max(abs(c.XYZ_to_xy(adapted_white)-a_white))),
                         max_xy_shift=float(np.max(np.linalg.norm(shift,axis=1))))
        rows.append(np.c_[np.full(24,i),np.arange(1,25),v,uv,uxy])
        ax.quiver(*xy.T,*shift.T,angles="xy",scale_units="xy",scale=1,width=.005)
        ax.scatter(*xy.T,s=7,c="steelblue");ax.scatter(*uxy.T,s=7,c="orange")
        ax.set(title=cat,xlabel="CIE x",xlim=(.1,.66),ylim=(.12,.65),aspect="equal")
    axes[0].set_ylabel("CIE y")
    save("adaptation",result)
    table("adaptation",np.vstack(rows),"cat_id,patch,X_D65,Y_D65,Z_D65,X_A,Y_A,Z_A,x_A,y_A")
    fig(f,"adaptation")


def difference():
    patches=np.array([[50.,0,0],[45,38,22],[68,-26,-24]])
    radii=np.array([0,1,2,5,10.])
    axis=np.array([.4,.8,-.4]);axis/=np.linalg.norm(axis)
    rows=[];result={}
    f,axes=plt.subplots(1,3,figsize=(10,3.7),layout="constrained",sharey=True)
    for i,formula in enumerate(("CIE 1976","CIE 1994","CIE 2000")):
        forward=[];reverse=[]
        for j,(ax,lab) in enumerate(zip(axes,patches)):
            other=lab+radii[:,None]*axis
            de=c.delta_E(lab,other,method=formula)
            rev=c.delta_E(other,lab,method=formula)
            forward.append(de);reverse.append(rev)
            rows.append(np.c_[np.full(len(radii),i),np.full(len(radii),j),radii,de,rev])
            ax.plot(radii,de,"o-",label=formula)
        x=np.array(forward)
        result[formula]=dict(identity=float(np.max(abs(x[:,0]))),
            symmetry_error=float(np.max(abs(x-reverse))),monotonic=bool(np.all(np.diff(x,axis=1)>0)))
    for ax,title in zip(axes,("Neutral","Warm chromatic","Cool chromatic")):
        ax.set(title=title,xlabel="Lab perturbation radius")
    axes[0].set_ylabel("Delta E");axes[0].legend()
    save("difference",result)
    table("difference",np.vstack(rows),"formula,patch,radius,delta_e,reverse_delta_e")
    fig(f,"difference")


def report():
    d={n:read(n) for n in ("conversion","adaptation","difference")}
    b,a,e=d.values()
    save("results",d)
    save("validation",dict(white=bool(np.max(abs(np.asarray(b["white_xy"])-[.31271,.32902]))<=1e-4),
        lab_roundtrip=b["lab_roundtrip"]<=1e-10,adaptation_roundtrip=all(x["roundtrip"]<=1e-10 for x in a.values()),
        adapted_white=all(x["white_error"]<=1e-4 for x in a.values()),
        identity=all(x["identity"]<=1e-12 for x in e.values()),
        symmetry=all(e[k]["symmetry_error"]<=1e-12 for k in ("CIE 1976","CIE 2000")),
        monotonic=all(x["monotonic"] for x in e.values())))


mode=sys.argv[1]
if mode=="stage":stage()
elif mode=="report":report()
elif mode=="difference":difference()
else:
    with np.load(out/"spectra.npz") as f:
        {"conversion":conversion,"adaptation":adaptation}[mode](f["reflectance"])
