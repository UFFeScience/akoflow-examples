"""Sentinel (Vergara Alvarez et al., JOSS 2026): fail-fast signal validation, rolling features,
IsolationForest detection and streaming chunk simulation on CPU.

All inputs are SYNTHETIC and generated here with fixed seeds (no proprietary enterprise logs).
Stages: prepare | branch-signal-validation | branch-rolling-transformation |
        branch-anomaly-detection | branch-streaming-tests | aggregate | validate
"""
import csv, hashlib, json, resource, subprocess, sys, tarfile, time
from pathlib import Path
import numpy as np
import pandas as pd

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
UP = Path("/opt/sentinel")
SEED = 42
CONTAM = [0.03, 0.05, 0.08]
SEEDS = [42, 7, 123]
WINDOWS = [5, 15]
CHUNK = 50


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def peak_mib(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
def dump(name, obj): (OUT / name).write_text(json.dumps(obj, indent=1, default=float))
def load(name): return json.loads((OUT / name).read_text())


# ------------------------------------------------------------------ data
def make_rich():
    rng = np.random.RandomState(SEED); n = 500  # identical to examples/explorer_quick_check.py
    return pd.DataFrame({
        "cpu_usage": np.concatenate([rng.normal(50, 10, n - 20), rng.normal(95, 2, 20)]),
        "memory_mb": np.concatenate([rng.normal(2048, 256, n - 20), rng.normal(7000, 100, 20)]),
        "label": [0] * (n - 20) + [1] * 20})


def make_degraded():
    rng = np.random.RandomState(SEED); n = 500
    cpu = np.full(n, 50.0); cpu[rng.rand(n) < 0.6] = np.nan              # constant + ~60 % missing
    mem = 2048.0 + rng.normal(0, 0.005, n); mem[rng.rand(n) < 0.5] = np.nan  # near-zero variance + ~50 % missing
    lab = np.zeros(n, int); lab[rng.choice(n, 20, replace=False)] = 1       # label unrelated to the features
    return pd.DataFrame({"cpu_usage": cpu, "memory_mb": mem, "label": lab})


def make_events():
    rng = np.random.RandomState(SEED); n = 2000
    t = pd.date_range("2026-01-05 00:00", periods=n, freq="min")
    day = np.sin(2 * np.pi * np.arange(n) / 1440)
    cpu = 45 + 10 * day + rng.normal(0, 4, n)
    mem = 2048 + 150 * day + rng.normal(0, 60, n)
    lat = rng.lognormal(np.log(120), 0.15, n)
    err = rng.poisson(1.0, n).astype(float)
    lab = np.zeros(n, int)
    for s in [300, 760, 1150, 1600, 1880]:               # 5 incident bursts of 12 minutes
        e = s + 12; lab[s:e] = 1
        cpu[s:e] += rng.normal(40, 3, e - s); mem[s:e] += rng.normal(2500, 150, e - s)
        lat[s:e] *= rng.uniform(4, 6, e - s); err[s:e] += rng.poisson(25, e - s)
    return pd.DataFrame({"timestamp": t, "cpu_usage": cpu, "memory_mb": mem, "latency_ms": lat, "error_count": err, "label": lab})


def make_bench(seed=SEED):
    rng = np.random.RandomState(seed)  # identical to examples/detector_comparison.py for seed 42
    X = np.vstack([rng.normal(0, 1, size=(200, 2)), rng.normal(6, 0.3, size=(10, 2))])
    return pd.DataFrame({"x0": X[:, 0], "x1": X[:, 1], "label": [0] * 200 + [1] * 10})


def prepare():
    t0 = time.time(); d = OUT / "data"; d.mkdir(exist_ok=True); files = {}
    for name, df in [("signal_rich.csv", make_rich()), ("degraded.csv", make_degraded()),
                     ("event_log.csv", make_events()), ("if_benchmark.csv", make_bench())]:
        df.to_csv(d / name, index=False, float_format="%.17g"); files[name] = {"sha256": sha(d / name), "rows": len(df)}
    dump("manifest.json", {"synthetic": True, "note": "All datasets are SYNTHETIC, generated with numpy RandomState(42).",
                           "upstream": "bancolombia/sentinel@300214cb322673c04ac72bceeec88882f8dc7c0c (Apache-2.0)",
                           "files": files, "seconds": round(time.time() - t0, 3), "peak_mib": peak_mib()})


def rd(name):
    df = pd.read_csv(OUT / "data" / name)
    if "timestamp" in df: df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


# ------------------------------------------------------------------ branches
def branch_signal():
    from sentinel.explorer import SignalDiagnostics, Thresholds
    t0 = time.time(); res = {}
    for key, name in [("signal_rich", "signal_rich.csv"), ("degraded", "degraded.csv")]:
        df = rd(name); diag = SignalDiagnostics(df, columns=["cpu_usage", "memory_mb"], label_column="label")
        qr = diag.quality_report(Thresholds.relaxed())
        r = {"summary": diag.summary(), "quality_passed": bool(qr.passed), "quality_score": float(qr.score),
             "checks": [{"name": c.name, "column": c.column, "passed": bool(c.passed), "value": float(c.value) if c.value == c.value else None,
                         "threshold": float(c.threshold)} for c in qr.checks],
             "failed_checks": [f"{c.column}:{c.name}" for c in qr.failed_checks], "interpretation": qr.interpret()}
        if key == "signal_rich":
            r["predictive_power"] = diag.predictive_power()
        else:  # LogisticRegression cannot take NaN: evaluate on the non-missing rows of each column
            pp = {}
            for col in ["cpu_usage", "memory_mb"]:
                sub = df[[col, "label"]].dropna()
                try:
                    pp[col] = SignalDiagnostics(sub, columns=[col], label_column="label").predictive_power()[col]
                except Exception as e:
                    pp[col] = {"recall": None, "error": type(e).__name__ + ": " + str(e)[:120]}
            r["predictive_power_non_missing_rows"] = pp
        res[key] = r
    res.update(seconds=round(time.time() - t0, 3), peak_mib=peak_mib()); dump("signal_validation_metrics.json", res)


def branch_rolling():
    from sentinel.transformer import RollingAggregator
    t0 = time.time(); df = rd("event_log.csv"); cols = ["cpu_usage", "memory_mb", "latency_ms", "error_count"]
    rows, feats = [], df[["timestamp", "label"] + cols].copy()
    for w in WINDOWS:
        ra = RollingAggregator(window_size=w, aggregation_functions=["mean", "std", "max"], columns=cols, suffix=f"_w{w}")
        out = ra.fit_transform(df[["timestamp"] + cols].copy())
        new = [c for c in out.columns if c not in df.columns]
        num = out[new].to_numpy(float)
        for c in new: feats[c] = out[c].to_numpy()
        valid = out[new].iloc[w - 1:]
        rows.append({"window": w, "n_new_columns": len(new), "rows": len(out), "rows_after_warmup": len(valid),
                     "nan_after_warmup": int(valid.isna().sum().sum()), "inf_values": int(np.isinf(num[~np.isnan(num)]).sum()),
                     "warmup_nan_rows": int(out[new].isna().any(axis=1).sum()), "columns": ";".join(new)})
    with (OUT / "rolling_features_summary.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    feats.to_csv(OUT / "rolling_features.csv", index=False, float_format="%.10g")
    dump("rolling.json", {"rows": rows, "seconds": round(time.time() - t0, 3), "peak_mib": peak_mib()})


def detection_core():
    from sentinel.detectors import IsolationForestDetector
    from sklearn.metrics import precision_recall_fscore_support, roc_auc_score
    metrics, scores = [], None
    for seed in SEEDS:
        b = make_bench(seed); X = b[["x0", "x1"]].to_numpy(); y = b["label"].to_numpy()
        for c in CONTAM:
            det = IsolationForestDetector(n_estimators=100, contamination=c, random_state=42).fit(X)
            pred = (det.predict(X) == -1).astype(int); proba = np.asarray(det.predict_proba(X), float)
            p, r, f, _ = precision_recall_fscore_support(y, pred, average="binary", zero_division=0)
            metrics.append({"dataset": "if_benchmark", "data_seed": seed, "contamination": c, "precision": p, "recall": r, "f1": f,
                            "roc_auc": roc_auc_score(y, proba), "roc_auc_minus_decision_function": roc_auc_score(y, -det.decision_function(X)), "mean_outlier_prob": proba[y == 1].mean(),
                            "mean_inlier_prob": proba[y == 0].mean(), "n_flagged": int(pred.sum())})
            if seed == SEED and c == 0.05:
                scores = pd.DataFrame({"x0": X[:, 0], "x1": X[:, 1], "label": y, "flag": pred, "anomaly_probability": proba})
    ev = rd("event_log.csv"); cols = ["cpu_usage", "memory_mb", "latency_ms", "error_count"]
    Xe = ev[cols].to_numpy(); ye = ev["label"].to_numpy(); ev_scores = None
    for c in CONTAM:
        det = IsolationForestDetector(n_estimators=100, contamination=c, random_state=42).fit(Xe)
        pred = (det.predict(Xe) == -1).astype(int); proba = np.asarray(det.predict_proba(Xe), float)
        p, r, f, _ = precision_recall_fscore_support(ye, pred, average="binary", zero_division=0)
        metrics.append({"dataset": "event_log", "data_seed": SEED, "contamination": c, "precision": p, "recall": r, "f1": f,
                        "roc_auc": roc_auc_score(ye, proba), "roc_auc_minus_decision_function": roc_auc_score(ye, -det.decision_function(Xe)), "mean_outlier_prob": proba[ye == 1].mean(),
                        "mean_inlier_prob": proba[ye == 0].mean(), "n_flagged": int(pred.sum())})
        if c == 0.05: ev_scores = pd.DataFrame({"timestamp": ev["timestamp"], "label": ye, "flag": pred, "anomaly_probability": proba})
    return metrics, scores, ev_scores


def branch_detection():
    t0 = time.time(); metrics, scores, ev_scores = detection_core()
    pd.DataFrame(metrics).to_csv(OUT / "detector_metrics.csv", index=False, float_format="%.12g")
    scores.to_csv(OUT / "anomaly_scores.csv", index=False, float_format="%.17g")
    ev_scores.to_csv(OUT / "event_log_scores.csv", index=False, float_format="%.17g")
    a, _, _ = detection_core()
    diff = max(abs(float(x[k]) - float(y[k])) for x, y in zip(metrics, a) for k in x if isinstance(x[k], float))
    dump("detection.json", {"determinism_max_abs_diff": diff, "seconds": round(time.time() - t0, 3), "peak_mib": peak_mib()})


def streaming_core():
    from sentinel.simulation import StreamingSimulation
    np.random.seed(SEED)
    ev = rd("event_log.csv").set_index("timestamp"); lab = ev.pop("label")
    sim = StreamingSimulation(ev, chunk_size=CHUNK, stream_interval=0, window_size=120)
    hist, rows, flags = pd.DataFrame(), [], np.zeros(len(ev), int); probs = np.full(len(ev), np.nan)
    for k, i in enumerate(range(0, len(ev), CHUNK)):   # same steps as StreamingSimulation.process_stream, without threads/GUI
        chunk = ev.iloc[i:i + CHUNK]
        hist = pd.concat([hist, chunk]).iloc[-5000:]
        proc = sim.preprocess(hist.iloc[-sim.window_size:])
        if not sim.detector.trained and len(proc) >= sim.detector.window_size:
            sim.detector.fit(proc)
        row = {"chunk": k, "start": str(chunk.index[0]), "rows": len(chunk), "trained": bool(sim.detector.trained),
               "true_anomalies": int(lab.iloc[i:i + CHUNK].sum())}
        if sim.detector.trained:
            pred, sc = sim.detector.detect(sim.preprocess(chunk))
            flags[i:i + CHUNK] = (pred == -1).astype(int); probs[i:i + CHUNK] = sc
            row.update(flagged=int((pred == -1).sum()), min_score=float(sc.min()), valid_flags=bool(set(np.unique(pred)) <= {-1, 1}))
        else:
            row.update(flagged="not scored (warm-up)", min_score="not scored (warm-up)", valid_flags=True)
        rows.append(row)
    return rows, flags, probs, lab.to_numpy()


def branch_streaming():
    t0 = time.time(); rows, flags, scores, y = streaming_core()
    pd.DataFrame(rows).to_csv(OUT / "streaming_chunks.csv", index=False)
    scored = ~np.isnan(scores)
    bursts = [(s, s + 12) for s in [300, 760, 1150, 1600, 1880]]
    caught = [int(flags[s:e].any()) for s, e in bursts]
    tp = int(((flags == 1) & (y == 1) & scored).sum()); fp = int(((flags == 1) & (y == 0) & scored).sum())
    r2 = streaming_core()
    res = {"chunks": len(rows), "chunks_scored": int(sum(r["trained"] for r in rows)), "all_flags_valid": all(r["valid_flags"] for r in rows),
           "rows_scored": int(scored.sum()), "flagged": int(flags.sum()), "true_positive_rows": tp, "false_positive_rows": fp,
           "burst_detected": caught, "bursts_detected": int(sum(caught)), "bursts_total": len(bursts),
           "determinism_identical_flags": bool((r2[1] == flags).all()),
           "determinism_max_abs_score_diff": float(np.nanmax(np.abs(r2[2] - scores)))}
    pd.DataFrame({"row": range(len(flags)), "label": y, "flag": flags, "decision_score": scores}).to_csv(OUT / "streaming_scores.csv", index=False, float_format="%.17g")
    tl = Path("/tmp/pytest.log")
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests",
           "--ignore=tests/test_autoencoder_persistence_regression.py", "--ignore=tests/test_rrcf_array_like_input.py",
           "--ignore=tests/test_shap_dependency_compatibility.py"]
    p = subprocess.run(cmd, cwd=UP, capture_output=True, text=True)
    (OUT / "pytest.log").write_text(p.stdout + p.stderr)
    res["unit_tests"] = {"exit_code": p.returncode, "summary": (p.stdout.strip().splitlines() or [""])[-1],
                         "ignored": ["test_autoencoder_persistence_regression.py (torch)", "test_rrcf_array_like_input.py (rrcf)",
                                     "test_shap_dependency_compatibility.py (shap)"]}
    res.update(seconds=round(time.time() - t0, 3), peak_mib=peak_mib()); dump("streaming_results.json", res)


# ------------------------------------------------------------------ aggregate / validate
def aggregate():
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    t0 = time.time(); S = load("signal_validation_metrics.json")
    # 1 fail-fast comparison
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharey=True)
    for ax, key, title in [(axes[0], "signal_rich", "signal-rich (SYNTHETIC)"), (axes[1], "degraded", "degraded (SYNTHETIC)")]:
        ch = S[key]["checks"]; lbl = [f"{c['column'].split('_')[0]}:{c['name']}" for c in ch]
        ax.barh(lbl, [1] * len(ch), color=["tab:green" if c["passed"] else "tab:red" for c in ch])
        for i, c in enumerate(ch):
            v = c["value"]; ax.text(0.03, i, f"{'PASS' if c['passed'] else 'FAIL'}  value={'nan' if v is None else f'{v:.4g}'}  thr={c['threshold']:g}",
                                    va="center", color="white", fontsize=8)
        ax.set_xticks([]); ax.set_title(f"{title}\nquality score {S[key]['quality_score']:.2f}, overall {'PASS' if S[key]['quality_passed'] else 'FAIL'}")
    fig.suptitle("Sentinel Explorer fail-fast quality report (Thresholds.relaxed())"); fig.tight_layout()
    fig.savefig(OUT / "signal_validation_comparison.png", dpi=150); plt.close(fig)
    # 2 time series with detections
    ev = rd("event_log.csv"); sc = pd.read_csv(OUT / "event_log_scores.csv"); st = pd.read_csv(OUT / "streaming_scores.csv")
    fig, axes = plt.subplots(4, 1, figsize=(13, 9), sharex=True)
    for ax, col in zip(axes[:3], ["cpu_usage", "memory_mb", "latency_ms"]):
        ax.plot(ev["timestamp"], ev[col], lw=.6, color="0.35")
        m = sc["flag"] == 1; ax.scatter(ev["timestamp"][m], ev[col][m], s=10, color="tab:red", label="IsolationForestDetector flag (c=0.05)", zorder=3)
        for s in ev.index[(ev["label"].diff() == 1)]: ax.axvspan(ev["timestamp"][s], ev["timestamp"][min(s + 11, len(ev) - 1)], color="gold", alpha=.35)
        ax.set_ylabel(col)
    axes[0].legend(loc="upper left", fontsize=8)
    axes[3].plot(ev["timestamp"], sc["anomaly_probability"], lw=.7, label="batch detector predict_proba")
    axes[3].plot(ev["timestamp"], -st["decision_score"], lw=.7, label="streaming detector -decision score (chunk 50)")
    axes[3].legend(loc="upper left", fontsize=8); axes[3].set_ylabel("score")
    fig.suptitle("SYNTHETIC enterprise log metrics: injected incidents (yellow) vs detected anomalies"); fig.tight_layout()
    fig.savefig(OUT / "anomaly_detection_timeseries.png", dpi=150); plt.close(fig)
    # 3 contamination sweep
    dm = pd.read_csv(OUT / "detector_metrics.csv")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    for ax, ds in zip(axes, ["if_benchmark", "event_log"]):
        g = dm[dm.dataset == ds].groupby("contamination")[["precision", "recall", "f1"]]
        mu, lo, hi = g.mean(), g.min(), g.max()
        for k, mk in [("precision", "o-"), ("recall", "s-"), ("f1", "^-")]:
            ax.plot(mu.index, mu[k], mk, label=k); ax.fill_between(mu.index, lo[k], hi[k], alpha=.15)
        ax.axhline(0.85, color="k", ls=":", lw=1); ax.set_ylim(0, 1.05); ax.set_xlabel("contamination"); ax.legend()
        ax.set_title(f"{ds} (SYNTHETIC){' - 3 data seeds, band = min/max' if ds == 'if_benchmark' else ''}")
    fig.suptitle("IsolationForestDetector contamination sensitivity"); fig.tight_layout()
    fig.savefig(OUT / "contamination_sensitivity.png", dpi=150); plt.close(fig)
    # 4 benchmark scatter
    a = pd.read_csv(OUT / "anomaly_scores.csv")
    fig, ax = plt.subplots(figsize=(6.5, 5.5)); s = ax.scatter(a.x0, a.x1, c=a.anomaly_probability, cmap="viridis", s=25)
    ax.scatter(a.x0[a.flag == 1], a.x1[a.flag == 1], facecolors="none", edgecolors="red", s=90, label="flagged")
    fig.colorbar(s, label="predict_proba"); ax.legend(); ax.set_title("IsolationForest benchmark (SYNTHETIC, seed 42, c=0.05)")
    fig.tight_layout(); fig.savefig(OUT / "benchmark_scatter.png", dpi=150); plt.close(fig)
    dump("aggregate.json", {"seconds": round(time.time() - t0, 3), "peak_mib": peak_mib()})


