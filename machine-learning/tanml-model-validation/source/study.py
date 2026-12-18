"""TanML (Sah et al., JOSS 2026, doi:10.21105/joss.11253) headless model-risk validation suite.
tanml==0.2.2 modules: analysis.drift, analysis.clustering, analysis.correlation, checks.stress_test,
checks.explainability.shap_check. SYNTHETIC DATA: a deterministic credit-risk-style tabular dataset
(seed 42, CC0-1.0) is generated in the first activity so the shifted/stationary ground truth is known."""
import csv, json, os, pickle, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SEED = 42
FEATS = [f"x{i:02d}" for i in range(12)]
INFORMATIVE = ["x00", "x01", "x02", "x03"]
COEF = {"x00": 1.2, "x01": 1.0, "x02": 0.8, "x03": 0.6}
SHIFT = {"x02": (0.8, 1.0), "x09": (1.0, 1.0), "x10": (1.2, 1.3)}  # (mean shift in SD, scale)
EPS = [0.1, 0.25, 0.5, 1.0, 1.5, 2.0]
N_TRAIN, N_VAL, N_TEST = 4000, 1000, 2000


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=1, default=float))


def gen(n, rng, shifted):
    Z = rng.normal(size=(n, 12))
    X = pd.DataFrame(Z, columns=FEATS)
    X["x04"] = 0.85 * X["x00"] + np.sqrt(1 - 0.85 ** 2) * X["x04"]   # correlated pair 1
    X["x05"] = 0.80 * X["x01"] + np.sqrt(1 - 0.80 ** 2) * X["x05"]   # correlated pair 2
    if shifted:
        for f, (mu, sc) in SHIFT.items():
            X[f] = X[f] * sc + mu
    logit = -0.3 + sum(c * X[f] for f, c in COEF.items())
    y = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    return X, pd.Series(y, name="default")


def prepare():
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import roc_auc_score, brier_score_loss
    rng = np.random.default_rng(SEED)
    Xtr, ytr = gen(N_TRAIN, rng, False)
    Xva, yva = gen(N_VAL, rng, False)
    Xte, yte = gen(N_TEST, rng, True)
    for nm, X, y in [("train", Xtr, ytr), ("val", Xva, yva), ("test_shifted", Xte, yte)]:
        X.assign(default=y).to_csv(OUT / f"{nm}.csv", index=False, float_format="%.10g")
    t = time.time()
    m = RandomForestClassifier(n_estimators=200, min_samples_leaf=5, random_state=SEED, n_jobs=1).fit(Xtr, ytr)
    fit_s = time.time() - t
    pickle.dump(m, (OUT / "model.pkl").open("wb"))
    pv, pt = m.predict_proba(Xva)[:, 1], m.predict_proba(Xte)[:, 1]
    dump("model_metrics.json", {"model": "RandomForestClassifier(n_estimators=200,min_samples_leaf=5,random_state=42,n_jobs=1)",
         "fit_seconds": fit_s, "auc_clean_val": roc_auc_score(yva, pv), "auc_shifted_test": roc_auc_score(yte, pt),
         "brier_clean_val": brier_score_loss(yva, pv), "brier_shifted_test": brier_score_loss(yte, pt),
         "default_rate": {"train": ytr.mean(), "val": yva.mean(), "test_shifted": yte.mean()},
         "n": {"train": N_TRAIN, "val": N_VAL, "test_shifted": N_TEST}, "synthetic": True, "seed": SEED,
         "informative": INFORMATIVE, "shifted": {k: {"mean_sd": v[0], "scale": v[1]} for k, v in SHIFT.items()},
         "correlated_pairs": [["x00", "x04", 0.85], ["x01", "x05", 0.80]]})


def load(nm):
    d = pd.read_csv(locate(f"{nm}.csv"))
    return d[FEATS], d["default"]


def drift():
    from tanml.analysis.drift import analyze_drift, get_drift_summary
    Xtr, _ = load("train"); Xte, _ = load("test_shifted")
    r = analyze_drift(Xtr, Xte, numeric_cols=FEATS, psi_threshold=0.1, ks_threshold=0.05)
    rows = [{"feature": f, "true_shift": f in SHIFT, **r[f]} for f in FEATS]
    pd.DataFrame(rows).to_csv(OUT / "drift_table.csv", index=False)
    dump("drift_metrics.json", {"per_feature": r, "summary": get_drift_summary(r)})


