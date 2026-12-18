"""Local vs. global CPU forecasting of 5G download throughput with covariate ablation
(AkoFlow Community Explorer #1415; method adaptation of Santos & Almeida, KDMiLe 2025,
code ejs94/5g-forecasting, MIT).

All data are SYNTHETIC: a deterministic multi-session 5G throughput + radio-channel generator
(seed=42) that follows the upstream schema (DL_bitrate target; RSRP, RSRQ, SNR, CQI, RSSI, Speed
covariates) and the upstream config (H=5, K=25, test_ratio=0.1, update_interval=10).
"""
import csv, hashlib, json, os, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
import logging
logging.disable(logging.WARNING)
SEED, SESSIONS, STEPS = 42, 6, 400
H, K, TEST_RATIO, UPDATE = 5, 25, 0.1, 10
COVS = ["RSRP", "RSRQ", "SNR", "CQI", "RSSI", "Speed"]
TARGET = "DL_bitrate"
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
N_TRAIN = int(round(STEPS * (1 - TEST_RATIO)))  # 360
ORIGINS = list(range(N_TRAIN, STEPS - H + 1, UPDATE))  # 360,370,380,390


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


# ---------------------------------------------------------------- synthetic generator
def generate():
    rng = np.random.default_rng(SEED)
    rows = []
    for s in range(SESSIONS):
        speed = np.zeros(STEPS); t = 0
        while t < STEPS:
            seg = int(rng.integers(50, 110)); lvl = float(rng.choice([0, 5, 30, 60, 90]))
            speed[t:t + seg] = lvl; t += seg
        speed = np.clip(speed + rng.normal(0, 1.5, STEPS), 0, None)
        base = -85.0 + rng.normal(0, 4)
        rsrp = np.zeros(STEPS); e = 0.0; drop = 0.0
        for i in range(STEPS):
            e = 0.92 * e + rng.normal(0, 1.0 + speed[i] / 40)
            if rng.random() < 0.01 + speed[i] / 3000: drop = -12.0  # handover / shadowing event
            drop *= 0.75
            rsrp[i] = base + e + drop
        snr = 0.6 * (rsrp + 110) + rng.normal(0, 1.2, STEPS)
        rsrq = -10 + 0.15 * snr + rng.normal(0, 0.6, STEPS)
        cqi = np.clip(np.round(snr / 2 + 3), 1, 15)
        rssi = rsrp + 25 + rng.normal(0, 1.0, STEPS)
        snr_lag = np.concatenate([np.full(3, snr[0]), snr[:-3]])  # throughput reacts 3 s later
        cap = 400 / (1 + np.exp(-(snr_lag - 10) / 4)) * (1 - speed / 250)
        n = np.zeros(STEPS); a = 0.0
        for i in range(STEPS):
            a = 0.8 * a + rng.normal(0, 18); n[i] = a
        dl = np.clip(cap + n, 1, None)
        for i in range(STEPS):
            rows.append({"session": s, "t": i, TARGET: dl[i], "RSRP": rsrp[i], "RSRQ": rsrq[i], "SNR": snr[i],
                         "CQI": cqi[i], "RSSI": rssi[i], "Speed": speed[i]})
    return pd.DataFrame(rows)


def data():
    return pd.read_csv(OUT / "dataset.csv")


def scaler():
    return load("scaler.json")


def to_series(df, sc, permute=False, rng=None):
    from darts import TimeSeries
    ys, cs = [], []
    for s in range(SESSIONS):
        d = df[df.session == s].sort_values("t")
        y = d[TARGET].to_numpy().copy()
        if permute:
            y = rng.permutation(y)
        y = (y - sc[TARGET][0]) / (sc[TARGET][1] - sc[TARGET][0])
        c = np.column_stack([(d[k].to_numpy() - sc[k][0]) / (sc[k][1] - sc[k][0]) for k in COVS])
        ys.append(TimeSeries.from_values(y.astype("float64")))
        cs.append(TimeSeries.from_values(c.astype("float64"), columns=COVS))
    return ys, cs


def unscale(v, sc): return np.asarray(v) * (sc[TARGET][1] - sc[TARGET][0]) + sc[TARGET][0]


