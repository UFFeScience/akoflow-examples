"""k-diagram 1.4.3 polar forecast-uncertainty diagnostics (AkoFlow Community Explorer #1414).

Synthetic inputs (labelled SYNTHETIC) come from NumPy (seed=42) and kdiagram.datasets generators;
the real-world-style sample is the bundled min_zhongshan.csv (Apache-2.0) shipped with k-diagram.
"""
import csv, hashlib, json, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm

warnings.filterwarnings("ignore")
SEED = 42
N = 500
YEARS = [2023, 2024, 2025, 2026, 2027]
QS = np.round(np.arange(0.1, 0.91, 0.1), 2)  # 9 quantile levels for CRPS / PIT
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(name, obj): (OUT / name).write_text(json.dumps(obj, indent=1, default=float))
def load(name): return json.loads((OUT / name).read_text())
def peak_mib(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def wcsv(name, rows):
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)


def savefig(fig, name):
    fig.savefig(OUT / name, dpi=150, bbox_inches="tight")
    import matplotlib.pyplot as plt; plt.close(fig)


# ---------------------------------------------------------------- metrics (NumPy)
def coverage(y, lo, hi): return float(np.mean((y >= lo) & (y <= hi)))
def width(lo, hi): return float(np.mean(hi - lo))


def pinball(y, Q, qs):
    d = y[:, None] - Q
    return float(np.mean(np.maximum(qs * d, (qs - 1) * d)))


def crps_q(y, Q, qs):  # quantile-averaged CRPS approximation: 2 * mean pinball over levels
    return 2.0 * pinball(y, Q, qs)


def pit(y, Q, qs):  # PIT from quantile grid: fraction of quantile levels below y (interpolated)
    return np.array([np.interp(v, row, qs, left=0.0, right=1.0) for v, row in zip(y, Q)])


def model_quantiles(mu, sigma, scale=1.0, bias=0.0):
    return mu[:, None] + bias + scale * sigma[:, None] * norm.ppf(QS)[None, :]


# ---------------------------------------------------------------- activity 1
def prepare():
    from kdiagram.datasets import load_zhongshan_subsidence, make_uncertainty_data, make_taylor_data
    rng = np.random.default_rng(SEED)
    x = np.linspace(0, 4 * np.pi, N)
    mu = 10 + 3 * np.sin(x) + 0.5 * x
    sigma = 1.0 + 0.3 * (1 + np.cos(x / 2))
    y = mu + sigma * rng.standard_normal(N)
    noisy_mu = mu + rng.normal(0, 2.0, N)  # degraded point forecast for model comparison
    pd.DataFrame({"t": np.arange(N), "y": y, "mu": mu, "sigma": sigma, "noisy_mu": noisy_mu}).to_csv(OUT / "synthetic_series.csv", index=False)
    drift = make_uncertainty_data(n_samples=N, n_periods=5, start_year=2023, interval_width_base=4.0,
                                  interval_width_trend=1.0, seed=SEED, as_frame=True)
    drift.to_csv(OUT / "drift_data.csv", index=False)
    taylor = make_taylor_data(n_samples=N, n_models=3, seed=SEED)
    np.savez(OUT / "taylor_data.npz", reference=taylor.reference, preds=np.array(taylor.predictions))
    zs = load_zhongshan_subsidence(as_frame=True, download_if_missing=False)
    zs.to_csv(OUT / "zhongshan.csv", index=False)
    meta = {"seed": SEED, "n": N, "quantiles": QS.tolist(), "files": {}}
    for f in ["synthetic_series.csv", "drift_data.csv", "taylor_data.npz", "zhongshan.csv"]:
        meta["files"][f] = {"sha256": sha(OUT / f), "bytes": (OUT / f).stat().st_size}
    meta["zhongshan_shape"] = list(zs.shape); meta["synthetic"] = ["synthetic_series.csv", "drift_data.csv", "taylor_data.npz"]
    dump("inputs_manifest.json", meta)


def series():
    s = pd.read_csv(OUT / "synthetic_series.csv")
    return s["y"].to_numpy(), s["mu"].to_numpy(), s["sigma"].to_numpy(), s["noisy_mu"].to_numpy()