def stress():
    from tanml.checks.stress_test import StressTestCheck
    from sklearn.metrics import roc_auc_score
    m = pickle.load(locate("model.pkl").open("rb")); X, y = load("val")
    base = roc_auc_score(y, m.predict_proba(X)[:, 1])
    frames = []
    for e in EPS:
        df = StressTestCheck(m, X, y, epsilon=e, perturb_fraction=1.0, random_state=SEED).run()
        df.insert(0, "epsilon", e); frames.append(df)
    d = pd.concat(frames); d.to_csv(OUT / "stress_table.csv", index=False)
    curve = d.groupby("epsilon").agg(worst_delta_auc=("delta_auc", "min"), mean_delta_auc=("delta_auc", "mean"),
                                     worst_delta_acc=("delta_accuracy", "min")).reset_index()
    dd = d.reset_index(drop=True)
    curve["worst_feature"] = [dd.loc[dd[dd.epsilon == e]["delta_auc"].idxmin(), "feature"] + " " +
                              dd.loc[dd[dd.epsilon == e]["delta_auc"].idxmin(), "perturbation"] for e in curve.epsilon]
    curve.to_csv(OUT / "stress_curve.csv", index=False)
    dump("stress_metrics.json", {"baseline_auc_clean_val": base, "perturb_fraction": 1.0,
         "perturbation": "x -> x*(1 +/- epsilon) on every row of one feature at a time (tanml StressTestCheck)",
         "curve": curve.to_dict(orient="records")})


def cluster():
    from tanml.analysis.clustering import analyze_cluster_coverage
    Xtr, _ = load("train"); Xte, _ = load("test_shifted")
    r = analyze_cluster_coverage(Xtr, Xte, n_clusters=5)
    rows = [{"cluster": k, **v, "abs_share_shift": abs(v["test_pct"] - v["train_pct"]) / 100}
            for k, v in r["cluster_distribution"].items()]
    pd.DataFrame(rows).to_csv(OUT / "cluster_shares.csv", index=False)
    dump("cluster_metrics.json", {"coverage_pct": r["coverage_pct"], "uncovered_count": r["uncovered_count"],
         "n_clusters": r["n_clusters"], "cluster_distribution": r["cluster_distribution"],
         "train_share_sum": sum(v["train_pct"] for v in r["cluster_distribution"].values()) / 100,
         "test_share_sum": sum(v["test_pct"] for v in r["cluster_distribution"].values()) / 100})


def explain():
    from tanml.analysis.correlation import analyze_feature_relationships, calculate_correlation_matrix
    from tanml.checks.explainability.shap_check import SHAPCheck
    m = pickle.load(locate("model.pkl").open("rb"))
    Xtr, ytr = load("train"); Xva, yva = load("val")
    rel = analyze_feature_relationships(Xtr, features=FEATS, corr_threshold=0.7, vif_threshold=5.0)
    calculate_correlation_matrix(Xtr).to_csv(OUT / "correlation_matrix.csv", float_format="%.6f")
    t = time.time()
    s = SHAPCheck(m, Xtr, Xva, ytr, yva, rule_config={}).run()
    shap_s = time.time() - t
    top = s.get("shap_top_features") or s.get("top_features")
    pd.DataFrame([list(r)[:2] for r in top], columns=["feature", "mean_abs_shap"]).to_csv(OUT / "shap_importance.csv", index=False)
    dump("explainability_metrics.json", {"relationships": rel, "shap_status": s.get("status"), "shap_seconds": shap_s,
         "top_features": top, "shap_top_features": s.get("shap_top_features")})


