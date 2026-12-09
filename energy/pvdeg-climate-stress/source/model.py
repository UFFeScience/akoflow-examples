"""Synthetic weather and PVDeg exposure benchmark, one command per activity."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
CLIMATES = ("hot-arid", "hot-humid", "temperate")
OFFSETS = (0, 5, 10)
SCALES = (0.5, 1.0, 1.3)
def emit(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2) + "\n")
def read(name):
    return pd.read_csv(OUT / name)

def stage():
    t = np.arange(8760)
    hour, day = t % 24, t // 24
    sun = np.maximum(np.cos((hour - 12) * np.pi / 12), 0)
    sun[(hour <= 6) | (hour >= 18)] = 0
    season = np.cos(2 * np.pi * (day - 200) / 365)
    cycle = np.cos((hour - 15) * np.pi / 12)
    rng = np.random.default_rng(20261209)
    for name, temp, rh, amplitude, peak in zip(CLIMATES, (32, 29, 14),
                                               (34, 80, 63), (6, 3, 11),
                                               (1000, 780, 690)):
        pd.DataFrame(dict(hour=t, temp_air=temp + amplitude * season + 5 * cycle,
                          relative_humidity=np.clip(rh - 8 * cycle + rng.normal(0, 3, len(t)), 0, 100),
                          poa_global=peak * sun * (0.85 + 0.15 * season),
                          wind_speed=np.full(len(t), 2.0))).to_csv(OUT / f"{name}.csv", index=False)

def calculate(w, dt=0, scale=1):
    from pvdeg import degradation, humidity, temperature
    w = w.assign(temp_air=w.temp_air + dt,
                 relative_humidity=(w.relative_humidity * scale).clip(0, 100))
    poa = w[["poa_global"]]
    module = temperature.module(w, {"wind_height": 10}, poa=poa)
    surface = humidity.surface_relative(w.relative_humidity, w.temp_air, module).clip(0, 100)
    score = degradation.arrhenius(temperature=module, RH=surface / 100,
                                   irradiance=w.poa_global / 1000,
                                   elapsed_time=pd.Series(1.0, index=w.index),
                                   Ro=1., Ea=45., n=1., p=0.5)
    return dict(exposure=float(score), mean_module_c=float(module.mean()),
                peak_module_c=float(module.max()), mean_surface_rh_pct=float(surface.mean()))

def branch(sweep):
    rows = []
    for name in CLIMATES:
        w = read(f"{name}.csv")
        for dt in OFFSETS if sweep else (0,):
            for scale in SCALES if sweep else (1.,):
                rows.append(dict(climate=name, offset_c=dt, rh_scale=scale,
                                 **calculate(w, dt, scale)))
    table = pd.DataFrame(rows)
    if sweep:
        base = table[table.offset_c.eq(0) & table.rh_scale.eq(1.)].set_index("climate").exposure
        table["vs_base"] = table.exposure / table.climate.map(base)
    table.to_csv(OUT / ("sweep.csv" if sweep else "baseline.csv"), index=False)

def control():
    dark = read("hot-arid.csv").assign(temp_air=25., relative_humidity=0., poa_global=0.)
    emit("null.json", calculate(dark))

def report():
    b = read("baseline.csv").set_index("climate").exposure
    s = read("sweep.csv")
    null = json.loads((OUT / "null.json").read_text())
    checks = {
        "temperature_monotone": bool(s.groupby(["climate","rh_scale"]).exposure.apply(
            lambda x: (x.diff().iloc[1:] > 0).all()).all()),
        "both_hot_climates_above_temperate": bool((b.loc[list(CLIMATES[:2])] > b["temperate"]).all()),
        "zero_dark_dry_exposure": abs(null["exposure"]) < 1e-12,
        "positive_finite_scores": bool((s.exposure.gt(0) & np.isfinite(s.exposure)).all()),
    }
    emit("validation.json", dict(checks=checks, baseline=b.to_dict(), null=null))
    (OUT / "validation-report.md").write_text("# PVDeg validation\n\n" + "\n".join(
        f"- {key}: {'PASS' if value else 'MISS'}" for key, value in checks.items()) + "\n")

def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True, layout="constrained")
    for name in CLIMATES:
        w = read(f"{name}.csv").iloc[24*195:24*202]
        for ax, col, label in zip(axes, ("temp_air","relative_humidity","poa_global"),
                                  ("Air temperature (°C)", "Relative humidity (%)", "POA (W/m²)")):
            ax.plot((w.hour - w.hour.iloc[0])/24, w[col], label=name)
            ax.set_ylabel(label)
    axes[0].legend(ncol=3)
    axes[0].set_title("Synthetic climate inputs | seven midsummer days")
    axes[-1].set_xlabel("Days since window start")
    fig.savefig(OUT / "weather.png", dpi=145)
    plt.close(fig)
    s = read("sweep.csv")
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.6), layout="constrained", sharey=True)
    for ax, name in zip(axes, CLIMATES):
        a = s[s.climate.eq(name)].pivot(index="rh_scale", columns="offset_c", values="vs_base")
        im = ax.imshow(a, vmin=s.vs_base.min(), vmax=s.vs_base.max(), cmap="cividis", aspect="auto")
        ax.set(title=name, xticks=range(3), xticklabels=a.columns, xlabel="Air temperature offset (°C)",
               yticks=range(3), yticklabels=a.index)
        for i,j in np.ndindex(a.shape):
            value = a.iloc[i,j]
            ax.text(j,i,f"{value:.2f}×",ha="center",va="center",
                    color="black" if im.norm(value)>0.56 else "white")
    axes[0].set_ylabel("Ambient RH multiplier")
    fig.colorbar(im, ax=axes, label="Exposure / same-climate baseline")
    fig.savefig(OUT / "sensitivity.png", dpi=145)
    plt.close(fig)
    b = read("baseline.csv")
    fig, ax = plt.subplots(figsize=(6, 3.5), layout="constrained")
    ax.bar(b.climate, b.exposure / b.exposure.iloc[-1], color=["#c17f25","#277e8d","#7587aa"])
    ax.set(ylabel="Exposure / temperate exposure", title="Modeled annual climate exposure")
    fig.savefig(OUT / "baseline.png", dpi=145)

{"stage":stage, "baseline":lambda:branch(False), "sweep":lambda:branch(True),
 "control":control, "report":report, "render":render}[sys.argv[1]]()
