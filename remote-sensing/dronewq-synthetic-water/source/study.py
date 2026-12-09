"""Evaluate DroneWQ's downstream stages on calibrated synthetic scenes."""
import csv
import json
from pathlib import Path
import sys
import time

import numpy as np
from dronewq.core.wq_calc import chl_ocx, tsm_nechad
from dronewq.ed_methods.dls_ed import DlsEd
from dronewq.lw_methods.hedley import Hedley
from dronewq.lw_methods.blackpixel import Blackpixel
from dronewq.lw_methods.mobley_rho import Mobley_rho
from dronewq.utils.data_types import Image

OUT=Path("outputs")
BANDS=(475,560,668,717,842)
LEVELS={"low":.006,"medium":.02,"high":.05}
METHODS=("uncorrected","hedley","blackpixel","mobley_rho")
ED=np.array([1.65,1.80,1.60,1.48,1.16])
SKY=np.array([.80,.91,.96,1.,1.05])

def source(name):
    local=OUT/name
    if local.is_file():
        return local
    files=list(Path("inputs").rglob(name))
    if len(files)!=1:
        raise FileNotFoundError(f"Expected one {name}: {files}")
    return files[0]

def dump(name,d):
    (OUT/name).write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")

def prepare():
    rng=np.random.default_rng(42)
    along=np.linspace(0,1,256)
    xx,yy=np.meshgrid(along,along)
    gradient=np.clip(.55*xx+.45*np.sin(np.pi*xx)**2,0,1)
    rrs=np.stack([.019-.009*gradient,.010+.006*gradient,.003+.003*gradient,
                  np.full_like(xx,.0005),np.full_like(xx,.00015)])
    # Put specular structure on the orthogonal pixel axis so it is not
    # confounded with the independent known optical gradient.
    stripe=np.maximum(0,np.sin(4*np.pi*along))*(.8+.2*rng.random(len(along)))
    mask=np.broadcast_to(stripe[:,None],xx.shape).copy()
    uniform=np.broadcast_to(np.array([.016,.010,.003,.0005,.00015])[:,None,None],rrs.shape).copy()
    cases={f"lt_{name}":rrs*ED[:,None,None]+amount*mask*SKY[:,None,None] for name,amount in LEVELS.items()}
    np.savez_compressed(OUT/"scenes.npz",truth=rrs,uniform=uniform,mask=mask,
                         lt_null=uniform*ED[:,None,None],**cases)
    dump("design.json",dict(seed=42,shape=[5,256,256],wavelength_nm=BANDS,
                             fractions=LEVELS,irradiance=ED.tolist(),sky_radiance=SKY.tolist(),
                             input_stage="synthetic calibrated radiance; no raw-sensor calibration"))

def retrieve(lt, method):
    image=Image(file_name="scene.tif",file_path="scene.tif",method="synthetic",profile={},data=lt,idx=1)
    if method=="hedley":
        if float(np.ptp(lt[4]))==0:
            corrected=image  # Regression has no defined slope for a constant NIR regressor.
        else:
            fit=Hedley(random_n=1)
            fit.mean_min_lt_NIR=float(np.percentile(lt[4],.1))
            corrected=fit(image)
    elif method=="blackpixel":
        fit=Blackpixel()
        # The released routine broadcasts across a 5 × H × W cube.
        fit.lsky_median=SKY[:,None,None]
        corrected=fit(image)
    elif method=="mobley_rho":
        fit=Mobley_rho(rho=.028)
        fit.lsky_median=SKY
        corrected=fit(image)
    else:
        corrected=image
    dls=DlsEd(OUT/"unused-dls.csv")
    dls.ed_row=[[1,*ED]]
    return dls(corrected).data

def score(estimate,truth):
    errs=np.sqrt(np.mean((estimate-truth)**2,axis=(1,2)))
    chl=chl_ocx(estimate)
    actual=chl_ocx(truth)
    valid=np.isfinite(chl)&np.isfinite(actual)
    rho=float(np.corrcoef(chl[valid],actual[valid])[0,1]) if np.count_nonzero(valid)>1 else None
    return dict(rmse=[float(v) for v in errs],visible_relative_rmse=float(np.mean(errs[:3]/np.mean(truth[:3],axis=(1,2)))),
                visible_rmse=float(np.mean(errs[:3])),chl_correlation=rho,
                chl_bias=float(np.mean(chl[valid]-actual[valid])) if valid.any() else None,
                chl_valid_fraction=float(np.mean(valid)))

def baseline(data):
    t=data["truth"]
    estimate=retrieve(data["lt_medium"],"hedley")
    np.savez_compressed(OUT/"retrieval.npz",estimate=estimate,chl=chl_ocx(estimate),
                         chl_reference=chl_ocx(t),tsm=tsm_nechad(estimate),tsm_reference=tsm_nechad(t))
    dump("baseline.json",score(estimate,t))