def aggregate():
    mm = json.loads(locate("model_metrics.json").read_text())
    dr = pd.read_csv(locate("drift_table.csv"))
    st = json.loads(locate("stress_metrics.json").read_text()); sc = pd.DataFrame(st["curve"])
    cl = json.loads(locate("cluster_metrics.json").read_text()); cs = pd.read_csv(locate("cluster_shares.csv"))
    ex = json.loads(locate("explainability_metrics.json").read_text()); si = pd.read_csv(locate("shap_importance.csv"))
    fcol = [c for c in si.columns if "feat" in c.lower()][0]
    top3 = list(si[fcol].astype(str))[:3]
    sh, stn = dr[dr.true_shift], dr[~dr.true_shift]
    w = sc.sort_values("epsilon")["worst_delta_auc"].to_numpy()
    crit = {
        "C1_clean_auc_ge_0.80": {"value": mm["auc_clean_val"], "pass": mm["auc_clean_val"] >= 0.80},
        "C2a_shifted_psi_ge_0.20_and_ks_p_lt_0.01": {"psi": dict(zip(sh.feature, sh.psi)), "ks_p": dict(zip(sh.feature, sh.ks_pvalue)),
            "pass": bool((sh.psi >= 0.20).all() and (sh.ks_pvalue < 0.01).all())},
        "C2b_stationary_psi_lt_0.10_at_least_7_of_9": {"count": int((stn.psi < 0.10).sum()), "pass": int((stn.psi < 0.10).sum()) >= 7},
        "C3_stress_drop_ge_0.05_and_monotone": {"worst_delta_auc_by_eps": dict(zip(sc.epsilon, sc.worst_delta_auc)),
            "drop_at_max": float(-w[-1]), "monotone_nonincreasing": bool(np.all(np.diff(w) <= 1e-12)),
            "pass": bool(-w[-1] >= 0.05 and np.all(np.diff(w) <= 1e-12))},
        "C4a_cluster_shares_sum_1_and_max_shift_ge_0.05": {"train_sum": cl["train_share_sum"], "test_sum": cl["test_share_sum"],
            "max_abs_shift": float(cs.abs_share_shift.max()),
            "pass": bool(abs(cl["train_share_sum"] - 1) <= 1e-6 and abs(cl["test_share_sum"] - 1) <= 1e-6 and cs.abs_share_shift.max() >= 0.05)},
        "C4b_top3_shap_contains_2_informative": {"top3": top3, "pass": len(set(top3) & set(INFORMATIVE)) >= 2},
        "C5_determinism": {"note": "checked outside the run by re-executing with seed 42 and comparing hashes; see README"},
        "C6_two_slot_speedup": {"note": "not measured: only the 1-slot reference run was executed"},
    }
    dump("acceptance_report.json", crit)
    dump("validation_summary.json", {"model": mm, "drift": json.loads(locate("drift_metrics.json").read_text())["summary"],
         "stress": st, "cluster": cl, "explainability": {"top3": top3, "high_corr_pairs": ex["relationships"].get("high_correlation_pairs", ex["relationships"])}})
    lines = ["# MRM validation summary (synthetic data, tanml 0.2.2)", "",
             f"- Clean validation ROC-AUC: {mm['auc_clean_val']:.4f}; shifted test ROC-AUC: {mm['auc_shifted_test']:.4f}"]
    lines += [f"- {k}: {'PASS' if v.get('pass') else ('n/a' if 'pass' not in v else 'FAIL')}" for k, v in crit.items()]
    (OUT / "mrm_report.md").write_text("\n".join(lines) + "\n")
    with tarfile.open(OUT / "aggregate-bundle.tar.gz", "w:gz") as t:
        for p in ["model_metrics.json", "drift_table.csv", "drift_metrics.json", "stress_table.csv", "stress_curve.csv",
                  "stress_metrics.json", "cluster_shares.csv", "cluster_metrics.json", "correlation_matrix.csv",
                  "shap_importance.csv", "explainability_metrics.json", "test_shifted.csv", "train.csv"]:
            t.add(locate(p), arcname=p)
        for p in ["acceptance_report.json", "validation_summary.json", "mrm_report.md"]:
            t.add(OUT / p, arcname=p)


