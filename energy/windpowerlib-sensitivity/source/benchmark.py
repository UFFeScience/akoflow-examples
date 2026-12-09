"""A synthetic, hourly wind-energy sensitivity benchmark."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from windpowerlib import ModelChain, TurbineClusterModelChain, WindFarm, WindTurbine

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
N = 8760
SEED = 20260402
TYPE = "E-126/4200"
HUB = 135
GROUPS = ("extrapolation", "density", "farm")


def stage():
    rng = np.random.default_rng(SEED)
    h = np.arange(N)
    winter = np.cos(2*np.pi*(h-360)/N)
    raw = rng.weibull(2.2, N)
    correlated = .55*raw + .30*np.roll(raw, 1) + .15*np.roll(raw, 2)
    rough = .11 + .025*np.sin(2*np.pi*h/N)
    wind10 = np.maximum(.1, (1+.15*winter)*(1.9+4.4*correlated)
                        + .5*np.sin(2*np.pi*h/24))
    wind80 = wind10*np.log(80/rough)/np.log(10/rough)*(1+.035*np.sin(h/78))
    temp = 281-13*winter+2.5*np.sin(2*np.pi*h/24)
    df = pd.DataFrame({("wind_speed", 10):wind10, ("wind_speed", 80):wind80,
                       ("temperature", 2):temp, ("pressure", 0):101325+900*winter,
                       ("roughness_length", 0):rough},
                      index=pd.date_range("2025-01-01", periods=N, freq="h", tz="UTC"))
    df.to_csv(OUT/"weather.csv")
    turbines = [WindTurbine(turbine_type=TYPE, hub_height=HUB),
                WindTurbine(turbine_type="V90/2000", hub_height=80)]
    (OUT/"turbines.json").write_text(json.dumps([
        dict(type=t.turbine_type, hub_m=t.hub_height, nominal_W=t.nominal_power)
        for t in turbines], indent=2))


def weather():
    w = pd.read_csv(OUT/"weather.csv", index_col=0, header=[0,1], parse_dates=True)
    w.columns = pd.MultiIndex.from_tuples((key, int(h)) for key,h in w.columns)
    return w


def benchmark(name):
    w = weather()
    turbine = WindTurbine(turbine_type=TYPE, hub_height=HUB)
    out = pd.DataFrame(index=w.index)
    if name == "extrapolation":
        for model in ("logarithmic", "hellman", "interpolation_extrapolation"):
            chain = ModelChain(turbine, wind_speed_model=model).run_model(w)
            out[model] = chain.power_output
            out[model+"_wind"] = chain.wind_speed_hub(w)
        rough = w[("roughness_length",0)]
        out["analytical_wind"] = w[("wind_speed",80)]*np.log(HUB/rough)/np.log(80/rough)
    elif name == "density":
        for key, valid, model in [("uncorrected",False,"barometric"),
                                  ("barometric",True,"barometric"),
                                  ("ideal_gas",True,"ideal_gas")]:
            chain = ModelChain(turbine, density_correction=valid, density_model=model).run_model(w)
            out[key] = chain.power_output
            if valid:
                out[model+"_rho"] = chain.density_hub(w)
        out["hub_wind"] = chain.wind_speed_hub(w)
    else:
        v90 = WindTurbine(turbine_type="V90/2000", hub_height=80)
        for key, wake, smooth in [("unwaked",None,False), ("dena","dena_mean",False),
                                  ("smooth","dena_mean",True)]:
            fleet = pd.DataFrame({"wind_turbine":[turbine,v90], "number_of_turbines":[3,2]})
            farm = WindFarm(wind_turbine_fleet=fleet, name="Five-turbine benchmark")
            chain = TurbineClusterModelChain(farm, wake_losses_model=wake, smoothing=smooth)
            out[key] = chain.run_model(w).power_output
        out["individual_sum"] = 3*ModelChain(turbine).run_model(w).power_output + 2*ModelChain(v90).run_model(w).power_output
    out.to_csv(OUT/(name+".csv"))


def load(group):
    return pd.read_csv(OUT/(group+".csv"), index_col=0, parse_dates=True)


def validate():
    e,d,f = [load(name) for name in GROUPS]
    weather_data=weather()
    singles = ["logarithmic","hellman","interpolation_extrapolation"]
    densities = ["uncorrected","barometric","ideal_gas"]
    farms = ["unwaked","dena","smooth","individual_sum"]
    rows=[]
    for branch, data, models, rated in [
            ("extrapolation",e,singles,4.2e6), ("density",d,densities,4.2e6),
            ("farm",f,farms,16.6e6)]:
        for label in models:
            series=data[label]
            rows.append(dict(branch=branch,model=label,aep_mwh=series.sum()/1e6,
                capacity_factor=series.mean()/rated,ramp_std_mw=series.diff().std()/1e6,
                bounded=bool(len(series)==N and np.isfinite(series).all()
                             and series.min()>=-1e-6 and series.max()<=rated+1e-6)))
    summary=pd.DataFrame(rows)
    summary.to_csv(OUT/"summary.csv",index=False)
    qual=(d.barometric_rho>1.225)&d.hub_wind.between(4,10)&d.index.month.isin([12,1,2])
    monotonic=(d.barometric[qual]>d.uncorrected[qual]).mean() if qual.any() else 0.
    error=abs(e.logarithmic_wind-e.analytical_wind).max()
    wake=1-f.dena.sum()/f.unwaked.sum()
    wake_individual=1-f.dena.sum()/f.individual_sum.sum()
    ratio=f.smooth.diff().std()/f.dena.diff().std()
    checks=dict(bounds=summary.bounded.all(), log_profile=error<=1e-10,
                winter_density=monotonic>=.99, wake_loss=.03<=wake_individual<=.25 and wake>0,
                ramp_attenuation=ratio<1, weather_hours=len(weather_data)==N)
    (OUT/"validation.json").write_text(json.dumps(dict(
        checks={k:bool(v) for k,v in checks.items()}, log_error_m_s=error,
        winter_qualifying_hours=int(qual.sum()), winter_positive_fraction=monotonic,
        wake_loss_vs_farm=wake, wake_loss_vs_individual_sum=wake_individual,
        smooth_to_wake_ramp_std=ratio), indent=2, allow_nan=False))


def render():
    w=weather()
    e,d,f=[load(name) for name in GROUPS]
    def plot(name, left, right):
        fig, axes=plt.subplots(1,2,figsize=(11,4),layout="constrained")
        left(axes[0]); right(axes[1])
        for ax in axes:
            ax.grid(alpha=.2)
        fig.savefig(OUT/(name+".png"),dpi=150)
        plt.close(fig)
    def monthly(ax, data, models):
        sub=data[models].resample("MS").sum()/1e6
        for label in models:
            ax.plot(range(1,13),sub[label],label=label,marker=".",lw=1)
        ax.set(xlabel="Month",ylabel="Simulated energy (MWh)",xticks=range(1,13))
        ax.legend(fontsize=8)
    def forcing(ax):
        for h in [10,80]:
            ax.plot(w.index[:120],w[("wind_speed",h)].iloc[:120],label=f"{h} m")
        ax.set(title="First five days of synthetic forcing",ylabel="Wind speed (m/s)")
        ax.tick_params(axis="x",rotation=25); ax.legend()
    def density(ax):
        for label in ["uncorrected","barometric","ideal_gas"]:
            ax.scatter(d.hub_wind.iloc[::8],d[label].iloc[::8]/1e6,s=3,label=label,alpha=.5)
        ax.set(xlabel="Hub-height wind (m/s)",ylabel="Power (MW)"); ax.legend()
    def ramps(ax):
        for label in ["unwaked","dena","smooth"]:
            ax.hist(f[label].diff().dropna()/1e6,bins=np.linspace(-17,17,66),
                    histtype="step",label=label,log=True)
        ax.set(xlabel="Hourly power change (MW)",ylabel="Event count"); ax.legend()
    plot("extrapolation",forcing,lambda ax:monthly(ax,e,["logarithmic","hellman","interpolation_extrapolation"]))
    plot("density",density,lambda ax:monthly(ax,d,["uncorrected","barometric","ideal_gas"]))
    plot("farm",lambda ax:monthly(ax,f,["unwaked","dena","smooth"]),ramps)


step=sys.argv[1]
if step in GROUPS:
    benchmark(step)
else:
    {"stage":stage,"validate":validate,"render":render}[step]()
