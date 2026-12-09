"""Lead-time verification for a controlled synthetic climate ensemble."""
import json
import sys
from pathlib import Path

import cftime
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
import xskillscore as xs
from climpred import HindcastEnsemble, PerfectModelEnsemble

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
LEADS=np.arange(1,11)
INI=np.arange(1980,2020)
MEM=np.arange(1,13)
LAT=np.linspace(-45,45,6)
LON=np.arange(8)*45
V="anomaly"


def write(name,obj):
    (OUT/(name+".json")).write_text(json.dumps(obj,indent=2,allow_nan=False))


def read(name):
    return json.loads((OUT/(name+".json")).read_text())


def dates(years):
    return [cftime.DatetimeNoLeap(int(v),1,1) for v in years]


def forecast(data):
    return xr.Dataset({V:(("init","lead","member","lat","lon"),data)},
        coords=dict(init=dates(INI),lead=xr.DataArray(LEADS,dims="lead",attrs={"units":"years"}),
                    member=MEM,lat=LAT,lon=LON))


def stage():
    rng=np.random.default_rng(42)
    years=np.arange(1920,2030)
    scale=(1+.33*np.sin(np.deg2rad(LAT[:,None])))*np.broadcast_to(
        1+.16*np.cos(np.deg2rad(LON)),(len(LAT),len(LON)))
    eps=rng.normal(size=(len(years),len(LAT),len(LON)))*scale
    ar=np.empty_like(eps);ar[0]=eps[0]
    for j in range(1,len(ar)):
        ar[j]=.58*ar[j-1]+np.sqrt(1-.58**2)*eps[j]
    ix=INI[:,None]+LEADS[None,:]-years[0]
    truth=ar[ix]
    members=rng.normal(size=(len(INI),len(LEADS),len(MEM),len(LAT),len(LON)))*scale
    strength=np.exp(-.18*(LEADS-1))[None,:,None,None,None]
    # Controlled positive example: known valid-year signal deliberately injected
    # with decreasing weight. This is not a causally generated real forecast.
    hind=.90*strength*truth[:,:,None]+(.30+.58*(1-strength))*members
    pm_center=rng.normal(size=(len(INI),len(LEADS),1,len(LAT),len(LON)))*scale
    pm=np.sqrt(strength)*pm_center+(.28+.60*(1-strength))*members
    forecast(hind).to_netcdf(OUT/"hindcast.nc",engine="scipy")
    forecast(pm).to_netcdf(OUT/"perfect-input.nc",engine="scipy")
    xr.Dataset({V:(("time","lat","lon"),ar)},coords=dict(time=dates(years),lat=LAT,lon=LON)
               ).to_netcdf(OUT/"observations.nc",engine="scipy")
    write("manifest",dict(seed=42,init=[1980,2019],members=len(MEM),grid=[len(LAT),len(LON)],
        max_lead=int(LEADS[-1]),climatology_calibration=[1920,1979],event_threshold=.5))


def initialize():
    h=xr.load_dataset(OUT/"hindcast.nc")
    o=xr.load_dataset(OUT/"observations.nc")
    return h,o,HindcastEnsemble(h).add_observations(o)


def grid_reduce(a):
    return a.mean(["lat","lon"])


def deterministic():
    _,_,h=initialize()
    kw=dict(comparison="e2o",dim="init",alignment="same_inits")
    acc=h.verify(metric="acc",reference=["persistence"],**kw)[V]
    rmse=h.verify(metric="rmse",reference=["persistence","climatology"],**kw)[V]
    mae=h.verify(metric="mae",reference=["persistence","climatology"],**kw)[V]
    out=xr.Dataset(dict(acc=acc.reindex(skill=rmse.skill),rmse=rmse,mae=mae))
    out.to_netcdf(OUT/"deterministic.nc",engine="scipy")
    grid_reduce(out).to_dataframe().reset_index()[["skill","lead","acc","rmse","mae"]].to_csv(OUT/"deterministic.csv",index=False)
    initialized=out.sel(skill="initialized")
    valid=bool(np.isfinite(initialized.acc).all() and (abs(initialized.acc)<=1+1e-12).all()
           and np.isfinite(out.rmse).all() and np.isfinite(out.mae).all()
           and (out.rmse>=out.mae-1e-12).all() and (out.mae>=0).all())
    averaged=grid_reduce(initialized)
    write("deterministic",dict(bounds=valid,acc_first=float(averaged.acc.isel(lead=0)),
          acc_last=float(averaged.acc.isel(lead=-1)),
          rmse_first=float(averaged.rmse.isel(lead=0)),rmse_last=float(averaged.rmse.isel(lead=-1))))