def calib_metrics(scale_over=0.15):
    y, mu, sg, _ = series()
    out = {}
    for name, scale in [("calibrated", 1.0), ("overconfident", scale_over)]:
        Q = model_quantiles(mu, sg, scale)
        out[name] = {"coverage80": coverage(y, Q[:, 0], Q[:, -1]), "width80": width(Q[:, 0], Q[:, -1]),
                     "pinball": pinball(y, Q, QS), "crps": crps_q(y, Q, QS),
                     "pit_ks": float(np.max(np.abs(np.sort(pit(y, Q, QS)) - (np.arange(1, len(y) + 1) / len(y)))))}
    return out


# ---------------------------------------------------------------- activity 2
def act_coverage():
    import matplotlib.pyplot as plt
    from kdiagram.plot import plot_coverage_diagnostic, plot_calibration_sharpness, plot_pit_histogram
    y, mu, sg, _ = series()
    m = calib_metrics()
    dump("coverage_metrics.json", m)
    Qc, Qo = model_quantiles(mu, sg, 1.0), model_quantiles(mu, sg, 0.15)
    df = pd.DataFrame({"y": y, "q10": Qc[:, 0], "q90": Qc[:, -1]})
    ax = plot_coverage_diagnostic(df, "y", ["q10", "q90"], title="Calibrated model: 80% interval coverage (SYNTHETIC)")
    savefig(plt.gcf(), "coverage_diagnostic.png")
    plot_calibration_sharpness(y, Qc, Qo, quantiles=QS, names=["calibrated", "overconfident"],
                               title="Calibration vs sharpness (SYNTHETIC)")
    savefig(plt.gcf(), "calibration_sharpness.png")
    plot_pit_histogram(y, Qc, quantiles=QS, title="PIT histogram, calibrated model (SYNTHETIC)")
    savefig(plt.gcf(), "pit_histogram.png")


# ---------------------------------------------------------------- activity 3
def act_drift():
    import matplotlib.pyplot as plt
    from kdiagram.plot import plot_uncertainty_drift, plot_horizon_metrics
    d = pd.read_csv(OUT / "drift_data.csv")
    lo = [f"value_{yr}_q0.1" for yr in YEARS]; hi = [f"value_{yr}_q0.9" for yr in YEARS]; md = [f"value_{yr}_q0.5" for yr in YEARS]
    rows = []
    for yr, a, b in zip(YEARS, lo, hi):
        rows.append({"dataset": "synthetic-drift", "year": yr, "mean_width80": round(width(d[a].to_numpy(), d[b].to_numpy()), 6),
                     "crossing_frac": round(float(np.mean(d[a] > d[b])), 6)})
    z = pd.read_csv(OUT / "zhongshan.csv"); zy = [2022, 2023, 2024, 2025, 2026]
    for yr in zy:
        a, b = z[f"subsidence_{yr}_q0.1"].to_numpy(), z[f"subsidence_{yr}_q0.9"].to_numpy()
        r = {"dataset": "zhongshan", "year": yr, "mean_width80": round(width(np.minimum(a, b), np.maximum(a, b)), 6),
             "crossing_frac": round(float(np.mean(a > b)), 6)}
        if f"subsidence_{yr}" in z: r["coverage80_vs_observed"] = round(coverage(z[f"subsidence_{yr}"].to_numpy(), np.minimum(a, b), np.maximum(a, b)), 6)
        rows.append(r)
    keys = ["dataset", "year", "mean_width80", "crossing_frac", "coverage80_vs_observed"]
    wcsv("horizon_drift_table.csv", [{k: r.get(k, "") for k in keys} for r in rows])
    syn = [r["mean_width80"] for r in rows if r["dataset"] == "synthetic-drift"]
    dump("drift_metrics.json", {"widths": dict(zip(map(str, YEARS), syn)), "ratio_2027_2023": syn[-1] / syn[0],
                                "monotonic": bool(all(b > a for a, b in zip(syn, syn[1:])))})
    plot_uncertainty_drift(d, lo, hi, dt_labels=[str(y) for y in YEARS], title="Uncertainty drift 2023-2027 (SYNTHETIC)")
    savefig(plt.gcf(), "uncertainty_drift.png")
    # plot_horizon_metrics expects one row per horizon and one column per sample
    hm = {}
    for kind, cols in (("lo", lo), ("hi", hi), ("md", md)):
        for i in range(len(d)): hm[f"{kind}{i}"] = [d[c].iloc[i] for c in cols]
    hm = pd.DataFrame(hm); n = len(d)
    plot_horizon_metrics(hm, [f"lo{i}" for i in range(n)], [f"hi{i}" for i in range(n)], q50_cols=[f"md{i}" for i in range(n)],
                         xtick_labels=[str(y) for y in YEARS], title="Horizon metrics: mean 80% width per year (SYNTHETIC)")
    savefig(plt.gcf(), "horizon_metrics.png")
    zl = [f"subsidence_{y}_q0.1" for y in zy]; zu = [f"subsidence_{y}_q0.9" for y in zy]
    plot_uncertainty_drift(z, zl, zu, dt_labels=[str(y) for y in zy], title="Zhongshan subsidence interval drift 2022-2026 (bundled sample)")
    savefig(plt.gcf(), "zhongshan_uncertainty_drift.png")


