"""An offline intercomparison of potential evapotranspiration formulations."""
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyet

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
STATIONS={"graz":(47.07,366,11.,10.5,177),"rio":(-22.90,15,24.,3.7,17)}
TASKS=("combination","empirical","sensitivity","reference")


def write(name,v):
    (OUT/f"{name}.json").write_text(json.dumps(v,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def stage():
    rng=np.random.default_rng(42)
    dates=pd.date_range("2025-01-01",periods=365)
    tables=[]
    for name,(lat,elev,mean,amp,peak) in STATIONS.items():
        s=np.cos(2*np.pi*(dates.dayofyear.to_numpy()-peak)/365.25)
        tm=mean+amp*s+rng.normal(0,.85,365)
        spread=9+1.8*s+rng.normal(0,.6,365)
        rs=np.clip((13 if name=="graz" else 18)+(8 if name=="graz" else 4)*s+rng.normal(0,1.3,365),2,30)
        rh=np.clip((72 if name=="graz" else 77)-7*s+rng.normal(0,3,365),45,95)
        wind=np.clip(1.8+rng.normal(0,.24,365),.4,4)
        tables.append(pd.DataFrame(dict(station=name,tmean=tm,tmax=tm+spread/2,tmin=tm-spread/2,
                                       rs=rs,rh=rh,wind=wind),index=dates))
    pd.concat(tables).to_csv(OUT/"forcing.csv",index_label="date")
    write("manifest",dict(seed=42,days=365,year=2025,
                          stations={k:dict(latitude=v[0],elevation=v[1]) for k,v in STATIONS.items()},
                          baseline_co2=380,elevated_co2=580,warming_c=2))


def stations():
    d=pd.read_csv(OUT/"forcing.csv",parse_dates=["date"]).set_index("date")
    for key,(lat,elev,*_) in STATIONS.items():
        yield key,d[d.station==key],np.deg2rad(lat),elev


def drivers(d,lat,elev,warm=0):
    return dict(tmean=d.tmean+warm,tmax=d.tmax+warm,tmin=d.tmin+warm,
                rs=d.rs,rh=d.rh,elevation=elev,lat=lat)


def combination():
    result=[]
    for k,d,lat,elev in stations():
        args=drivers(d,lat,elev)
        m={name:getattr(pyet,name)(**args,wind=d.wind) for name in ("pm_fao56","pm_asce","penman")}
        m["priestley_taylor"]=pyet.priestley_taylor(**args)
        result.append(pd.DataFrame(dict(station=k,**m),index=d.index))
    pd.concat(result).to_csv(OUT/"combination.csv",index_label="date")


def empirical():
    result=[]
    for k,d,lat,elev in stations():
        m=dict(makkink=pyet.makkink(d.tmean,d.rs,elevation=elev),turc=pyet.turc(d.tmean,d.rs,d.rh),
               hargreaves=pyet.hargreaves(d.tmean,d.tmax,d.tmin,lat),
               oudin=pyet.oudin(d.tmean,lat),hamon=pyet.hamon(d.tmean,lat))
        result.append(pd.DataFrame(dict(station=k,**m),index=d.index))
    pd.concat(result).to_csv(OUT/"empirical.csv",index_label="date")


def sensitivity():
    result=[]
    for k,d,lat,elev in stations():
        m={}
        for scenario,warm,co2 in (("baseline",0,380),("warm_constant",2,380),("warm_elevated",2,580)):
            m[scenario]=pyet.pm(**drivers(d,lat,elev,warm),wind=d.wind,co2=co2)
        result.append(pd.DataFrame(dict(station=k,**m),index=d.index))
    pd.concat(result).to_csv(OUT/"sensitivity.csv",index_label="date")


def reference():
    # Bangkok example 17, independently tabulated by NCAR.
    # Use the worked net radiation and heat flux, not a recomputation from sunshine.
    index=pd.DatetimeIndex(["2025-04-15"])
    t=pd.Series([30.2],index=index)
    out=pyet.pm_fao56(t,wind=2.,tmax=34.8,tmin=25.6,rn=14.33,g=.14,pressure=101.222,ea=2.85)
    write("reference",dict(name="FAO-56 Chapter 4 Bangkok example 17, NCAR intermediate radiation",
                           expected_mm_per_day=5.72,computed_mm_per_day=float(np.asarray(out)[0])))


def report():
    a=pd.read_csv(OUT/"combination.csv")
    b=pd.read_csv(OUT/"empirical.csv")
    s=pd.read_csv(OUT/"sensitivity.csv")
    d=a.merge(b,on=["date","station"],validate="one_to_one")
    names=[k for k in d if k not in ("date","station")]
    summary={}
    scenario={}
    for station,g in d.groupby("station",sort=False):
        ref=g.pm_fao56.to_numpy()
        summary[station]={name:dict(annual=float(g[name].sum()),
                                     correlation=float(np.corrcoef(g[name],ref)[0,1]),
                                     rmse=float(np.sqrt(np.mean((g[name]-ref)**2))),
                                     finite=bool(len(g)==365 and np.isfinite(g[name]).all())) for name in names}
        scenario[station]={key:float(s.loc[s.station==station,key].sum()) for key in ("baseline","warm_constant","warm_elevated")}
    ref=read("reference")
    checks=dict(annual=all(v["finite"] and 200<v["annual"]<2500 for st in summary.values() for v in st.values()),
                fao_asce=all(m["pm_asce"]["rmse"]<=.15 and m["pm_asce"]["correlation"]>=.999 for m in summary.values()),
                phase=all(v["correlation"]>=.85 for v in summary["graz"].values()),
                warming=all(v["warm_constant"]>v["baseline"] for v in scenario.values()),
                co2=all(v["warm_elevated"]<v["warm_constant"] for v in scenario.values()),
                fao_example=abs(ref["computed_mm_per_day"]-ref["expected_mm_per_day"])<=.03)
    write("results",dict(methods=summary,scenarios=scenario,reference=ref))
    write("validation",checks)
    d.to_csv(OUT/"daily.csv",index=False)


def render():
    r=read("results")
    daily=pd.read_csv(OUT/"daily.csv",parse_dates=["date"])
    fig,axes=plt.subplots(1,2,figsize=(12,4),layout="constrained",sharey=True)
    for ax,(station,g) in zip(axes,daily.groupby("station",sort=False)):
        q=g.drop(columns="station").set_index("date").resample("MS").mean()
        for name in q:
            ax.plot(np.arange(1,13),q[name],label=name,lw=2 if name=="pm_fao56" else 1)
        ax.set(title=station.capitalize()+"-like forcing",xlabel="Month",xticks=range(1,13))
    axes[0].set_ylabel("Mean PET (mm/day)")
    axes[1].legend(ncol=2,fontsize="small")
    fig.savefig(OUT/"seasonal.png",dpi=150)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4.5),layout="constrained")
    names=list(r["methods"]["graz"])
    x=np.arange(len(names))
    for i,(station,vals) in enumerate(r["methods"].items()):
        ax.bar(x+(i-.5)*.35,[vals[key]["annual"] for key in names],.35,label=station.capitalize())
    ax.set(xticks=x,xticklabels=names,ylabel="Annual PET (mm)")
    ax.tick_params(axis="x",rotation=35)
    ax.legend()
    fig.savefig(OUT/"methods.png",dpi=150)
    plt.close(fig)
    s=pd.read_csv(OUT/"sensitivity.csv",parse_dates=["date"])
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained",sharey=True)
    for ax,(station,g) in zip(axes,s.groupby("station",sort=False)):
        q=g.drop(columns="station").set_index("date").resample("MS").mean()
        for k,label in (("warm_constant","+2 °C, 380 ppm"),("warm_elevated","+2 °C, 580 ppm")):
            ax.plot(np.arange(1,13),q[k]-q.baseline,"o-",ms=3,label=label)
        ax.axhline(0,color="gray",ls=":")
        ax.set(title=station.capitalize()+"-like forcing",xlabel="Month",xticks=range(1,13))
        ax.legend()
    axes[0].set_ylabel("Change in mean PET (mm/day)")
    fig.savefig(OUT/"sensitivity.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    {f.__name__:f for f in (stage,combination,empirical,sensitivity,reference,report,render)}[sys.argv[1]]()