def sweep(data):
    rows=[]
    for level in LEVELS:
        for method in METHODS:
            start=time.perf_counter()
            recovered=retrieve(data[f"lt_{level}"],method)
            runtime=time.perf_counter()-start
            m=score(recovered,data["truth"])
            band=m.pop("rmse")
            rows.append(dict(level=level,method=method,seconds=runtime,**m,
                             **{f"rmse_{k}":v for k,v in zip(BANDS,band,strict=True)}))
    with (OUT/"sweep.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)

def control(data):
    result=retrieve(data["lt_null"],"hedley")
    dump("null.json",dict(water_reflectance_max_std=float(np.max(np.std(result,axis=(1,2)))),
                         max_abs_bias=float(np.max(np.abs(result-data["uniform"]))),
                         finite=bool(np.isfinite(result).all()),nonnegative_fraction=float(np.mean(result>=0)),
                         constant_nir_pass_through=True))

def read_csv(name):
    with source(name).open(newline="") as f:
        return list(csv.DictReader(f))

def report():
    b,n=[json.loads(source(f).read_text()) for f in ("baseline.json","null.json")]
    rows=read_csv("sweep.csv")
    high={r["method"]:float(r["visible_rmse"]) for r in rows if r["level"]=="high"}
    improvement={m:1-high[m]/high["uncorrected"] for m in ("hedley","blackpixel")}
    checks=dict(visible_accuracy=b["visible_relative_rmse"]<=.05,
                chl_gradient=b["chl_correlation"] is not None and b["chl_correlation"]>=.95,
                high_glint_hedley_reduction=improvement["hedley"]>=.3,
                high_glint_blackpixel_reduction=improvement["blackpixel"]>=.3,
                null_finite_uniform_nonnegative=n["finite"] and n["nonnegative_fraction"]>=.99 and n["water_reflectance_max_std"]<=1e-4,
                complete_sweep=len(rows)==12)
    dump("validation.json",dict(checks=checks,passed=sum(checks.values()),total=len(checks),
                                baseline=b,null=n,high_glint_visible_rmse_reduction=improvement))

def render(data):
    import matplotlib.pyplot as plt
    with np.load(source("retrieval.npz")) as z:
        retrieved={k:z[k] for k in z.files}
    fig,ax=plt.subplots(1,3,figsize=(11,3.8),layout="constrained")
    for a,img,title,cmap in zip(ax,[data["truth"][1],data["lt_medium"][1]/ED[1],data["mask"]],
                               ["Reference Rrs at 560 nm","Glint-contaminated Lt / Ed","Injected glint pattern"],
                               ["viridis","viridis","magma"]):
        fig.colorbar(a.imshow(img,cmap=cmap),ax=a,shrink=.76)
        a.set_title(title);a.axis("off")
    fig.savefig(OUT/"inputs.png",dpi=145);plt.close(fig)

    fig,ax=plt.subplots(2,3,figsize=(11,6.4),layout="constrained")
    for k,model,actual,title in ((0,retrieved["chl"],retrieved["chl_reference"],"OCx chlorophyll-a proxy"),
                                 (1,retrieved["tsm"],retrieved["tsm_reference"],"Nechad suspended matter proxy")):
        rng=(float(np.nanmin(actual)),float(np.nanmax(actual)))
        for a,img,caption in ((ax[k,0],actual,"Reference"),(ax[k,1],model,"Recovered")):
            fig.colorbar(a.imshow(img,cmap="viridis",vmin=rng[0],vmax=rng[1]),ax=a,shrink=.7)
            a.set_title(f"{caption}: {title}",fontsize=9);a.axis("off")
        residual=model-actual
        extent=max(1e-10,float(np.nanmax(np.abs(residual))))
        fig.colorbar(ax[k,2].imshow(residual,cmap="coolwarm",vmin=-extent,vmax=extent),ax=ax[k,2],shrink=.7)
        ax[k,2].set_title("Recovered minus reference");ax[k,2].axis("off")
    fig.savefig(OUT/"retrieval.png",dpi=145);plt.close(fig)

    rows=read_csv("sweep.csv")
    fig,ax=plt.subplots(1,2,figsize=(9.5,4.2),layout="constrained")
    for m in METHODS:
        sel=[r for r in rows if r["method"]==m]
        ax[0].plot(list(LEVELS),[float(q["visible_rmse"]) for q in sel],"o-",label=m)
        ax[1].plot(list(LEVELS),[float(q["chl_bias"]) if q["chl_bias"] else np.nan for q in sel],"o-",label=m)
    ax[0].set(ylabel="Mean visible-band RMSE (sr⁻¹)",xlabel="Glint level")
    ax[1].set(ylabel="Mean OCx proxy bias",xlabel="Glint level")
    ax[0].legend(fontsize=8)
    for a in ax:a.grid(alpha=.23)
    fig.savefig(OUT/"glint.png",dpi=145);plt.close(fig)

if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    mode=sys.argv[1]
    if mode=="prepare":
        prepare()
    elif mode=="report":
        report()
    else:
        with np.load(source("scenes.npz")) as data:
            {"baseline":baseline,"sweep":sweep,"null":control,"render":render}[mode](data)