def metrics(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    err = p - y
    return {"MAE": float(np.mean(np.abs(err))), "RMSE": float(np.sqrt(np.mean(err ** 2))),
            "sMAPE": float(100 * np.mean(2 * np.abs(err) / (np.abs(y) + np.abs(p) + 1e-12))),
            "R2": float(1 - np.sum(err ** 2) / np.sum((y - y.mean()) ** 2)),
            "n": int(len(y)), "nonfinite": int(np.sum(~np.isfinite(p)))}


def walk_forward_global(model, ys, cs, sc, use_cov):
    rows = []
    for s in range(SESSIONS):
        for o in ORIGINS:
            kw = {"past_covariates": cs[s][:o]} if use_cov else {}
            pred = model.predict(n=H, series=ys[s][:o], verbose=False, **kw).values().ravel()
            truth = ys[s].values().ravel()[o:o + H]
            for h in range(H):
                rows.append({"session": s, "origin": o, "h": h + 1, "t": o + h,
                             "y_true": float(unscale(truth[h], sc)), "y_pred": float(unscale(pred[h], sc))})
    return rows


def global_models(use_cov):
    from darts.models import LinearRegressionModel, RandomForestModel, LightGBMModel
    ck = {"lags_past_covariates": K} if use_cov else {}
    return [
        ("LinearRegressionModel", lambda: LinearRegressionModel(lags=K, output_chunk_length=H, **ck)),
        ("RandomForest", lambda: RandomForestModel(lags=K, output_chunk_length=H, n_estimators=100,
                                                   random_state=SEED, n_jobs=1, **ck)),
        ("LightGBMModel", lambda: LightGBMModel(lags=K, output_chunk_length=H, random_state=SEED, n_jobs=1,
                                                verbose=-1, **ck)),
    ]


def run_global(use_cov, tag):
    sc = scaler(); ys, cs = to_series(data(), sc)
    train_y = [y[:N_TRAIN] for y in ys]; train_c = [c[:N_TRAIN] for c in cs]
    allrows, summ = [], []
    for name, mk in global_models(use_cov):
        t0 = time.perf_counter(); m = mk()
        if use_cov: m.fit(train_y, past_covariates=train_c)
        else: m.fit(train_y)
        t1 = time.perf_counter()
        rows = walk_forward_global(m, ys, cs, sc, use_cov)
        t2 = time.perf_counter()
        for r in rows: r["model"] = name
        allrows += rows
        met = metrics([r["y_true"] for r in rows], [r["y_pred"] for r in rows])
        summ.append({"family": tag, "model": name, **met, "fit_s": round(t1 - t0, 4), "predict_s": round(t2 - t1, 4)})
    wcsv(f"predictions_{tag}.csv", allrows)
    dump(f"metrics_{tag}.json", {"rows": summ, "peak_rss_mib": peak_mib()})
    print(json.dumps(summ, indent=1))


# ---------------------------------------------------------------- activities
def act_prepare():
    df = generate()
    df.to_csv(OUT / "dataset.csv", index=False, float_format="%.6f")
    df = data()  # use the rounded on-disk values from here on
    tr = df[df.t < N_TRAIN]
    sc = {k: [float(tr[k].min()), float(tr[k].max())] for k in [TARGET] + COVS}  # fit on train only
    dump("scaler.json", sc)
    dump("dataset_manifest.json", {
        "synthetic": True, "generator": "study.generate (seed=42)", "sessions": SESSIONS, "steps": STEPS,
        "rows": int(len(df)), "target": TARGET, "covariates": COVS, "units": {TARGET: "Mbit/s", "RSRP": "dBm",
        "RSRQ": "dB", "SNR": "dB", "CQI": "index 1-15", "RSSI": "dBm", "Speed": "km/h"},
        "H": H, "K": K, "test_ratio": TEST_RATIO, "update_interval": UPDATE, "train_steps": N_TRAIN,
        "origins": ORIGINS, "scaler": "min-max fit on training partitions only",
        "sha256": {"dataset.csv": sha(OUT / "dataset.csv"), "scaler.json": sha(OUT / "scaler.json")},
        "peak_rss_mib": peak_mib()})
    print(f"dataset rows={len(df)} train_steps={N_TRAIN} origins={ORIGINS}")


def act_local():
    from darts.models import NaiveMean, ExponentialSmoothing, AutoARIMA
    sc = scaler(); ys, _ = to_series(data(), sc)
    makers = [("NaiveMean", lambda: NaiveMean()), ("ExponentialSmoothing", lambda: ExponentialSmoothing()),
              ("AutoARIMA", lambda: AutoARIMA(max_p=3, max_q=3, season_length=1))]
    allrows, summ = [], []
    for name, mk in makers:
        rows = []; fit_s = 0.0; t0 = time.perf_counter()
        for s in range(SESSIONS):
            for o in ORIGINS:  # walk-forward: refit on all history up to each origin
                a = time.perf_counter(); m = mk(); m.fit(ys[s][:o]); fit_s += time.perf_counter() - a
                pred = m.predict(H).values().ravel(); truth = ys[s].values().ravel()[o:o + H]
                for h in range(H):
                    rows.append({"session": s, "origin": o, "h": h + 1, "t": o + h, "model": name,
                                 "y_true": float(unscale(truth[h], sc)), "y_pred": float(unscale(pred[h], sc))})
        tot = time.perf_counter() - t0
        allrows += rows
        met = metrics([r["y_true"] for r in rows], [r["y_pred"] for r in rows])
        summ.append({"family": "local", "model": name, **met, "fit_s": round(fit_s, 4), "predict_s": round(tot - fit_s, 4)})
    wcsv("predictions_local.csv", allrows)
    dump("metrics_local.json", {"rows": summ, "peak_rss_mib": peak_mib()})
    print(json.dumps(summ, indent=1))


def act_nocov(): run_global(False, "global_no_cov")
def act_cov(): run_global(True, "global_with_cov")


def act_controls():
    from darts.models import LightGBMModel
    sc = scaler(); df = data()
    ys, cs = to_series(df, sc)

    def lgbm(ys_):
        m = LightGBMModel(lags=K, output_chunk_length=H, random_state=SEED, n_jobs=1, verbose=-1)
        m.fit([y[:N_TRAIN] for y in ys_]); return m
    intact_rows = walk_forward_global(lgbm(ys), ys, cs, sc, False)
    rep_rows = walk_forward_global(lgbm(ys), ys, cs, sc, False)
    p1 = np.array([r["y_pred"] for r in intact_rows]); p2 = np.array([r["y_pred"] for r in rep_rows])
    yp, _ = to_series(df, sc, permute=True, rng=np.random.default_rng(SEED + 1000))
    perm_rows = walk_forward_global(lgbm(yp), yp, cs, sc, False)
    mi = metrics([r["y_true"] for r in intact_rows], p1)
    mp = metrics([r["y_true"] for r in perm_rows], [r["y_pred"] for r in perm_rows])
    dump("controls.json", {
        "negative_control": {"method": "within-session random permutation of DL_bitrate (train and test), seed=1042",
                             "intact": mi, "permuted": mp, "rmse_ratio": mp["RMSE"] / mi["RMSE"]},
        "determinism": {"model": "LightGBMModel no covariates, seed=42, n_jobs=1", "max_abs_diff": float(np.max(np.abs(p1 - p2))),
                        "sha256_run1": hashlib.sha256(p1.tobytes()).hexdigest(), "sha256_run2": hashlib.sha256(p2.tobytes()).hexdigest()},
        "peak_rss_mib": peak_mib()})
    for r in perm_rows: r["model"] = "LightGBMModel-permuted"
    wcsv("predictions_negative_control.csv", perm_rows)
    print(json.dumps(load("controls.json"), indent=1))


def act_aggregate():
    rows = []
    for tag in ["local", "global_no_cov", "global_with_cov"]:
        rows += load(f"metrics_{tag}.json")["rows"]
    ctl = load("controls.json")
    rows.append({"family": "negative_control", "model": "LightGBMModel-permuted", **ctl["negative_control"]["permuted"],
                 "fit_s": "", "predict_s": ""})
    wcsv("metrics_summary.csv", rows)
    g = {(r["family"], r["model"]): r for r in rows}
    naive = g[("local", "NaiveMean")]; lgb = g[("global_no_cov", "LightGBMModel")]
    deltas = []
    for m in ["LinearRegressionModel", "RandomForest", "LightGBMModel"]:
        a, b = g[("global_no_cov", m)], g[("global_with_cov", m)]
        deltas.append({"model": m, **{f"d_{k}": b[k] - a[k] for k in ["MAE", "RMSE", "sMAPE", "R2"]}})
    wcsv("covariate_deltas.csv", deltas)
    nonfinite = sum(int(r["nonfinite"]) for r in rows)
    c = []
    def add(i, d, ok, obs): c.append({"id": i, "criterion": d, "passed": (None if ok is None else bool(ok)), "observed": obs})
    add("C1", "LightGBM (global, no cov) RMSE <= 0.80*RMSE(NaiveMean) and MAE <= 0.80*MAE(NaiveMean), 0 NaN/Inf",
        lgb["RMSE"] <= 0.8 * naive["RMSE"] and lgb["MAE"] <= 0.8 * naive["MAE"] and nonfinite == 0,
        {"rmse_ratio": lgb["RMSE"] / naive["RMSE"], "mae_ratio": lgb["MAE"] / naive["MAE"], "nonfinite": nonfinite})
    add("C2", "both global branches complete 3 models on identical splits with paired deltas",
        len(deltas) == 3 and all(g[("global_no_cov", d["model"])]["n"] == g[("global_with_cov", d["model"])]["n"] for d in deltas),
        {"deltas": deltas})
    nc = ctl["negative_control"]
    add("C3", "permuted control: LightGBM RMSE ratio >= 1.35 or R2 <= 0.10",
        nc["rmse_ratio"] >= 1.35 or nc["permuted"]["R2"] <= 0.10, {"rmse_ratio": nc["rmse_ratio"], "permuted_R2": nc["permuted"]["R2"]})
    add("C4", "determinism max_abs_diff <= 1e-10", ctl["determinism"]["max_abs_diff"] <= 1e-10,
        {"max_abs_diff": ctl["determinism"]["max_abs_diff"]})
    add("C5", "2-slot makespan speedup >= 1.25x", None, "not measured (only the 1-slot reference run was executed)")
    need = ["dataset_manifest.json", "metrics_summary.csv", "covariate_deltas.csv", "controls.json"] + \
           [f"predictions_{t}.csv" for t in ["local", "global_no_cov", "global_with_cov", "negative_control"]]
    add("C6", "all expected tables exist and are non-empty (figures checked in render-gallery)",
        all((OUT / f).exists() and (OUT / f).stat().st_size > 0 for f in need), {"files": need})
    best = min((r for r in rows if r["family"] != "negative_control"), key=lambda r: r["RMSE"])
    dump("validation_report.json", {"criteria": c, "best_model_by_rmse": [best["family"], best["model"], best["RMSE"]],
                                     "synthetic_data": True, "peak_rss_mib": peak_mib()})
    print(json.dumps(c, indent=1, default=float))


def act_gallery():
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    df = pd.read_csv(OUT / "metrics_summary.csv"); df = df[df.family != "negative_control"]
    fam_col = {"local": "#888888", "global_no_cov": "#1f77b4", "global_with_cov": "#d62728"}
    # fig1: MAE/RMSE grouped bars
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    labels = [f"{m}\n({f.replace('global_', '').replace('_', ' ')})" for f, m in zip(df.family, df.model)]
    for ax, k in zip(axes, ["MAE", "RMSE"]):
        ax.bar(range(len(df)), df[k], color=[fam_col[f] for f in df.family])
        ax.set_xticks(range(len(df))); ax.set_xticklabels(labels, rotation=60, ha="right", fontsize=7)
        ax.set_ylabel(f"{k} (Mbit/s)"); ax.set_title(f"Walk-forward {k}, H={H}")
    fig.suptitle("Local vs global models, with and without radio covariates (SYNTHETIC 5G data)")
    savefig(fig, "fig1_local_vs_global_rmse.png")
    # fig2: overlay session 0
    data_ = pd.read_csv(OUT / "dataset.csv"); s0 = data_[data_.session == 0]
    pl = pd.read_csv(OUT / "predictions_local.csv"); pg = pd.read_csv(OUT / "predictions_global_with_cov.csv")
    pn = pd.read_csv(OUT / "predictions_global_no_cov.csv")
    fig, ax = plt.subplots(figsize=(11, 4.5))
    w = s0[s0.t >= N_TRAIN - 60]; ax.plot(w.t, w[TARGET], color="k", lw=1.4, label="actual DL_bitrate")
    for d, m, col in [(pl, "NaiveMean", "#888888"), (pl, "ExponentialSmoothing", "#2ca02c"),
                      (pn, "LightGBMModel", "#1f77b4"), (pg, "LightGBMModel", "#d62728")]:
        q = d[(d.session == 0) & (d.model == m)]
        lab = m + (" + covariates" if d is pg else "")
        for i, (o, g) in enumerate(q.groupby("origin")):
            ax.plot(g.t, g.y_pred, color=col, marker="o", ms=3, lw=1.2, label=lab if i == 0 else None)
    ax.axvline(N_TRAIN, color="grey", ls=":"); ax.set_xlabel("time step (s)"); ax.set_ylabel("Mbit/s")
    ax.set_title(f"Session 0: walk-forward forecasts (H={H}, every {UPDATE} steps), SYNTHETIC data"); ax.legend(fontsize=8)
    savefig(fig, "fig2_forecast_overlay_h5.png")
    # fig3: accuracy vs latency
    fig, ax = plt.subplots(figsize=(7.5, 5))
    tt = df.fit_s.astype(float) + df.predict_s.astype(float)
    for f in fam_col:
        q = df.family == f; ax.scatter(tt[q], df.RMSE[q], color=fam_col[f], s=60, label=f)
    for x, y, m in zip(tt, df.RMSE, df.model): ax.annotate(m, (x, y), fontsize=7, xytext=(4, 3), textcoords="offset points")
    ax.set_xscale("log"); ax.set_xlabel("CPU wall time: fit + walk-forward predict (s, log)"); ax.set_ylabel("RMSE (Mbit/s)")
    ax.set_title("Accuracy vs CPU latency (1 thread)"); ax.legend(fontsize=8)
    savefig(fig, "fig3_accuracy_vs_latency.png")
    # fig4: negative control + determinism
    ctl = load("controls.json"); nc = ctl["negative_control"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].bar(["intact", "permuted"], [nc["intact"]["RMSE"], nc["permuted"]["RMSE"]], color=["#1f77b4", "#ff7f0e"])
    axes[0].set_ylabel("LightGBM RMSE (Mbit/s)"); axes[0].set_title(f"Negative control: RMSE ratio {nc['rmse_ratio']:.2f}")
    pr = pd.read_csv(OUT / "predictions_negative_control.csv")
    axes[1].scatter(pr.y_true, pr.y_pred, s=8, color="#ff7f0e", label="permuted")
    pi = pn[pn.model == "LightGBMModel"]; axes[1].scatter(pi.y_true, pi.y_pred, s=8, color="#1f77b4", label="intact")
    lim = [0, max(pr.y_true.max(), pi.y_true.max())]; axes[1].plot(lim, lim, "k--", lw=0.8)
    axes[1].set_xlabel("actual (Mbit/s)"); axes[1].set_ylabel("predicted (Mbit/s)"); axes[1].legend(fontsize=8)
    axes[1].set_title(f"Determinism max |diff| = {ctl['determinism']['max_abs_diff']:.1e}")
    savefig(fig, "fig4_negative_control.png")
    # fig5: domain view of one synthetic session
    fig, ax = plt.subplots(4, 1, figsize=(11, 7), sharex=True)
    for a, k, c in zip(ax, [TARGET, "SNR", "RSRP", "Speed"], ["k", "#2ca02c", "#9467bd", "#8c564b"]):
        a.plot(s0.t, s0[k], color=c, lw=0.9); a.set_ylabel(k, fontsize=8)
    ax[0].set_title("SYNTHETIC 5G session 0: throughput, channel quality and mobility"); ax[-1].set_xlabel("time step (s)")
    savefig(fig, "fig5_synthetic_session.png")
    figs = sorted(x.name for x in OUT.glob("*.png"))
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for f in sorted(OUT.iterdir()):
            if f.name != "results-bundle.tar.gz": tf.add(f, arcname=f"results/{f.name}")
    dump("gallery_meta.json", {"figures": figs, "bundle_sha256": sha(OUT / "results-bundle.tar.gz"), "peak_rss_mib": peak_mib()})
    print(json.dumps(load("gallery_meta.json"), indent=1))


ACTS = {"prepare-dataset": act_prepare, "local-statistical": act_local, "global-no-covariates": act_nocov,
        "global-with-covariates": act_cov, "negative-control-determinism": act_controls,
        "aggregate-and-validate": act_aggregate, "render-gallery": act_gallery}

if __name__ == "__main__":
    t0 = time.perf_counter(); ACTS[sys.argv[1]]()
    print(f"activity={sys.argv[1]} wall_s={time.perf_counter() - t0:.2f} peak_rss_mib={peak_mib()}")