def validate():
    t0 = time.time(); S, R, D, T = load("signal_validation_metrics.json"), load("rolling.json"), load("detection.json"), load("streaming_results.json")
    dm = pd.read_csv(OUT / "detector_metrics.csv"); c = []
    def add(i, desc, ok, obs): c.append({"id": i, "criterion": desc, "pass": bool(ok), "observed": obs})
    pp = S["signal_rich"]["predictive_power"]
    add("C1a", "signal-rich: predictive_power recall >= 0.80 for cpu_usage and memory_mb", all(pp[k]["recall"] >= 0.8 for k in pp), pp)
    add("C1b", "signal-rich: passes quality_report(Thresholds.relaxed())", S["signal_rich"]["quality_passed"], S["signal_rich"]["failed_checks"])
    add("C1c", "degraded: fails at least one relaxed quality check", not S["degraded"]["quality_passed"] and len(S["degraded"]["failed_checks"]) > 0, S["degraded"]["failed_checks"])
    ref = dm[(dm.dataset == "if_benchmark") & (dm.data_seed == 42) & (dm.contamination == 0.05)].iloc[0]
    add("C2a", "benchmark (seed 42, c=0.05): F1 >= 0.85", ref.f1 >= 0.85, float(ref.f1))
    add("C2b", "benchmark: mean outlier proba > mean inlier proba + 0.25", ref.mean_outlier_prob > ref.mean_inlier_prob + 0.25,
        [float(ref.mean_outlier_prob), float(ref.mean_inlier_prob)])
    add("D1", "diagnostic (not pre-registered): predict_proba ranks outliers above inliers (ROC AUC > 0.5)", ref.roc_auc > 0.5,
        {"roc_auc_predict_proba": float(ref.roc_auc), "roc_auc_minus_decision_function": float(ref.roc_auc_minus_decision_function)})
    rw = R["rows"]
    add("C3a", "rolling: non-empty tables, expected columns, 0 Inf, no NaN after warm-up", all(r["n_new_columns"] == 12 and r["rows"] > 0 and r["inf_values"] == 0 and r["nan_after_warmup"] == 0 for r in rw),
        [{k: r[k] for k in ("window", "n_new_columns", "inf_values", "nan_after_warmup")} for r in rw])
    add("C3b", "streaming: all chunks processed with valid flags", T["chunks"] == 40 and T["all_flags_valid"], {k: T[k] for k in ("chunks", "chunks_scored", "bursts_detected", "bursts_total")})
    add("C4", "core pytest suite exit code 0", T["unit_tests"]["exit_code"] == 0, T["unit_tests"]["summary"])
    det = max(D["determinism_max_abs_diff"], T["determinism_max_abs_score_diff"])
    add("C5", "determinism: repeated run max abs diff <= 1e-10 and identical streaming flags", det <= 1e-10 and T["determinism_identical_flags"], det)
    need = ["signal_validation_metrics.json", "rolling_features_summary.csv", "detector_metrics.csv", "streaming_results.json",
            "signal_validation_comparison.png", "anomaly_detection_timeseries.png", "contamination_sensitivity.png"]
    add("C7", "all expected outputs exist and are non-empty", all((OUT / k).stat().st_size > 0 for k in need), need)
    rep = {"criteria": c, "passed": sum(x["pass"] for x in c), "total": len(c),
           "not_measured": ["C6 2-slot speedup >= 1.25x (only the 1-slot reference run was executed)"],
           "seconds": round(time.time() - t0, 3), "peak_mib": peak_mib()}
    dump("validation_report.json", rep)
    with (OUT / "metrics_summary.csv").open("w", newline="") as fh:
        wr = csv.writer(fh); wr.writerow(["id", "criterion", "pass", "observed"])
        for x in c: wr.writerow([x["id"], x["criterion"], x["pass"], json.dumps(x["observed"], default=float)])
    keep = ["manifest.json", "signal_validation_metrics.json", "rolling.json", "rolling_features_summary.csv", "detection.json",
            "detector_metrics.csv", "anomaly_scores.csv", "event_log_scores.csv", "streaming_results.json", "streaming_chunks.csv",
            "streaming_scores.csv", "pytest.log", "validation_report.json", "metrics_summary.csv",
            "signal_validation_comparison.png", "anomaly_detection_timeseries.png", "contamination_sensitivity.png", "benchmark_scatter.png"]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for k in keep: tf.add(OUT / k, arcname=k)
    print(json.dumps({"passed": rep["passed"], "total": rep["total"], "sha256": {k: sha(OUT / k) for k in keep}}, indent=1))


if __name__ == "__main__":
    s = sys.argv[1]
    {"prepare": prepare, "branch-signal-validation": branch_signal, "branch-rolling-transformation": branch_rolling,
     "branch-anomaly-detection": branch_detection, "branch-streaming-tests": branch_streaming,
     "aggregate": aggregate, "validate": validate}[s]()
    print(json.dumps({"stage": s, "peak_mib": peak_mib()}))
