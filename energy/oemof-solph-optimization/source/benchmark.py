"""Synthetic weekly energy-system optimization using solph and HiGHS."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from oemof import solph
from pyomo.environ import value

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
N=168
BAT=10.
PMAX=12.
PMIN=.4
C=solph.components
F=solph.Flow


def write(name,obj):
    (OUT/(name+".json")).write_text(json.dumps(obj,indent=2,allow_nan=False))


def read(name):
    return json.loads((OUT/(name+".json")).read_text())


def stage():
    rng=np.random.default_rng(42)
    hour=np.arange(N)%24
    daily=np.cos(2*np.pi*(hour-19)/24)
    wind_noise=rng.normal(0,.06,N)
    wind=.41+.15*np.sin(np.arange(N)*.15)+.65*wind_noise+.35*np.roll(wind_noise,1)
    data=pd.DataFrame(dict(electricity=8+3*daily+rng.uniform(-.35,.35,N),
        heat=7+1.6*np.cos(2*np.pi*(hour-5)/24), pv=np.maximum(0,np.sin(np.pi*(hour-6)/12)),
        wind=np.clip(wind,.12,.8),price=60+32*daily))
    data.to_csv(OUT/"inputs.csv",index=False)
    write("parameters",dict(seed=42,hours=N,battery_mwh=BAT,battery_mw=5,
        fleet_max_mw=PMAX,thermal_min_share=PMIN,startup_eur=200,
        carbon_prices=[30,150],gas_emission_t_per_mwh_fuel=.202,heat_pump_cop=3.))
    # Every branch constructs its own model from these common synthetic data.


def base(d):
    es=solph.EnergySystem(timeindex=pd.date_range("2025-01-06",periods=N+1,freq="h"),
                         infer_last_interval=False)
    eb=solph.Bus(label="electricity")
    demand=C.Sink(label="electricity demand",inputs={eb:F(nominal_capacity=1,fix=d.electricity.to_numpy())})
    es.add(eb,demand)
    return es,eb


def solve(es,relax=False):
    m=solph.Model(es)
    if relax:
        m.relax_problem()
    m.solve(solver="highs",cmdline_options={"threads":1,"mip_rel_gap":1e-5})
    return m


def flow(m,a,b):
    return np.array([value(m.flow[a,b,t]) for t in m.TIMESTEPS])


def dispatch(d):
    rows={}
    for allowed in (False,True):
        es,eb=base(d)
        imp=C.Source(label="market",outputs={eb:F(variable_costs=d.price.to_numpy())})
        pv=C.Source(label="solar",outputs={eb:F(nominal_capacity=7,maximum=d.pv.to_numpy())})
        wind=C.Source(label="wind",outputs={eb:F(nominal_capacity=5,maximum=d.wind.to_numpy())})
        es.add(imp,pv,wind)
        if allowed:
            bat=C.GenericStorage(label="battery",nominal_capacity=BAT,initial_storage_level=0,
                inputs={eb:F(nominal_capacity=5)},outputs={eb:F(nominal_capacity=5)},
                inflow_conversion_factor=.95,outflow_conversion_factor=.95,balanced=True)
            es.add(bat)
        m=solve(es)
        col=pd.DataFrame(dict(market=flow(m,imp,eb),pv=flow(m,pv,eb),wind=flow(m,wind,eb),
                              demand=d.electricity,charge=np.zeros(N),discharge=np.zeros(N)))
        soc=np.zeros(N+1)
        if allowed:
            soc=np.array([value(m.GenericStorageBlock.storage_content[bat,t]) for t in m.TIMEPOINTS])
            col["charge"]=flow(m,eb,bat);col["discharge"]=flow(m,bat,eb)
        col["soc_end"]=soc[1:]
        residual=col.market+col.pv+col.wind+col.discharge-col.demand-col.charge
        key="battery" if allowed else "no_battery"
        rows[key]=dict(cost=float(value(m.objective)),balance_max=float(abs(residual).max()),
                       soc_min=float(soc.min()),soc_max=float(soc.max()))
        col.to_csv(OUT/(key+".csv"),index=False)
    write("dispatch",rows)


def commitment(d):
    rows={}
    for relax in (False,True):
        es,eb=base(d)
        thermal=C.Source(label="thermal",outputs={eb:F(
            nominal_capacity=PMAX,minimum=PMIN,variable_costs=32,
            nonconvex=solph.NonConvex(startup_costs=200,initial_status=0))})
        market=C.Source(label="market",outputs={eb:F(variable_costs=d.price.to_numpy())})
        solar=C.Source(label="solar",outputs={eb:F(nominal_capacity=9,maximum=d.pv.to_numpy())})
        es.add(thermal,market,solar)
        m=solve(es,relax=relax)
        output=flow(m,thermal,eb)
        status=np.array([value(m.NonConvexFlowBlock.status[thermal,eb,t]) for t in m.TIMESTEPS])
        result=m.solver_return
        obj=float(value(m.objective))
        bound=result.best_objective_bound
        gap=abs(obj-bound)/abs(obj) if bound is not None and np.isfinite(bound) else None
        key="relaxation" if relax else "milp"
        rows[key]=dict(cost=obj,gap=gap,termination=result.termination_condition.name,
          binary_error=float(np.max(abs(status-np.round(status)))),
          violation=float(np.maximum.reduce([np.zeros(N),PMAX*PMIN*status-output,output-PMAX*status]).max()))
        pd.DataFrame(dict(thermal=output,status=status,market=flow(m,market,eb),
                     demand=d.electricity)).to_csv(OUT/(key+".csv"),index=False)
    write("commitment",rows)


def investment(d):
    rows={}
    for carbon in (30,150):
        es,eb=base(d)
        hb=solph.Bus(label="heat");gas=solph.Bus(label="gas")
        fuel=C.Source(label="gas supply",outputs={gas:F(variable_costs=22+.202*carbon)})
        heat=C.Sink(label="heat demand",inputs={hb:F(nominal_capacity=1,fix=d.heat.to_numpy())})
        # Existing gas firming assets provide feasibility independent of investment.
        turbine=C.Converter(label="firm gas power",inputs={gas:F()},
           outputs={eb:F()},conversion_factors={eb:.5})
        boiler=C.Converter(label="gas boiler",inputs={gas:F()},
           outputs={hb:F()},conversion_factors={hb:.9})
        pv=C.Source(label="PV",outputs={eb:F(nominal_capacity=solph.Investment(ep_costs=1450,maximum=40),
                                         maximum=d.pv.to_numpy())})
        wind=C.Source(label="Wind",outputs={eb:F(nominal_capacity=solph.Investment(ep_costs=2800,maximum=40),
                                             maximum=d.wind.to_numpy())})
        hp=C.Converter(label="Heat pump",inputs={eb:F()},outputs={hb:F(
            nominal_capacity=solph.Investment(ep_costs=650,maximum=16))},conversion_factors={hb:3.})
        chp=C.Converter(label="CHP",inputs={gas:F()},outputs={eb:F(
            nominal_capacity=solph.Investment(ep_costs=1200,maximum=16)),hb:F()},
            conversion_factors={eb:.38,hb:.5})
        tank=C.GenericStorage(label="Thermal storage",nominal_capacity=solph.Investment(ep_costs=45,maximum=70),
             inputs={hb:F(nominal_capacity=10)},outputs={hb:F(nominal_capacity=10)},
             inflow_conversion_factor=.97,outflow_conversion_factor=.97,balanced=True,loss_rate=.002)
        es.add(hb,gas,fuel,heat,turbine,boiler,pv,wind,hp,chp,tank)
        m=solve(es)
        cap={str(a.label):float(value(m.InvestmentFlowBlock.invest[a,b,0]))
             for a,b in [(pv,eb),(wind,eb),(hp,hb),(chp,eb)]}
        cap["Thermal storage"]=float(value(m.GenericInvestmentStorageBlock.invest[tank,0]))
        rows[str(carbon)]=dict(cost=float(value(m.objective)),capacities=cap,
                              emissions=float(.202*flow(m,fuel,gas).sum()))
    write("investment",rows)


def report():
    a,b,c=[read(s) for s in ("dispatch","commitment","investment")]
    batt=a["battery"];mip=b["milp"];lo,hi=c["30"],c["150"]
    clean=lambda d:sum(d["capacities"][k] for k in ("PV","Wind","Heat pump"))
    checks=dict(balance=max(q["balance_max"] for q in a.values())<=1e-6,
        storage=batt["soc_min"]>=-1e-6 and batt["soc_max"]<=BAT+1e-6,
        storage_saving=batt["cost"]<a["no_battery"]["cost"],
        milp_feasible=mip["termination"]=="optimal" and mip["gap"] is not None and
            mip["gap"]<=1e-4 and max(mip["binary_error"],mip["violation"])<=1e-6,
        integrality_premium=mip["cost"]>=b["relaxation"]["cost"]-1e-6,
        emissions=hi["emissions"]<=.85*lo["emissions"],
        clean_capacity=clean(hi)>=clean(lo)-1e-9)
    write("validation",dict(checks=checks,dispatch=a,commitment=b,investment=c))


def render():
    d=pd.read_csv(OUT/"inputs.csv")
    fig,ax=plt.subplots(1,2,figsize=(11,4),layout="constrained")
    ax[0].plot(d.electricity,label="Electricity load")
    ax[0].plot(d.heat,label="Heat load");ax[0].legend();ax[0].set(xlabel="Hour",ylabel="MW")
    ax[1].plot(d.pv,label="Solar");ax[1].plot(d.wind,label="Wind")
    ax[1].legend();ax[1].set(xlabel="Hour",ylabel="Capacity factor")
    fig.savefig(OUT/"inputs.png",dpi=150);plt.close(fig)
    x=pd.read_csv(OUT/"battery.csv"); y=pd.read_csv(OUT/"milp.csv")
    fig,ax=plt.subplots(2,1,figsize=(11,6),layout="constrained")
    t=np.arange(72)
    ax[0].stackplot(t,*[x[k].iloc[:72] for k in ("pv","wind","market","discharge")],labels=["PV","Wind","Market","Battery discharge"])
    ax[0].plot(t,x.demand.iloc[:72],color="black",label="Demand")
    ax[0].plot(t,x.soc_end.iloc[:72],ls="--",color="purple",label="Battery SOC (MWh)")
    ax[0].set(ylabel="Dispatch (MW)");ax[0].legend(ncols=3,fontsize=8)
    ax[1].step(t,y.thermal.iloc[:72],where="mid",label="Thermal dispatch")
    ax[1].step(t,PMIN*PMAX*y.status.iloc[:72],where="mid",label="Conditional minimum")
    ax[1].set(xlabel="Hour",ylabel="MW");ax[1].legend()
    fig.savefig(OUT/"dispatch.png",dpi=150);plt.close(fig)
    rows=read("investment");keys=list(rows["30"]["capacities"]);t=np.arange(len(keys))
    fig,ax=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for j,(price,a) in enumerate(rows.items()):
        ax[0].bar(t+.33*j,[a["capacities"][k] for k in keys],width=.32,label=f"€{price}/t")
    ax[0].set(xticks=t+.165,xticklabels=keys,ylabel="Installed MW or MWh (thermal storage)")
    ax[0].tick_params(axis="x",rotation=25);ax[0].legend()
    ax[1].bar(rows.keys(),[q["emissions"] for q in rows.values()])
    ax[1].set(xlabel="Carbon price (€/t)",ylabel="Weekly emissions (t CO₂)")
    fig.savefig(OUT/"investment.png",dpi=150)


step=sys.argv[1]
if step in ("dispatch","commitment","investment"):
    {"dispatch":dispatch,"commitment":commitment,"investment":investment}[step](pd.read_csv(OUT/"inputs.csv"))
else:
    {"stage":stage,"report":report,"render":render}[step]()
