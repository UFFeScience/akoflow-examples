"""Saturation and power/cooling cycle benchmarks in SI units."""
import csv
import json
import sys
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
from CoolProp.CoolProp import PropsSI as P

out=Path("outputs")
out.mkdir(exist_ok=True)


def save(n,x):
    (out/f"{n}.json").write_text(json.dumps(x,indent=2,allow_nan=False)+"\n")


def load(n):
    return json.loads((out/f"{n}.json").read_text())


def table(n,head,rows):
    with (out/f"{n}.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(head);w.writerows(rows)


def plot(f,n):
    f.savefig(out/f"{n}.png",dpi=145);plt.close(f)


def stage():
    save("grid",dict(saturation=["Water","R134a","CO2"],
                     rankine={"Water":{"pressures_bar":[10,20,40,80,120],"superheat_K":[25,75,125,175]},
                              "R245fa":{"pressures_bar":[4,7,10,15,20],"superheat_K":[5,15,25,35]}},
                     evaporating_C=[-15,-10,-5,0,5,10],condensing_C=[25,30,35,40,45],
                     condenser_K=303.15,turbine_efficiency=.85,pump_efficiency=.80,compressor_efficiency=.80))


def saturation(spec):
    rows=[];results={}
    f,axes=plt.subplots(1,3,figsize=(12,3.8),layout="constrained")
    for ax,fluid in zip(axes,spec["saturation"]):
        grid=np.linspace(P("Ttriple",fluid)+.2,.99*P("Tcrit",fluid),120)
        own=[];deltas=[];cc=[]
        for t in grid:
            props=[tuple(P(key,"T",t,"Q",q,fluid) for key in ("P","H","S","D")) for q in (0,1)]
            (p,hl,sl,dl),(_,hv,sv,dv)=props
            for h in (hl,.5*(hl+hv),hv):
                deltas.append(abs(P("T","P",p,"H",h,fluid)-t))
            t1=t+min(4.,.002*t)
            h1=P("H","T",t1,"P",p,fluid)
            deltas.append(abs(P("T","P",p,"H",h1,fluid)-t1))
            dt=min(.01,(t-P("Ttriple",fluid))/4)
            numeric=(P("P","T",t+dt,"Q",0,fluid)-P("P","T",t-dt,"Q",0,fluid))/(2*dt)
            analytic=(hv-hl)/(t*(1/dv-1/dl))
            cc.append(abs(numeric/analytic-1))
            own.append((t,p,hl,hv,sl,sv,hv-hl))
        a=np.array(own)
        assert np.isfinite(a).all() and np.isfinite(deltas).all() and np.isfinite(cc).all()
        ax.plot(a[:,4]/1000,a[:,0]-273.15,label="Liquid")
        ax.plot(a[:,5]/1000,a[:,0]-273.15,label="Vapor")
        ax.set(title=fluid,xlabel="Entropy (kJ/kg/K)",ylabel="Temperature (°C)")
        rows.extend((fluid,*r) for r in own)
        results[fluid]=dict(max_roundtrip_K=float(max(deltas)),max_clapeyron_relative_error=float(max(cc)),
            pressure_monotonic=bool(np.all(np.diff(a[:,1])>0)),latent_positive=bool(np.all(a[:,6]>0)),
            latent_decreasing=bool(np.all(np.diff(a[:,6])<0)))
    axes[0].legend()
    results["normal_water_boiling_K"]=P("T","P",101325,"Q",0,"Water")
    save("eos",results)
    table("saturation",["fluid","T_K","P_Pa","h_l","h_v","s_l","s_v","latent_J_kg"],rows)
    plot(f,"saturation")


def rankine(spec):
    rows=[];bounds=[];stats={}
    f,axes=plt.subplots(1,2,figsize=(10,3.7),layout="constrained")
    tlo=spec["condenser_K"]
    for ax,(fluid,grid) in zip(axes,spec["rankine"].items()):
        low=P("P","T",tlo,"Q",0,fluid)
        hi=P("H","T",tlo,"Q",0,fluid)
        si=P("S","T",tlo,"Q",0,fluid)
        actual=[]
        for dT in grid["superheat_K"]:
            curve=[]
            for bar in grid["pressures_bar"]:
                high=bar*1e5
                tmax=P("T","P",high,"Q",1,fluid)+dT
                h3=P("H","T",tmax,"P",high,fluid)
                s3=P("S","T",tmax,"P",high,fluid)
                h2s=P("H","P",high,"S",si,fluid)
                h4s=P("H","P",low,"S",s3,fluid)
                carnot=1-tlo/tmax
                for case,ep,et in (("ideal",1,1),("nonideal",spec["pump_efficiency"],spec["turbine_efficiency"])):
                    wp=(h2s-hi)/ep
                    wt=(h3-h4s)*et
                    efficiency=(wt-wp)/(h3-hi-wp)
                    rows.append((fluid,case,bar,dT,tmax,efficiency,(wt-wp)/1000,carnot))
                    bounds.append(0<efficiency<carnot)
                    if case=="nonideal":
                        curve.append(100*efficiency)
                        actual.append(efficiency)
            ax.plot(grid["pressures_bar"],curve,"o-",label=f"+{dT} K")
        ax.set(title=fluid,xlabel="Boiler pressure (bar)",ylabel="Nonideal efficiency (%)")
        ax.legend(title="Superheat")
        stats[fluid]=dict(max_nonideal_efficiency=float(max(actual)))
    save("rankine",dict(bounds=all(bounds),fluids=stats,points=len(rows)))
    table("rankine",["fluid","cycle","boiler_bar","superheat_K","t_max_K","efficiency","net_kJ_kg","carnot"],rows)
    plot(f,"rankine")


def refrigeration(spec):
    rows=[];bounds=[];trend=[];stats={}
    f,axes=plt.subplots(1,2,figsize=(10,3.7),layout="constrained")
    for ax,fluid in zip(axes,("R134a","CO2")):
        tcrit=P("Tcrit",fluid)
        skipped=0;actual=[]
        for ec in spec["evaporating_C"]:
            ev=ec+273.15
            hi=P("H","T",ev,"Q",1,fluid)
            si=P("S","T",ev,"Q",1,fluid)
            rho=P("D","T",ev,"Q",1,fluid)
            ccs=[];cops=[]
            for cc in spec["condensing_C"]:
                cond=cc+273.15
                if cond>=tcrit:
                    skipped+=1
                    rows.append((fluid,ec,cc,"above_critical","","","",""))
                    continue
                cp=P("P","T",cond,"Q",0,fluid)
                hl=P("H","T",cond,"Q",0,fluid)
                h2s=P("H","P",cp,"S",si,fluid)
                h2=hi+(h2s-hi)/spec["compressor_efficiency"]
                cop=(hi-hl)/(h2-hi)
                carnot=ev/(cond-ev)
                discharge=P("T","P",cp,"H",h2,fluid)-273.15
                bounds.append(0<cop<carnot)
                rows.append((fluid,ec,cc,"ok",cop,carnot,discharge,(hi-hl)*rho/1000))
                ccs.append(cc);cops.append(cop)
            trend.append(all(b<a for a,b in zip(cops,cops[1:])))
            actual.extend(cops)
            ax.plot(ccs,cops,"o-",label=f"{ec} °C")
        ax.set(title=fluid,xlabel="Condensing temperature (°C)",ylabel="Cooling COP")
        ax.legend(title="Evaporator",ncols=2)
        stats[fluid]=dict(min_cop=float(min(actual)),max_cop=float(max(actual)),above_critical_skipped=skipped,computed=len(actual))
    save("refrigeration",dict(bounds=all(bounds),decreasing=all(trend),fluids=stats))
    table("refrigeration",["fluid","evap_C","cond_C","status","COP","carnot","discharge_C","volumetric_kJ_m3"],rows)
    plot(f,"refrigeration")


def report():
    e,r,c=map(load,("eos","rankine","refrigeration"))
    fluid=[e[n] for n in ("Water","R134a","CO2")]
    checks=dict(roundtrip=all(x["max_roundtrip_K"]<=1e-6 for x in fluid),
        sat_pressure=all(x["pressure_monotonic"] for x in fluid),latent_positive=all(x["latent_positive"] for x in fluid),
        latent_decreasing=all(x["latent_decreasing"] for x in fluid),
        clapeyron=all(x["max_clapeyron_relative_error"]<.005 for x in fluid),
        boiling_anchor=abs(e["normal_water_boiling_K"]-373.124)<=.01,rankine_carnot=r["bounds"],
        refrigeration_carnot=c["bounds"],refrigeration_monotonic=c["decreasing"])
    save("validation",checks);save("results",dict(eos=e,rankine=r,refrigeration=c))
    table("summary",["check","passed"],checks.items())


mode=sys.argv[1]
if mode=="stage":stage()
elif mode=="report":report()
else:{"saturation":saturation,"rankine":rankine,"refrigeration":refrigeration}[mode](load("grid"))