def probabilistic():
    h,o,ens=initialize()
    kw=dict(comparison="m2o",dim=["member","init"],alignment="same_inits")
    crps=ens.verify(metric="crps",**kw)[V]
    brier=ens.verify(metric="brier_score",logical=lambda x:x>.5,**kw)[V]
    # An empirical ensemble drawn from independent pre-initialization years.
    refs=o[V].isel(time=slice(0,60)).rename(time="member").assign_coords(member=np.arange(60))
    rows=[]
    for lead in LEADS:
        when=xr.DataArray(dates(INI+lead),dims="init",coords={"init":h.init})
        actual=o[V].sel(time=when).drop_vars("time")
        rows.append(xs.crps_ensemble(actual,refs,member_dim="member",dim="init"))
    baseline=xr.concat(rows,dim=xr.IndexVariable("lead",LEADS))
    crpss=1-crps/baseline
    out=xr.Dataset(dict(crps=crps,climatology_crps=baseline,crpss=crpss,brier=brier))
    out.to_netcdf(OUT/"probabilistic.nc",engine="scipy")
    grid_reduce(out).to_dataframe().reset_index()[["lead","crps","climatology_crps","crpss","brier"]].to_csv(OUT/"probabilistic.csv",index=False)
    write("probabilistic",dict(bounds=bool(np.isfinite(out.to_array()).all() and
          (crps>=0).all() and ((brier>=0)&(brier<=1)).all()),
          crpss_first=float(grid_reduce(crpss).isel(lead=0))))


def perfect():
    h=xr.load_dataset(OUT/"perfect-input.nc")
    e=PerfectModelEnsemble(h)
    fields={}
    for policy in ("m2e","m2m"):
        for metric in ("rmse","acc"):
            q=e.verify(metric=metric,comparison=policy,dim=["init","member"])[V]
            fields[policy+"_"+metric]=q
    fields["m2m_crps"]=e.verify(metric="crps",comparison="m2m",dim=["init","member"])[V]
    out=xr.Dataset(fields)
    out.to_netcdf(OUT/"perfect.nc",engine="scipy")
    z=grid_reduce(out)
    z.to_dataframe().reset_index()[["lead",*fields]].to_csv(OUT/"perfect.csv",index=False)
    write("perfect",dict(advantage=bool((z.m2e_rmse<z.m2m_rmse).all()),
          min_rmse_gap=float((z.m2m_rmse-z.m2e_rmse).min())))


def report():
    d,p,m=[read(k) for k in ("deterministic","probabilistic","perfect")]
    write("validation",dict(checks=dict(bounds=d["bounds"] and p["bounds"],
        decay=d["acc_first"]>d["acc_last"]+.15 and d["rmse_first"]<d["rmse_last"],
        short_lead_probabilistic_skill=p["crpss_first"]>.10,perfect_model_advantage=m["advantage"]),
        deterministic=d,probabilistic=p,perfect=m))


def render():
    h,o,_=initialize()
    a=grid_reduce(h[V]).isel(init=10)
    fig,ax=plt.subplots(1,2,figsize=(11,4),layout="constrained")
    for k in a.member:
        ax[0].plot(LEADS,a.sel(member=k),color="#71a4c1",alpha=.55)
    yr=int(h.init.values[10].year)
    ax[0].plot(LEADS,a.mean("member"),color="#204a78",label="Ensemble mean")
    ax[0].plot(LEADS,grid_reduce(o[V]).sel(time=dates(yr+LEADS)),color="black",label="Valid-year observation")
    ax[0].set(xlabel="Lead (years)",ylabel="Domain mean anomaly",title=f"Synthetic {yr} initialization")
    ax[0].legend(fontsize=8)
    d=pd.read_csv(OUT/"deterministic.csv")
    for skill,rows in d.groupby("skill"):
        ax[1].plot(rows.lead,rows.rmse,marker="o",label=skill)
    ax[1].set(xlabel="Lead (years)",ylabel="RMSE");ax[1].legend()
    fig.savefig(OUT/"hindcast.png",dpi=150);plt.close(fig)
    p=pd.read_csv(OUT/"probabilistic.csv")
    fig,ax=plt.subplots(1,3,figsize=(12,3.5),layout="constrained")
    for axis,k in zip(ax,["crps","crpss","brier"]):
        axis.plot(p.lead,p[k],marker="o")
        if k=="crps":
            axis.plot(p.lead,p.climatology_crps,ls="--",label="Climatology");axis.legend()
        axis.set(xlabel="Lead (years)",ylabel=k.upper())
    fig.savefig(OUT/"probability.png",dpi=150);plt.close(fig)
    m=pd.read_csv(OUT/"perfect.csv")
    fig,ax=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    for axis,k in zip(ax,["rmse","acc"]):
        for policy in ("m2e","m2m"):
            axis.plot(m.lead,m[policy+"_"+k],marker="o",label=policy)
        axis.set(xlabel="Lead (years)",ylabel=k.upper());axis.legend()
    fig.savefig(OUT/"perfect.png",dpi=150)


{"stage":stage,"deterministic":deterministic,"probabilistic":probabilistic,"perfect":perfect,
 "report":report,"render":render}[sys.argv[1]]()
