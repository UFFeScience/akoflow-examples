# Study scripts: MIT-style workflow glue. RAMP (rampdemand 0.5.2) is EUPL-1.2 and used unmodified as a dependency.
"""RAMP stochastic household-demand study. All inputs are synthetic (seed 42)."""
import csv
import hashlib
import json
import random
import os
import sys
import tarfile
import time
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 42
DAYS = 30
NS = (5, 20, 50, 100)
RTS = (0.0, 0.1, 0.2, 0.4)
RT_DEFAULT = 0.2
N_VAR = 50
N_NULL = 20
# name, number, power W, windows (minutes of day), func_time min, func_cycle min
APPLIANCES = (
    ("led-lighting", 4, 7.0, ([330, 480], [1080, 1380]), 240, 10),
    ("mobile-charger", 2, 5.0, ([1080, 1320],), 180, 30),
    ("radio-tv", 1, 70.0, ([1100, 1400],), 180, 60),
    ("fridge-fan", 1, 120.0, ([0, 1440],), 480, 20),
)


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as handle:
        return list(csv.DictReader(handle))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def simulate(n_house, rt, seed, power_scale=1.0):
    """Return load array (DAYS, 1440) in W for n_house identical stochastic households."""
    from ramp.core.core import User, UseCase

    random.seed(seed)
    np.random.seed(seed)
    user = User(user_name="household", num_users=n_house)
    for name, number, power, windows, func_time, cycle in APPLIANCES:
        app = user.add_appliance(name=name, number=number, power=power * power_scale, num_windows=len(windows),
                                 func_time=func_time, func_cycle=cycle)
        app.windows(**{f"window_{i + 1}": w for i, w in enumerate(windows)}, random_var_w=rt)
    case = UseCase(users=[user], date_start="2024-01-01", date_end="2024-01-30", random_seed=seed)
    flat = np.asarray(case.generate_daily_load_profiles(flat=True), dtype=float)
    assert flat.size == DAYS * 1440, flat.size
    return flat.reshape(DAYS, 1440)


def run_metrics(load, n_house):
    flat = load.ravel()
    mean = flat.mean()
    par = float(flat.max() / mean) if mean > 0 else float("nan")
    daily_wh = load.sum(axis=1) / 60.0
    return {"peak_w": float(flat.max()), "mean_w": float(mean), "par": par,
            "daily_kwh_mean": float(daily_wh.mean() / 1000), "daily_kwh_std": float(daily_wh.std(ddof=1) / 1000),
            "kwh_per_household_day": float(daily_wh.mean() / 1000 / n_house),
            "p95_w": float(np.percentile(flat, 95)), "load_std_w": float(flat.std()),
            "coincidence_factor": float(flat.max() / (n_house * sum(a[1] * a[2] for a in APPLIANCES))),
            "total_wh": float(daily_wh.sum())}


METRIC_KEYS = ["peak_w", "mean_w", "par", "daily_kwh_mean", "daily_kwh_std", "kwh_per_household_day", "p95_w",
               "load_std_w", "coincidence_factor", "total_wh"]


# ----------------------------------------------------------------- activities
def prepare():
    spec = {"seed": SEED, "days": DAYS, "resolution_minutes": 1, "data_origin": "synthetic",
            "appliances": [{"name": a[0], "number": a[1], "power_w": a[2], "windows": a[3], "func_time_min": a[4],
                            "func_cycle_min": a[5]} for a in APPLIANCES],
            "aggregation": {"n_households": list(NS), "r_t": RT_DEFAULT},
            "variability": {"n_households": N_VAR, "r_t": list(RTS)},
            "null": {"n_households": N_NULL, "power_scale": 0.0, "r_t": RT_DEFAULT}}
    (OUT / "scenario-spec.json").write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n")
    write_csv("appliances.csv", ["name", "number", "power_w", "windows", "func_time_min", "func_cycle_min", "data_origin"],
              [[a[0], a[1], a[2], ";".join(f"{w[0]}-{w[1]}" for w in a[3]), a[4], a[5], "synthetic"] for a in APPLIANCES])