# ---------------------------------------------------------------- activity 4
def act_models():
    import matplotlib.pyplot as plt
    from kdiagram.plot import plot_crps_comparison, plot_taylor_diagram, plot_model_comparison
    y, mu, sg, nmu = series()
    models = {"reference": model_quantiles(mu, sg), "noisy": model_quantiles(nmu, np.sqrt(sg**2 + 4.0)),
              "biased": model_quantiles(mu, sg, bias=1.5)}
    rows = []
    for k, Q in models.items():
        p = Q[:, 4]
        rows.append({"model": k, "crps": round(crps_q(y, Q, QS), 6), "rmse": round(float(np.sqrt(np.mean((p - y) ** 2))), 6),
                     "pearson_r": round(float(np.corrcoef(p, y)[0, 1]), 6), "std_ratio": round(float(np.std(p) / np.std(y)), 6),
                     "coverage80": round(coverage(y, Q[:, 0], Q[:, -1]), 6)})
    wcsv("model_comparison_table.csv", rows)
    plot_crps_comparison(y, *models.values(), quantiles=QS, names=list(models), title="CRPS comparison (SYNTHETIC)")
    savefig(plt.gcf(), "crps_comparison.png")
    plot_taylor_diagram(*[Q[:, 4] for Q in models.values()], reference=y, names=list(models), title="Taylor diagram (SYNTHETIC)")
    savefig(plt.gcf(), "taylor_diagram.png")
    plot_model_comparison(y, *[Q[:, 4] for Q in models.values()], names=list(models), title="Model comparison radar (SYNTHETIC)")
    savefig(plt.gcf(), "model_comparison.png")
    t = np.load(OUT / "taylor_data.npz")
    tr = [{"model": f"kd_model_{i+1}", "pearson_r": round(float(np.corrcoef(p, t["reference"])[0, 1]), 6),
           "std_ratio": round(float(np.std(p) / np.std(t["reference"])), 6)} for i, p in enumerate(t["preds"])]
    dump("taylor_generator_stats.json", tr)


# ---------------------------------------------------------------- activity 5
def act_controls():
    a = calib_metrics(); b = calib_metrics()
    diffs = [abs(a[m][k] - b[m][k]) for m in a for k in a[m]]
    # independent recomputation from regenerated inputs (seed=42) to check bit-for-bit determinism
    rng = np.random.default_rng(SEED); x = np.linspace(0, 4 * np.pi, N)
    mu = 10 + 3 * np.sin(x) + 0.5 * x; sg = 1.0 + 0.3 * (1 + np.cos(x / 2)); y = mu + sg * rng.standard_normal(N)
    y0, *_ = series()
    diffs.append(float(np.max(np.abs(y - y0))))
    sweep = []
    for s in [1.0, 0.75, 0.5, 0.3, 0.15, 0.05]:
        Q = model_quantiles(mu, sg, s)
        sweep.append({"interval_scale": s, "coverage80": round(coverage(y, Q[:, 0], Q[:, -1]), 6), "pinball": round(pinball(y, Q, QS), 6)})
    wcsv("negative_control_sweep.csv", sweep)
    dump("control_metrics.json", {"overconfident": a["overconfident"], "calibrated": a["calibrated"],
                                  "pinball_ratio": a["overconfident"]["pinball"] / a["calibrated"]["pinball"],
                                  "max_abs_diff": float(max(diffs))})


