"""Vectorized synthetic carbonate chemistry with PyCO2SYS."""
import json
import sys
from itertools import product
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import PyCO2SYS as co2

out=Path("outputs")
out.mkdir(exist_ok=True)
names=("temperature","salinity","pressure","alkalinity","dic")
models={4:"Dickson & Millero",10:"Lueker et al.",14:"Millero",16:"Sulpis et al."}


def save(n,data):
    (out/f"{n}.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


def table(n,values,head):
    np.savetxt(out/f"{n}.csv",np.asarray(values),delimiter=",",header=head,comments="")


def fig(f,n):
    f.savefig(out/f"{n}.png",dpi=140)
    plt.close(f)


def stage():
    axes=[np.linspace(0,30,5),np.linspace(33,37,3),np.linspace(0,4000,5),
          np.linspace(2200,2450,5),np.linspace(1950,2300,5)]
    grid=np.array(list(product(*axes)))
    np.savez_compressed(out/"grid.npz",grid=grid)
    save("manifest",dict(synthetic=True,states=len(grid),axes={n:x.tolist() for n,x in zip(names,axes)},
                         silicate_umol_kg=30,phosphate_umol_kg=1,carbonic_options=list(models)))
    f,ax=plt.subplots(figsize=(7,4),layout="constrained")
    pair=np.unique(grid[:,3:],axis=0)
    ax.scatter(pair[:,1],pair[:,0],s=60)
    ax.set(xlabel="DIC (µmol/kg)",ylabel="Alkalinity (µmol/kg)",title="Synthetic carbonate grid")
    ax.text(.04,.96,"Each point spans 5 temperatures × 3 salinities × 5 pressures",
            transform=ax.transAxes,va="top")
    fig(f,"inputs")


def solve(grid,option=10,a=None,b=None,types=(1,2),**kwargs):
    t,s,p,ta,dic=grid.T
    return co2.sys(par1=ta if a is None else a,par2=dic if b is None else b,
                   par1_type=types[0],par2_type=types[1],temperature=t,salinity=s,pressure=p,
                   total_silicate=30,total_phosphate=1,opt_pH_scale=1,opt_k_carbonic=option,**kwargs)


def constants(g):
    vals=[]
    for k in models:
        r=solve(g,k)
        vals.append(np.column_stack([r[n] for n in ("pH_total","pCO2","saturation_aragonite","saturation_calcite","revelle_factor")]))
    ref=vals[1]
    rows={}
    f,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for (opt,label),a in zip(models.items(),vals):
        assert np.isfinite(a).all()
        rows[str(opt)]=dict(pH_min=float(a[:,0].min()),pH_max=float(a[:,0].max()),
           max_delta_pH=float(np.max(abs(a[:,0]-ref[:,0]))),
           saturation_order=bool(np.all(a[:,3]>a[:,2]) and np.all(a[:,2]>0)))
        if opt!=10:
            axes[0].hist(a[:,0]-ref[:,0],bins=32,histtype="step",label=label)
            axes[1].hist(a[:,2]-ref[:,2],bins=32,histtype="step",label=label)
    axes[0].set(xlabel="pH difference vs. Lueker",ylabel="State count")
    axes[1].set(xlabel="Aragonite saturation difference vs. Lueker")
    axes[0].legend()
    save("constants",rows)
    table("constants",np.vstack([np.c_[np.full(len(g),k),g,a] for k,a in zip(models,vals)]),
          "option,temperature_C,salinity,pressure_dbar,alkalinity,dic,pH,pCO2,omega_Ar,omega_Ca,revelle")
    fig(f,"constants")


def pairs(g):
    r=solve(g)
    ph,pc,dic,ta=(r[k] for k in ("pH_total","pCO2","dic","alkalinity"))
    outrows={}
    rows=[]
    for i,(label,a,b,types) in enumerate((("TA,pH",ta,ph,(1,3)),("DIC,pCO2",dic,pc,(2,4)),("pH,pCO2",ph,pc,(3,4)))):
        z=solve(g,a=a,b=b,types=types)
        err=[z[k]-r[k] for k in ("pH_total","pCO2","alkalinity","dic")]
        maxima=np.max(np.abs(err),axis=1)
        outrows[label]=dict(zip(("pH","pCO2","alkalinity","dic"),map(float,maxima)))
        rows.append(np.column_stack([np.full(len(g),i),g,*err]))
    save("pairs",outrows)
    table("pairs",np.vstack(rows),"pair_id,temperature,salinity,pressure,alkalinity,dic,dpH,dpCO2,dTA,dDIC")


def uncertainty(g):
    unc=dict(par1=2,par2=2,pk_carbonic_1=.0075,pk_carbonic_2=.015)
    u=solve(g,uncertainty_into=["pH_total"],uncertainty_from=unc)
    only=solve(g,uncertainty_into=["pH_total"],uncertainty_from={"par1":2})
    uph=u["u_pH_total"]; uta=only["u_pH_total"]
    pco=np.linspace(280,800,50)
    path=np.broadcast_to([20,35,0,2350,0],(len(pco),5))
    s=solve(path,b=pco,types=(1,4))
    h,ar,dic,rv=(s[n] for n in ("pH_total","saturation_aragonite","dic","revelle_factor"))
    save("uncertainty",dict(ph_unc_min=float(uph.min()),ph_unc_max=float(uph.max()),
         combined_gt_ta=bool(np.all((uph>uta)&(uph>0))),ph_first=float(h[0]),ph_last=float(h[-1]),
         ar_first=float(ar[0]),ar_last=float(ar[-1]),revelle_first=float(rv[0]),revelle_last=float(rv[-1]),
         ph_decreases=bool(np.all(np.diff(h)<0)),ar_decreases=bool(np.all(np.diff(ar)<0)),
         dic_increases=bool(np.all(np.diff(dic)>0)),revelle_increases=bool(np.all(np.diff(rv)>0))))
    table("uncertainty",np.c_[g,uph,uta],"temperature,salinity,pressure,alkalinity,dic,u_pH_total,u_pH_ta_only")
    table("transect",np.c_[pco,h,ar,dic,rv],"pCO2,pH_total,omega_Ar,dic,revelle")
    f,axes=plt.subplots(1,3,figsize=(12,3.6),layout="constrained")
    axes[0].plot(pco,h);axes[0].set(xlabel="pCO₂ (µatm)",ylabel="Total-scale pH")
    axes[1].plot(pco,ar);axes[1].set(xlabel="pCO₂ (µatm)",ylabel="Aragonite saturation")
    axes[2].hist(uta,bins=28,alpha=.5,label="TA only");axes[2].hist(uph,bins=28,alpha=.5,label="Combined")
    axes[2].set(xlabel="Propagated standard uncertainty in pH",ylabel="State count");axes[2].legend()
    fig(f,"uncertainty")


def report():
    rows={n:json.loads((out/f"{n}.json").read_text()) for n in ("constants","pairs","uncertainty")}
    c,p,u=rows.values()
    checks=dict(pH_range=all(7<=x["pH_min"]<=x["pH_max"]<=8.6 for x in c.values()),
         saturation_order=all(x["saturation_order"] for x in c.values()),
         pair_pH=all(x["pH"]<=1e-9 for x in p.values()),pair_pCO2=all(x["pCO2"]<=1e-6 for x in p.values()),
         **{n:u[n] for n in ("ph_decreases","ar_decreases","dic_increases","revelle_increases","combined_gt_ta")})
    save("results",rows);save("validation",checks)


mode=sys.argv[1]
if mode=="stage":stage()
elif mode=="report":report()
else:
    with np.load(out/"grid.npz") as d:
        {"constants":constants,"pairs":pairs,"uncertainty":uncertainty}[mode](d["grid"])