def aggregation():
    rows, prof = [], []
    timing = []
    for k, n in enumerate(NS):
        t = time.perf_counter()
        load = simulate(n, RT_DEFAULT, SEED + k)
        timing.append(["aggregation", n, RT_DEFAULT, round(time.perf_counter() - t, 3)])
        m = run_metrics(load, n)
        rows.append([n, RT_DEFAULT, *[f"{m[key]:.9g}" for key in METRIC_KEYS]])
        hourly = load.reshape(DAYS, 24, 60).mean(axis=2) / n  # W per household
        for h in range(24):
            prof.append([n, h, f"{hourly[:, h].mean():.9g}", f"{np.percentile(hourly[:, h], 5):.9g}",
                         f"{np.percentile(hourly[:, h], 95):.9g}"])
    write_csv("aggregation-metrics.csv", ["n_households", "r_t", *METRIC_KEYS], rows)
    write_csv("aggregation-hourly-profile.csv", ["n_households", "hour", "mean_w_per_household", "p05_w_per_household",
                                                  "p95_w_per_household"], prof)
    write_csv("timings-aggregation.csv", ["branch", "n_households", "r_t", "seconds"], timing)


def variability():
    rows, prof, timing = [], [], []
    for k, rt in enumerate(RTS):
        t = time.perf_counter()
        load = simulate(N_VAR, rt, SEED + 100 + k)
        timing.append(["variability", N_VAR, rt, round(time.perf_counter() - t, 3)])
        m = run_metrics(load, N_VAR)
        rows.append([N_VAR, rt, *[f"{m[key]:.9g}" for key in METRIC_KEYS]])
        hourly = load.reshape(DAYS, 24, 60).mean(axis=2) / N_VAR
        for h in range(24):
            prof.append([rt, h, f"{hourly[:, h].mean():.9g}", f"{np.percentile(hourly[:, h], 5):.9g}",
                         f"{np.percentile(hourly[:, h], 95):.9g}"])
    write_csv("variability-metrics.csv", ["n_households", "r_t", *METRIC_KEYS], rows)
    write_csv("variability-hourly-profile.csv", ["r_t", "hour", "mean_w_per_household", "p05_w_per_household",
                                                  "p95_w_per_household"], prof)
    write_csv("timings-variability.csv", ["branch", "n_households", "r_t", "seconds"], timing)


def null_control():
    t = time.perf_counter()
    load = simulate(N_NULL, RT_DEFAULT, SEED + 200, power_scale=0.0)
    write_csv("null-control.csv", ["n_households", "appliance_power_w", "max_abs_load_w", "total_energy_wh", "steps"],
              [[N_NULL, 0.0, f"{np.abs(load).max():.3e}", f"{load.sum() / 60.0:.3e}", load.size]])
    write_csv("timings-null.csv", ["branch", "n_households", "r_t", "seconds"],
              [["null", N_NULL, RT_DEFAULT, round(time.perf_counter() - t, 3)]])