def render():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with tarfile.open(locate("aggregate-bundle.tar.gz")) as t:
        t.extractall(OUT / "agg", filter="data")
    A = OUT / "agg"
    dr = pd.read_csv(A / "drift_table.csv")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.bar(dr.feature, dr.psi, color=["#d62728" if s else "#1f77b4" for s in dr.true_shift])
    ax.axhline(0.10, ls="--", c="gray", lw=1); ax.axhline(0.20, ls="--", c="k", lw=1)
    for i, (p, k) in enumerate(zip(dr.psi, dr.ks_pvalue)):
        ax.text(i, p, f"p={k:.0e}" if k < 1e-3 else f"p={k:.2f}", ha="center", va="bottom", fontsize=7, rotation=90)
    ax.set_yscale("symlog", linthresh=0.05); ax.set_ylabel("PSI (train vs shifted test)")
    ax.set_title("Drift: PSI per feature (red = injected shift; dashed = 0.10 / 0.20 thresholds)")
    fig.tight_layout(); fig.savefig(OUT / "fig_drift_psi_ks.png", dpi=130); plt.close(fig)
    sc = pd.read_csv(A / "stress_curve.csv"); st = pd.read_csv(A / "stress_table.csv")
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for f in ["x00", "x01", "x02", "x03"]:
        for sgn, ls in [("+", "-"), ("-", ":")]:
            q = st[(st.feature == f) & st.perturbation.str.startswith(sgn)]
            ax.plot(q.epsilon, q.auc, ls=ls, marker="o", ms=3, label=f"{f} {sgn}eps")
    ax.plot(sc.epsilon, sc.worst_delta_auc + st.auc.iloc[0] - st.delta_auc.iloc[0], "k-", lw=2.5, label="worst case")
    ax.set_xlabel("epsilon (x -> x(1 +/- eps))"); ax.set_ylabel("ROC-AUC on clean validation"); ax.legend(fontsize=7, ncol=2)
    ax.set_title("Stress test: ROC-AUC under feature scaling shocks")
    fig.tight_layout(); fig.savefig(OUT / "fig_stress_degradation.png", dpi=130); plt.close(fig)
    cs = pd.read_csv(A / "cluster_shares.csv")
    fig, ax = plt.subplots(figsize=(7, 4)); xx = np.arange(len(cs))
    ax.bar(xx - 0.2, cs.train_pct, 0.4, label="train"); ax.bar(xx + 0.2, cs.test_pct, 0.4, label="shifted test")
    ax.set_xticks(xx, [f"cluster {c}" for c in cs.cluster]); ax.set_ylabel("population share (%)"); ax.legend()
    ax.set_title("K-Means cluster coverage: train vs shifted test")
    fig.tight_layout(); fig.savefig(OUT / "fig_cluster_coverage.png", dpi=130); plt.close(fig)
    cm = pd.read_csv(A / "correlation_matrix.csv", index_col=0); si = pd.read_csv(A / "shap_importance.csv")
    fcol = [c for c in si.columns if "feat" in c.lower()][0]; vcol = [c for c in si.columns if c != fcol][0]
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.4))
    im = axs[0].imshow(cm.values, cmap="RdBu_r", vmin=-1, vmax=1); axs[0].set_xticks(range(12), cm.columns, rotation=90, fontsize=7)
    axs[0].set_yticks(range(12), cm.index, fontsize=7); axs[0].set_title("Pearson correlation (train)"); fig.colorbar(im, ax=axs[0])
    s2 = si.iloc[::-1]
    axs[1].barh(s2[fcol].astype(str), s2[vcol], color=["#2ca02c" if f in INFORMATIVE else "#7f7f7f" for f in s2[fcol]])
    axs[1].set_title("SHAP global importance (green = true informative)"); axs[1].set_xlabel(vcol)
    fig.tight_layout(); fig.savefig(OUT / "fig_correlation_and_importance.png", dpi=130); plt.close(fig)
    keep = sorted(A.iterdir()) + sorted(OUT.glob("fig*.png"))
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as t:
        for p in keep:
            t.add(p, arcname=p.name)
    print("rendered", [p.name for p in keep])


if __name__ == "__main__":
    {"prepare-data-model": prepare, "drift": drift, "stress": stress, "cluster-coverage": cluster,
     "explainability": explain, "aggregate-validate": aggregate, "render": render}[sys.argv[1]]()
