"""Calzone (Fan et al., JOSS 2025): calibration metrics, subgroup audit and prevalence shift on CPU.

Inputs: example_data/*.csv bundled in DIDSR/calzone@861d48e7 (MIT, simulated by the authors) and a
SYNTHETIC 3-class dataset (N=2000) generated here with numpy.random.default_rng(42), labelled synthetic.
Stages: prepare | branch-well | branch-mis | branch-subgroup | branch-prevalence-tests | aggregate | validate
"""
import csv, hashlib, json, resource, subprocess, sys, tarfile, time
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
UP = Path("/opt/calzone")
NBINS, NBOOT, SEED = 10, 500, 42
PREV_GRID = [0.10, 0.25, 0.50, 0.75]
MET = ["SpiegelhalterZ", "ECE-H", "MCE-H", "HL-H", "ECE-C", "MCE-C", "HL-C", "COX", "Loess"]


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def peak_mib(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
def dump(name, obj): (OUT / name).write_text(json.dumps(obj, indent=1, default=float))
def load(name): return json.loads((OUT / name).read_text())


def prepare():
    t0 = time.time(); d = OUT / "data"; d.mkdir(exist_ok=True)
    files = {}
    for n in ["simulated_welldata.csv", "simulated_misdata.csv", "simulated_data_subgroup.csv"]:
        (d / n).write_bytes((UP / "example_data" / n).read_bytes()); files[n] = sha(d / n)
    rng = np.random.default_rng(SEED)
    logits = rng.normal(0, 1.5, size=(2000, 3))
    p = np.exp(logits); p /= p.sum(1, keepdims=True)
    y = np.array([rng.choice(3, p=r) for r in p])                 # labels drawn from p -> calibrated by construction
    q = np.exp(2.5 * logits); q /= q.sum(1, keepdims=True)         # temperature 1/2.5 -> overconfident
    for name, probs in [("synthetic_multiclass_calibrated.csv", p), ("synthetic_multiclass_overconfident.csv", q)]:
        with (d / name).open("w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["proba_0", "proba_1", "proba_2", "label"])
            for r, l in zip(probs, y): w.writerow([f"{v:.17g}" for v in r] + [int(l)])
        files[name] = sha(d / name)
    dump("manifest.json", {"source": "DIDSR/calzone@861d48e7192c536c0ec14b724ae4a45135016025 example_data (MIT)",
                           "synthetic": "synthetic_multiclass_*.csv generated with numpy default_rng(42), N=2000, 3 classes",
                           "sha256": files, "n_bins": NBINS, "n_bootstraps": NBOOT, "seed": SEED,
                           "seconds": round(time.time() - t0, 3), "peak_mib": peak_mib()})


def full_metrics(path, adjust=False):
    from calzone.utils import data_loader, make_roc_curve, reliability_diagram
    from calzone.metrics import CalibrationMetrics, get_CI
    dl = data_loader(str(path)); y = dl.labels.flatten(); p = dl.probs
    cm = CalibrationMetrics(class_to_calculate=1, num_bins=NBINS)
    point = cm.calculate_metrics(y, p, MET, perform_pervalance_adjustment=adjust)
    np.random.seed(SEED)
    boot = cm.bootstrap(y, p, MET, perform_pervalance_adjustment=adjust, n_samples=NBOOT)
    ci = {k: [float(boot[k].mean()), float(np.percentile(boot[k], 2.5)), float(np.percentile(boot[k], 97.5))] for k in boot.dtype.names}
    rel = {}
    for mode, eq in [("equal_space", False), ("equal_frequency", True)]:
        acc, conf, edges, cnt = reliability_diagram(y, p, num_bins=NBINS, is_equal_freq=eq, class_to_plot=1)
        rel[mode] = {"accuracy": acc.tolist(), "confidence": conf.tolist(), "count": np.asarray(cnt).tolist()}
    fpr, tpr, auc = make_roc_curve(y, p, class_to_plot=1)
    return {"n": int(len(y)), "prevalence": float(y.mean()), "point": {k: float(v) for k, v in point.items()},
            "bootstrap_ci95": ci, "reliability": rel, "roc_auc": float(auc),
            "roc": {"fpr": np.asarray(fpr)[::max(1, len(fpr) // 400)].tolist(), "tpr": np.asarray(tpr)[::max(1, len(tpr) // 400)].tolist()}}


def branch(name, csvname):
    t0 = time.time(); r = full_metrics(OUT / "data" / csvname)
    r.update(seconds=round(time.time() - t0, 3), peak_mib=peak_mib()); dump(f"{name}.json", r)


def branch_subgroup():
    from calzone.utils import data_loader
    from calzone.metrics import CalibrationMetrics
    t0 = time.time(); dl = data_loader(str(OUT / "data" / "simulated_data_subgroup.csv"))
    cm = CalibrationMetrics(class_to_calculate=1, num_bins=NBINS); rows = []
    y_all = dl.labels.flatten()
    rows.append({"subgroup": "all", "n": len(y_all), "prevalence": float(y_all.mean()),
                 **{k: float(v) for k, v in cm.calculate_metrics(y_all, dl.probs, MET).items()}})
    for i, col in enumerate(dl.subgroups):
        for cls, idx in zip(dl.subgroups_class[i], dl.subgroups_index[i]):
            y = y_all[idx]; p = dl.probs[idx]
            rows.append({"subgroup": f"{col}={cls}", "n": int(len(idx)), "prevalence": float(y.mean()),
                         **{k: float(v) for k, v in cm.calculate_metrics(y, p, MET).items()}})
    np.random.seed(SEED); ci = {}
    for i, col in enumerate(dl.subgroups):
        for cls, idx in zip(dl.subgroups_class[i], dl.subgroups_index[i]):
            b = cm.bootstrap(y_all[idx], dl.probs[idx], ["ECE-H", "SpiegelhalterZ"], n_samples=NBOOT)
            ci[f"{col}={cls}"] = {k: [float(np.percentile(b[k], 2.5)), float(np.percentile(b[k], 97.5))] for k in ["ECE-H", "SpiegelhalterZ p-value"]}
    dump("subgroup.json", {"rows": rows, "ci95": ci, "seconds": round(time.time() - t0, 3), "peak_mib": peak_mib()})
    with (OUT / "subgroup_metrics.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def det_pipeline():
    r = full_metrics(OUT / "data" / "simulated_welldata.csv")
    return np.array(list(r["point"].values()) + [v for t in r["bootstrap_ci95"].values() for v in t])


def branch_prevalence_tests():
    from calzone.utils import data_loader, apply_prevalence_adjustment, transform_topclass
    from calzone.metrics import CalibrationMetrics
    t0 = time.time(); res = {}
    dl = data_loader(str(OUT / "data" / "simulated_welldata.csv")); y = dl.labels.flatten(); p = dl.probs
    cm = CalibrationMetrics(class_to_calculate=1, num_bins=NBINS); sweep = []
    for tp in PREV_GRID:
        q = apply_prevalence_adjustment(tp, y, p)
        m = cm.calculate_metrics(y, q, ["ECE-H", "ECE-C", "SpiegelhalterZ", "COX"])
        sweep.append({"assumed_source_prevalence": tp, "mean_adjusted_proba": float(q[:, 1].mean()),
                      "min": float(q.min()), "max": float(q.max()), "finite": bool(np.isfinite(q).all()), **{k: float(v) for k, v in m.items()}})
    opt, _ = cm.optimal_prevalence_adjustment(y, p)
    res["prevalence"] = {"sample_prevalence": float(y.mean()), "optimal_prevalence": float(opt), "sweep": sweep}
    mc = {}
    for name in ["synthetic_multiclass_calibrated.csv", "synthetic_multiclass_overconfident.csv"]:
        d = data_loader(str(OUT / "data" / name)); yy = d.labels.flatten(); e = {}
        for c in range(3):
            e[f"ovr_class_{c}"] = {k: float(v) for k, v in CalibrationMetrics(class_to_calculate=c, num_bins=NBINS).calculate_metrics(yy, d.probs, ["ECE-H", "SpiegelhalterZ"]).items()}
        t = d.transform_topclass()
        e["topclass"] = {k: float(v) for k, v in cm.calculate_metrics(t.labels.flatten(), t.probs, ["ECE-H", "MCE-H", "SpiegelhalterZ"]).items()}
        mc[name.replace(".csv", "")] = e
    res["multiclass_synthetic"] = mc
    tests = ["tests/test_metrics.py", "tests/test_utils.py", "tests/test_vis.py"]
    pr = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "addopts=", *tests],
                        cwd=UP, capture_output=True, text=True)
    (OUT / "pytest.log").write_text(pr.stdout + pr.stderr)
    res["unit_tests"] = {"files": tests, "exit_code": pr.returncode, "summary": (pr.stdout.strip().splitlines() or [""])[-1],
                         "excluded": {"tests/test_results.py": "imports scikit-learn, mapie, relplot and pycaleva at module level (optional cross-validation deps not installed)"}}
    a = det_pipeline(); b = det_pipeline()
    res["determinism"] = {"values_compared": int(a.size), "max_abs_diff": float(np.max(np.abs(a - b)))}
    res.update(seconds=round(time.time() - t0, 3), peak_mib=peak_mib()); dump("prevalence_tests.json", res)


def aggregate():
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    t0 = time.time(); W, M, S, P = load("well.json"), load("mis.json"), load("subgroup.json"), load("prevalence_tests.json")
    rows = []
    for reg, r in [("well-calibrated", W), ("miscalibrated", M)]:
        for k, v in r["point"].items():
            c = r["bootstrap_ci95"].get(k, [None, None, None]); rows.append({"regime": reg, "metric": k, "estimate": v, "ci_low": c[1], "ci_high": c[2]})
    with (OUT / "calibration_summary.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    dump("calibration_summary.json", rows)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for ax, (reg, r) in zip(axes, [("bundled simulated_welldata", W), ("bundled simulated_misdata", M)]):
        for mode, mk in [("equal_space", "o-"), ("equal_frequency", "s--")]:
            rl = r["reliability"][mode]; ax.plot(rl["confidence"], rl["accuracy"], mk, label=mode.replace("_", "-"))
        ax.plot([0, 1], [0, 1], "k:", lw=1); ax.set_xlabel("mean predicted probability (class 1)"); ax.set_ylabel("observed frequency")
        pt = r["point"]; ax.set_title(f"{reg}\nECE-H={pt['ECE-H']:.4f}  Spiegelhalter p={pt['SpiegelhalterZ p-value']:.3g}", fontsize=10); ax.legend()
    fig.suptitle("Calzone reliability diagrams (10 bins)"); fig.tight_layout(); fig.savefig(OUT / "reliability_comparison.png", dpi=150); plt.close(fig)
    keys = ["ECE-H", "ECE-C", "MCE-H", "MCE-C", "COX coef", "COX intercept", "Loess ICI"]
    fig, ax = plt.subplots(figsize=(8, 5))
    for j, (reg, r, col) in enumerate([("well", W, "tab:blue"), ("mis", M, "tab:red")]):
        for i, k in enumerate(keys):
            c = r["bootstrap_ci95"][k]; y = i + (0.15 if j else -0.15)
            ax.errorbar(r["point"][k], y, xerr=[[r["point"][k] - c[1]], [c[2] - r["point"][k]]], fmt="o", color=col, label=reg if i == 0 else None)
    ax.set_yticks(range(len(keys)), keys); ax.axvline(0, color="grey", lw=.5); ax.axvline(1, color="grey", lw=.5, ls=":")
    ax.set_title(f"Point estimates and bootstrap 95% CI ({NBOOT} resamples, seed {SEED})"); ax.legend(); fig.tight_layout(); fig.savefig(OUT / "metric_ci_forest.png", dpi=150); plt.close(fig)
    sg = [r for r in S["rows"]]; fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    names = [r["subgroup"] for r in sg]
    axes[0].bar(names, [r["ECE-H"] for r in sg], color="tab:purple"); axes[0].set_ylabel("ECE-H"); axes[0].set_title("ECE (equal-space) by subgroup")
    axes[1].bar(names, [r["SpiegelhalterZ p-value"] for r in sg], color="tab:green"); axes[1].axhline(0.05, color="k", ls="--", lw=1)
    axes[1].set_yscale("log"); axes[1].set_title("Spiegelhalter Z p-value by subgroup (dashed = 0.05)")
    for a in axes: a.tick_params(axis="x", rotation=30)
    fig.tight_layout(); fig.savefig(OUT / "subgroup_calibration.png", dpi=150); plt.close(fig)
    sw = P["prevalence"]["sweep"]; x = [s["assumed_source_prevalence"] for s in sw]
    fig, ax = plt.subplots(figsize=(7, 4.5)); ax.plot(x, [s["ECE-H"] for s in sw], "o-", label="ECE-H")
    ax.plot(x, [s["mean_adjusted_proba"] for s in sw], "s--", label="mean adjusted probability")
    ax.axvline(P["prevalence"]["sample_prevalence"], color="k", ls=":", label="sample prevalence")
    ax.set_xlabel("assumed source prevalence"); ax.set_title("Prevalence adjustment sweep (simulated_welldata)"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "prevalence_shift_curve.png", dpi=150); plt.close(fig)
    dump("aggregate.json", {"seconds": round(time.time() - t0, 3), "peak_mib": peak_mib()})


def validate():
    t0 = time.time(); W, M, S, P = load("well.json"), load("mis.json"), load("subgroup.json"), load("prevalence_tests.json")
    w, m = W["point"], M["point"]; c = []
    def add(i, desc, ok, obs): c.append({"id": i, "criterion": desc, "pass": bool(ok), "observed": obs})
    add("C1a", "ECE well < ECE mis (H and C)", w["ECE-H"] < m["ECE-H"] and w["ECE-C"] < m["ECE-C"], {k: [w[k], m[k]] for k in ["ECE-H", "ECE-C"]})
    add("C1b", "MCE well < MCE mis (H and C)", w["MCE-H"] < m["MCE-H"] and w["MCE-C"] < m["MCE-C"], {k: [w[k], m[k]] for k in ["MCE-H", "MCE-C"]})
    add("C1c", "well: Cox slope in [0.85,1.15]", 0.85 <= w["COX coef"] <= 1.15, w["COX coef"])
    add("C1d", "well: Cox intercept in [-0.15,0.15]", -0.15 <= w["COX intercept"] <= 0.15, w["COX intercept"])
    add("C1e", "well: Spiegelhalter p > 0.05", w["SpiegelhalterZ p-value"] > 0.05, w["SpiegelhalterZ p-value"])
    add("C1f", "mis: Spiegelhalter p < 0.01", m["SpiegelhalterZ p-value"] < 0.01, m["SpiegelhalterZ p-value"])
    add("C1g", "mis: ECE-H 95% CI lower bound > well ECE-H", M["bootstrap_ci95"]["ECE-H"][1] > w["ECE-H"], [M["bootstrap_ci95"]["ECE-H"][1], w["ECE-H"]])
    fin = all(np.isfinite(r[k]) for r in S["rows"] for k in r if k not in ("subgroup",)) and all(0 <= r[k] <= 1 for r in S["rows"] for k in ["ECE-H", "MCE-H", "ECE-C", "MCE-C"])
    add("C2a", "subgroups: finite metrics, ECE/MCE in [0,1]", fin, len(S["rows"]))
    sw = P["prevalence"]["sweep"]; sp = P["prevalence"]["sample_prevalence"]
    add("C2b", "prevalence: adjusted probabilities finite and in [0,1]", all(s["finite"] and 0 <= s["min"] and s["max"] <= 1 for s in sw), [[s["min"], s["max"]] for s in sw])
    mean = [s["mean_adjusted_proba"] for s in sw]
    above = [s["ECE-H"] for s in sw if s["assumed_source_prevalence"] >= sp]; below = [s["ECE-H"] for s in sw if s["assumed_source_prevalence"] <= sp][::-1]
    mono = all(np.diff(mean) < 0) and all(np.diff(above) >= 0) and all(np.diff(below) >= 0)
    add("C2c", "prevalence: mean adjusted proba strictly monotone and ECE-H non-decreasing away from sample prevalence", mono, {"sample_prevalence": sp, "mean": mean, "ECE-H": [s["ECE-H"] for s in sw]})
    add("C3a", "core unit tests exit 0", P["unit_tests"]["exit_code"] == 0, P["unit_tests"]["summary"])
    add("C3b", "determinism max_abs_diff <= 1e-10", P["determinism"]["max_abs_diff"] <= 1e-10, P["determinism"]["max_abs_diff"])
    rep = {"criteria": c, "passed": sum(x["pass"] for x in c), "total": len(c),
           "not_measured": ["C4 2-slot speedup >= 1.25x (only the 1-slot reference run was executed)"],
           "seconds": round(time.time() - t0, 3), "peak_mib": peak_mib()}
    dump("validation_report.json", rep)
    with (OUT / "metrics_summary.csv").open("w", newline="") as fh:
        wr = csv.writer(fh); wr.writerow(["id", "criterion", "pass", "observed"])
        for x in c: wr.writerow([x["id"], x["criterion"], x["pass"], json.dumps(x["observed"], default=float)])
    keep = ["manifest.json", "well.json", "mis.json", "subgroup.json", "subgroup_metrics.csv", "prevalence_tests.json", "pytest.log",
            "calibration_summary.csv", "calibration_summary.json", "validation_report.json", "metrics_summary.csv",
            "reliability_comparison.png", "metric_ci_forest.png", "subgroup_calibration.png", "prevalence_shift_curve.png"]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for k in keep: tf.add(OUT / k, arcname=k)
    print(json.dumps({"passed": rep["passed"], "total": rep["total"], "sha256": {k: sha(OUT / k) for k in keep}}, indent=1))


if __name__ == "__main__":
    s = sys.argv[1]
    {"prepare": prepare, "branch-well": lambda: branch("well", "simulated_welldata.csv"),
     "branch-mis": lambda: branch("mis", "simulated_misdata.csv"), "branch-subgroup": branch_subgroup,
     "branch-prevalence-tests": branch_prevalence_tests, "aggregate": aggregate, "validate": validate}[s]()
    print(json.dumps({"stage": s, "peak_mib": peak_mib()}))