def aggregate():
    agg = read_csv("aggregation-metrics.csv")
    var = read_csv("variability-metrics.csv")
    null = read_csv("null-control.csv")[0]
    ref = float(agg[-1]["kwh_per_household_day"])
    dev = [abs(float(r["kwh_per_household_day"]) - ref) / ref for r in agg]
    par = [float(r["par"]) for r in agg]
    base = float(var[0]["daily_kwh_mean"])
    vdev = [abs(float(r["daily_kwh_mean"]) - base) / base for r in var]
    spread = [float(r["load_std_w"]) for r in var]
    peak = [float(r["peak_w"]) for r in var]
    checks = [
        ("energy_per_household_within_5pct_of_N100", max(dev) <= 0.05,
         "max deviation %.3f%% (per-N: %s)" % (100 * max(dev), ", ".join(f"{100 * d:.2f}%" for d in dev))),
        ("par_monotone_decreasing_in_N", all(a > b for a, b in zip(par, par[1:])),
         "PAR " + " > ".join(f"{p:.3f}" for p in par)),
        ("variability_energy_within_5pct_of_rt0", max(vdev) <= 0.05,
         "max deviation %.3f%%" % (100 * max(vdev))),
        ("variability_changes_temporal_dispersion", max(spread) - min(spread) > 0 and len(set(round(s, 6) for s in spread)) == len(spread),
         "load std (W) " + ", ".join(f"{s:.2f}" for s in spread) + "; peak (W) " + ", ".join(f"{p:.0f}" for p in peak)),
        ("zero_power_null_max_abs_le_1e-12", float(null["max_abs_load_w"]) <= 1e-12 and float(null["total_energy_wh"]) == 0.0,
         f"max |P| {null['max_abs_load_w']} W, energy {null['total_energy_wh']} Wh "
         f"({100 * float(null['total_energy_wh']) / float(agg[1]['total_wh']):.4f}% of the N=20 powered baseline; RAMP emits a sub-0.1 W stochastic noise floor)"),
    ]
    write_csv("validation.csv", ["criterion", "passed", "detail"], [[n, int(ok), d] for n, ok, d in checks])
    summary = [["aggregation", r["n_households"], r["r_t"], r["par"], r["peak_w"], r["kwh_per_household_day"],
                r["coincidence_factor"]] for r in agg]
    summary += [["variability", r["n_households"], r["r_t"], r["par"], r["peak_w"], r["kwh_per_household_day"],
                 r["coincidence_factor"]] for r in var]
    summary.append(["null", null["n_households"], RT_DEFAULT, "", null["max_abs_load_w"], "0", ""])
    write_csv("metrics-summary.csv", ["branch", "n_households", "r_t", "par", "peak_w", "kwh_per_household_day",
                                      "coincidence_factor"], summary)
    report = {"seed": SEED, "days": DAYS, "data_origin": "synthetic", "all_criteria_passed": all(ok for _, ok, _ in checks),
              "criteria": [{"name": n, "passed": bool(ok), "detail": d} for n, ok, d in checks],
              "sha256": {n: sha256(locate(n)) for n in ("aggregation-metrics.csv", "variability-metrics.csv",
                                                         "null-control.csv", "aggregation-hourly-profile.csv",
                                                         "variability-hourly-profile.csv")}}
    (OUT / "validation-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("criteria passed:", report["all_criteria_passed"])


BUNDLE = ("scenario-spec.json", "appliances.csv", "aggregation-metrics.csv", "aggregation-hourly-profile.csv",
          "variability-metrics.csv", "variability-hourly-profile.csv", "null-control.csv", "timings-aggregation.csv",
          "timings-variability.csv", "timings-null.csv", "validation.csv", "validation-report.json",
          "metrics-summary.csv")


def render():
    import matplotlib.pyplot as plt

    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name)
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with open(locate(name), "rb") as handle:
                bundle.addfile(info, handle)
    agg, var = read_csv("aggregation-metrics.csv"), read_csv("variability-metrics.csv")
    ns = [int(r["n_households"]) for r in agg]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    axes[0].plot(ns, [float(r["par"]) for r in agg], "o-", color="#cc3311")
    axes[0].set_xscale("log")
    axes[0].set_xlabel("households N")
    axes[0].set_ylabel("peak-to-average ratio")
    axes[0].set_title("Aggregation smoothing (synthetic, 30 d, 1 min)")
    axes[0].grid(alpha=0.3)
    axes[1].plot(ns, [float(r["kwh_per_household_day"]) for r in agg], "s-", color="#0077bb")
    axes[1].set_xscale("log")
    axes[1].set_xlabel("households N")
    axes[1].set_ylabel("kWh / household / day")
    axes[1].set_title("Per-household energy")
    axes[1].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig_aggregation_par.png", dpi=150)
    plt.close(fig)
    prof = read_csv("aggregation-hourly-profile.csv")
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    for n, color in zip(ns, ("#cc3311", "#ee7733", "#009988", "#0077bb")):
        rows = [r for r in prof if int(r["n_households"]) == n]
        hrs = [int(r["hour"]) for r in rows]
        ax.plot(hrs, [float(r["mean_w_per_household"]) for r in rows], color=color, label=f"N={n} mean")
        ax.fill_between(hrs, [float(r["p05_w_per_household"]) for r in rows],
                        [float(r["p95_w_per_household"]) for r in rows], color=color, alpha=0.12)
    ax.set_xlabel("hour of day")
    ax.set_ylabel("W per household (mean, 5-95% across days)")
    ax.set_title("Daily load profile by aggregation size (synthetic)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig_daily_load_profiles.png", dpi=150)
    plt.close(fig)
    vp = read_csv("variability-hourly-profile.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for rt, color in zip((0.0, 0.1, 0.2, 0.4), ("#0077bb", "#009988", "#ee7733", "#cc3311")):
        rows = [r for r in vp if float(r["r_t"]) == rt]
        axes[0].plot([int(r["hour"]) for r in rows], [float(r["mean_w_per_household"]) for r in rows], color=color,
                     label=f"r_t={rt}")
    axes[0].set_xlabel("hour of day")
    axes[0].set_ylabel("mean W per household (N=50)")
    axes[0].set_title("Temporal-variability sweep")
    axes[0].legend()
    axes[0].grid(alpha=0.3)
    rts = [float(r["r_t"]) for r in var]
    axes[1].bar([str(r) for r in rts], [float(r["daily_kwh_mean"]) for r in var], color="#33bbee")
    axes[1].set_xlabel("r_t")
    axes[1].set_ylabel("mean daily energy (kWh, N=50)")
    axes[1].set_title("Energy conservation")
    fig.tight_layout()
    fig.savefig(OUT / "fig_variability_sweep.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    {"prepare": prepare, "aggregation": aggregation, "variability": variability, "null-control": null_control,
     "aggregate": aggregate, "render": render}[sys.argv[1]]()