# ---------------------------------------------------------------- activity 6
def aggregate():
    cov, dr, ctl = load("coverage_metrics.json"), load("drift_metrics.json"), load("control_metrics.json")
    mt = {r["model"]: r for r in csv.DictReader(open(OUT / "model_comparison_table.csv"))}
    figs = sorted(OUT.glob("*.png"))
    allvals = [v for m in cov.values() for v in m.values()] + list(dr["widths"].values()) + [float(r[k]) for r in mt.values() for k in r if k != "model"]
    c = []
    def add(i, d, ok, obs): c.append({"id": i, "criterion": d, "passed": bool(ok), "observed": obs})
    cv = cov["calibrated"]["coverage80"]
    add("C1", "calibrated 80% coverage in [0.75, 0.85] and no NaN/Inf", 0.75 <= cv <= 0.85 and np.all(np.isfinite(allvals)), {"coverage80": cv, "non_finite": int(np.sum(~np.isfinite(allvals)))})
    oc = ctl["overconfident"]["coverage80"]; pr = ctl["pinball_ratio"]
    add("C2", "overconfident control coverage < 0.40 and pinball >= 1.5x calibrated", oc < 0.40 and pr >= 1.5, {"coverage80": oc, "pinball_ratio": pr})
    add("C3", "monotonic width growth and width2027/width2023 >= 1.50", dr["monotonic"] and dr["ratio_2027_2023"] >= 1.5, {"ratio": dr["ratio_2027_2023"], "monotonic": dr["monotonic"]})
    r, n = mt["reference"], mt["noisy"]
    add("C4", "CRPS_ref < CRPS_noisy and RMSE_ref < RMSE_noisy", float(r["crps"]) < float(n["crps"]) and float(r["rmse"]) < float(n["rmse"]),
        {"crps_ref": float(r["crps"]), "crps_noisy": float(n["crps"]), "rmse_ref": float(r["rmse"]), "rmse_noisy": float(n["rmse"])})
    add("C5", "re-run with seed=42 gives max_abs_diff == 0.0", ctl["max_abs_diff"] == 0.0, {"max_abs_diff": ctl["max_abs_diff"]})
    sizes = {f.name: f.stat().st_size for f in figs}
    add("C6", ">= 6 PNG figures, each > 10 KB", len(figs) >= 6 and all(s > 10240 for s in sizes.values()), {"n_png": len(figs), "min_bytes": min(sizes.values()) if sizes else 0})
    add("C7", "2-slot speedup >= 1.25x", None, "not measured (only the 1-slot reference run was executed)")
    summ = [{"metric": f"{m}_{k}", "value": round(v, 6)} for m in cov for k, v in cov[m].items()]
    summ += [{"metric": f"width80_{y}", "value": round(v, 6)} for y, v in dr["widths"].items()]
    summ += [{"metric": "drift_ratio_2027_2023", "value": round(dr["ratio_2027_2023"], 6)}, {"metric": "pinball_ratio_control", "value": round(pr, 6)},
             {"metric": "max_abs_diff", "value": ctl["max_abs_diff"]}]
    wcsv("summary_metrics.csv", summ)
    dump("validation_report.json", {"criteria": c, "figures": sizes})
    for x in c: print(x["id"], x["passed"], x["observed"])


# ---------------------------------------------------------------- activity 7
def gallery():
    import matplotlib.pyplot as plt
    y, mu, sg, _ = series(); Qc, Qo = model_quantiles(mu, sg, 1.0), model_quantiles(mu, sg, 0.15)
    fig, ax = plt.subplots(figsize=(10, 4.2)); t = np.arange(len(y))
    ax.fill_between(t, Qc[:, 0], Qc[:, -1], alpha=.3, label="calibrated 80% interval")
    ax.fill_between(t, Qo[:, 0], Qo[:, -1], alpha=.6, color="tab:red", label="overconfident 80% interval")
    ax.plot(t, y, ".", ms=3, color="k", label="observed y (SYNTHETIC)")
    ax.set_xlabel("time step"); ax.set_ylabel("value"); ax.legend(loc="upper left"); ax.set_title("Calibrated vs overconfident quantile forecasts (SYNTHETIC)")
    savefig(fig, "forecast_intervals_overview.png")
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for f in sorted(OUT.iterdir()):
            if f.name != "results-bundle.tar.gz": tf.add(f, arcname=f"results/{f.name}")
    dump("gallery_meta.json", {"figures": sorted(x.name for x in OUT.glob("*.png")), "bundle_sha256": sha(OUT / "results-bundle.tar.gz")})


ACTS = {"prepare-forecast-inputs": prepare, "coverage-calibration": act_coverage, "uncertainty-drift": act_drift,
        "model-comparison": act_models, "negative-control-determinism": act_controls,
        "aggregate-and-validate": aggregate, "generate-gallery": gallery}

if __name__ == "__main__":
    t0 = time.time(); ACTS[sys.argv[1]]()
    print(f"[{sys.argv[1]}] done in {time.time() - t0:.1f}s peak_rss={peak_mib()} MiB", flush=True)
