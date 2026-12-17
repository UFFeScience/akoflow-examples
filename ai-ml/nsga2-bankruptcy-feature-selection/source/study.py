"""NSGA-II multi-objective wrapper feature selection vs Boruta / L1-Lasso / RFE on the Taiwanese
Company Bankruptcy Prediction dataset (UCI #572, CC BY 4.0), slice of dos Reis et al., BRACIS 2026.
Real public data baked into the image at build time (SHA-256 checked). Reduced NSGA-II budget."""
import csv, hashlib, json, os, resource, sys, time
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
DATA = Path("/app/data.csv")
DATA_SHA = "67bf2e7c75490f7ad3f76bbce57d49cdc25967cdab607527b94f944863fa14d8"
SEED = 42
POP, GEN = int(os.environ.get("NSGA_POP", "24")), int(os.environ.get("NSGA_GEN", "20"))
SELECTORS = ["nsga2", "boruta", "lasso", "rfe"]
THRESHOLDS = [round(0.1 * i, 1) for i in range(1, 10)]


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def stats(name, t0):
    return {"activity": name, "seconds": round(time.perf_counter() - t0, 3),
            "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}


def load_split():
    d = np.load(locate("split.npz"), allow_pickle=False)
    names = json.loads(locate("features.json").read_text())
    return d["Xtr"], d["ytr"], d["Xte"], d["yte"], names


def gini(y, p):
    from sklearn.metrics import roc_auc_score
    return 2 * roc_auc_score(y, p) - 1


def lgbm(n=200):
    from lightgbm import LGBMClassifier
    return LGBMClassifier(n_estimators=n, learning_rate=0.05, num_leaves=15, class_weight="balanced",
                          random_state=SEED, n_jobs=1, verbose=-1, deterministic=True, force_row_wise=True)


def prepare():
    import pandas as pd
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import RobustScaler
    t0 = time.perf_counter()
    digest = sha(DATA)
    df = pd.read_csv(DATA); df.columns = [c.strip() for c in df.columns]
    n_rows, n_missing = len(df), int(df.isna().sum().sum())
    y = df.pop("Bankrupt?").to_numpy(int)
    const = [c for c in df.columns if df[c].nunique() <= 1]
    df = df.drop(columns=const)
    Xtr, Xte, ytr, yte = train_test_split(df.to_numpy(float), y, test_size=0.2, stratify=y, random_state=SEED)
    sc = RobustScaler().fit(Xtr)
    np.savez(OUT / "split.npz", Xtr=sc.transform(Xtr), ytr=ytr, Xte=sc.transform(Xte), yte=yte)
    (OUT / "features.json").write_text(json.dumps(list(df.columns)))
    meta = dict(data_sha256=digest, sha256_match=digest == DATA_SHA, rows=n_rows, missing_values=n_missing,
                dropped_constant=const, active_features=df.shape[1], minority_full=round(float(y.mean()), 5),
                minority_train=round(float(ytr.mean()), 5), minority_test=round(float(yte.mean()), 5),
                n_train=len(ytr), n_test=len(yte), balancing="class_weight='balanced' in all learners",
                source="UCI #572 Taiwanese Bankruptcy Prediction (CC BY 4.0) via e-reis/bracis2026@07069b9",
                **stats("prepare-dataset", t0))
    (OUT / "data_integrity.json").write_text(json.dumps(meta, indent=1)); print(json.dumps(meta))


def select(kind):
    from sklearn.model_selection import train_test_split
    t0 = time.perf_counter()
    Xtr, ytr, _Xte, _yte, names = load_split()
    extra = {}
    if kind == "nsga2":
        from pymoo.algorithms.moo.nsga2 import NSGA2
        from pymoo.core.problem import ElementwiseProblem
        from pymoo.operators.crossover.pntx import TwoPointCrossover
        from pymoo.operators.mutation.bitflip import BitflipMutation
        from pymoo.operators.sampling.rnd import BinaryRandomSampling
        from pymoo.optimize import minimize
        Xa, Xv, ya, yv = train_test_split(Xtr, ytr, test_size=0.25, stratify=ytr, random_state=SEED)
        cache = {}

        class FS(ElementwiseProblem):
            def __init__(self):
                super().__init__(n_var=Xtr.shape[1], n_obj=2, xl=0, xu=1, vtype=bool)

            def _evaluate(self, x, out, *a, **k):
                m = np.asarray(x, bool)
                if m.sum() == 0:
                    out["F"] = [1.0, 0]; return
                key = m.tobytes()
                if key not in cache:
                    cache[key] = gini(yv, lgbm(100).fit(Xa[:, m], ya).predict_proba(Xv[:, m])[:, 1])
                out["F"] = [1 - cache[key], int(m.sum())]

        res = minimize(FS(), NSGA2(pop_size=POP, sampling=BinaryRandomSampling(), crossover=TwoPointCrossover(),
                                   mutation=BitflipMutation(), eliminate_duplicates=True),
                       ("n_gen", GEN), seed=SEED, verbose=False)
        F, X = np.atleast_2d(res.F), np.atleast_2d(res.X).astype(bool)
        order = np.argsort(F[:, 1]); F, X = F[order], X[order]
        with open(OUT / "pareto_front.csv", "w", newline="") as h:
            w = csv.writer(h); w.writerow(["n_features", "val_gini", "features"])
            for f, x in zip(F, X):
                w.writerow([int(f[1]), round(1 - f[0], 6), ";".join(n for n, b in zip(names, x) if b)])
        # parsimonious knee: smallest subset whose val Gini is within 0.01 of the front's best
        best = (1 - F[:, 0]).max(); idx = next(i for i in range(len(F)) if 1 - F[i, 0] >= best - 0.01)
        mask = X[idx]
        extra = dict(pop_size=POP, n_gen=GEN, evaluations=len(cache), front_size=len(F),
                     knee_rule="smallest subset with val Gini >= best-0.01", knee_val_gini=round(1 - F[idx, 0], 6))
    elif kind == "boruta":
        from boruta import BorutaPy
        from sklearn.ensemble import RandomForestClassifier
        rf = RandomForestClassifier(max_depth=5, class_weight="balanced", n_jobs=1, random_state=SEED)
        b = BorutaPy(rf, n_estimators="auto", max_iter=50, random_state=SEED).fit(Xtr, ytr)
        mask = np.asarray(b.support_, bool)
        extra = dict(tentative=int(np.sum(b.support_weak_)))
    elif kind == "lasso":
        from sklearn.linear_model import LogisticRegression
        m = LogisticRegression(penalty="l1", solver="liblinear", C=0.1, class_weight="balanced", random_state=SEED).fit(Xtr, ytr)
        mask = np.abs(m.coef_[0]) > 1e-8
    elif kind == "rfe":
        from sklearn.feature_selection import RFE
        from sklearn.linear_model import LogisticRegression
        est = LogisticRegression(class_weight="balanced", max_iter=2000, random_state=SEED)
        mask = RFE(est, n_features_to_select=11, step=1).fit(Xtr, ytr).support_
        extra = dict(estimator="LogisticRegression(class_weight=balanced)", n_features_to_select=11)
    else:
        raise SystemExit("unknown selector " + kind)
    out = {"selector": kind, "n_features": int(mask.sum()), "features": [n for n, b in zip(names, mask) if b], **extra, **stats("select-" + kind, t0)}
    (OUT / f"selected_{kind}.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out))


def judges():
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier
    return {"LightGBM": lambda: lgbm(300),
            "RandomForest": lambda: RandomForestClassifier(n_estimators=300, class_weight="balanced", n_jobs=1, random_state=SEED),
            "LogisticRegression": lambda: LogisticRegression(class_weight="balanced", max_iter=3000, random_state=SEED),
            "MLP": lambda: MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=300, early_stopping=True, random_state=SEED)}


def evaluate():
    import pickle
    from sklearn.metrics import average_precision_score, roc_auc_score
    t0 = time.perf_counter()
    Xtr, ytr, Xte, yte, names = load_split()
    sets = {"All-Features": names}
    for s in SELECTORS:
        sets[{"nsga2": "NSGA-II", "boruta": "Boruta", "lasso": "L1-Lasso", "rfe": "RFE"}[s]] = json.loads(locate(f"selected_{s}.json").read_text())["features"]
    rows, best = [], (-9, None)
    for sname, feats in sets.items():
        idx = [names.index(f) for f in feats]
        for jname, mk in judges().items():
            if not idx:
                rows.append(dict(feature_set=sname, classifier=jname, n_features=0, gini="nan", roc_auc="nan", ap="nan")); continue
            Xa, Xb, ya = Xtr[:, idx], Xte[:, idx], ytr
            if jname == "MLP":  # MLP has no class_weight: oversample minority deterministically
                rng = np.random.default_rng(SEED); pos = np.flatnonzero(ya == 1)
                extra = rng.choice(pos, size=int((ya == 0).sum() - len(pos)), replace=True)
                Xa, ya = np.vstack([Xa, Xa[extra]]), np.concatenate([ya, ya[extra]])
            m = mk().fit(Xa, ya); p = m.predict_proba(Xb)[:, 1]
            auc = roc_auc_score(yte, p)
            rows.append(dict(feature_set=sname, classifier=jname, n_features=len(idx), gini=round(2 * auc - 1, 6),
                             roc_auc=round(auc, 6), ap=round(average_precision_score(yte, p), 6)))
            if sname == "NSGA-II" and 2 * auc - 1 > best[0]:
                best = (2 * auc - 1, jname, m)
    with open(OUT / "judge_results.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    keys = list(sets); ov = [[len(set(sets[a]) & set(sets[b])) for b in keys] for a in keys]
    (OUT / "feature_overlap.json").write_text(json.dumps({"sets": keys, "overlap": ov}, indent=1))
    with open(OUT / "nsga2_winner.pkl", "wb") as h:
        pickle.dump({"classifier": best[1], "model": best[2], "features": sets["NSGA-II"]}, h)
    out = {"rows": len(rows), "nsga2_winner": best[1], "nsga2_winner_gini": round(best[0], 6), **stats("evaluate-judges", t0)}
    (OUT / "evaluate_metrics.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out))


def report():
    import pickle, tarfile
    import matplotlib.pyplot as plt
    from sklearn.metrics import confusion_matrix, f1_score, precision_recall_curve, precision_score, recall_score
    t0 = time.perf_counter()
    Xtr, ytr, Xte, yte, names = load_split()
    with open(locate("nsga2_winner.pkl"), "rb") as h:
        win = pickle.load(h)
    feats, model = win["features"], win["model"]; idx = [names.index(f) for f in feats]
    p = model.predict_proba(Xte[:, idx])[:, 1]
    sweep = []
    for t in THRESHOLDS:
        yh = (p >= t).astype(int); tn, fp, fn, tp = confusion_matrix(yte, yh, labels=[0, 1]).ravel()
        sweep.append(dict(threshold=t, precision=round(precision_score(yte, yh, zero_division=0), 6),
                          recall=round(recall_score(yte, yh), 6), f1=round(f1_score(yte, yh), 6), tp=int(tp), fp=int(fp), fn=int(fn), tn=int(tn)))
    with open(OUT / "threshold_sweep.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(sweep[0])); w.writeheader(); w.writerows(sweep)
    bt = max(sweep, key=lambda r: r["f1"])
    # figures
    pr, rc, _ = precision_recall_curve(yte, p)
    fig, ax = plt.subplots(figsize=(5.5, 4.5)); ax.plot(rc, pr); ax.axhline(yte.mean(), ls="--", c="grey", label="prevalence")
    ax.set_xlabel("Recall"); ax.set_ylabel("Precision"); ax.set_title(f"PR curve, NSGA-II subset ({win['classifier']})"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "pr_curve.png", dpi=140); plt.close(fig)
    cm = confusion_matrix(yte, (p >= bt["threshold"]).astype(int))
    fig, ax = plt.subplots(figsize=(4.2, 4)); ax.imshow(cm, cmap="Blues")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=13)
    ax.set_xticks([0, 1], ["solvent", "bankrupt"]); ax.set_yticks([0, 1], ["solvent", "bankrupt"])
    ax.set_xlabel("Predicted"); ax.set_ylabel("True"); ax.set_title(f"Confusion matrix @ t={bt['threshold']}")
    fig.tight_layout(); fig.savefig(OUT / "confusion_matrix_optimal.png", dpi=140); plt.close(fig)
    pf = list(csv.DictReader(open(locate("pareto_front.csv"))))
    sel = json.loads(locate("selected_nsga2.json").read_text())
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.plot([int(r["n_features"]) for r in pf], [float(r["val_gini"]) for r in pf], "o-", label="Pareto front (validation)")
    ax.plot([sel["n_features"]], [sel["knee_val_gini"]], "r*", ms=16, label="selected knee")
    ax.set_xlabel("Number of features"); ax.set_ylabel("Validation Gini"); ax.set_title("NSGA-II Pareto frontier"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "pareto_frontier.png", dpi=140); plt.close(fig)
    jr = list(csv.DictReader(open(locate("judge_results.csv"))))
    sets = list(dict.fromkeys(r["feature_set"] for r in jr)); cls = list(dict.fromkeys(r["classifier"] for r in jr))
    fig, ax = plt.subplots(figsize=(9, 4.5)); wdt = 0.8 / len(cls)
    for k, c in enumerate(cls):
        ax.bar(np.arange(len(sets)) + k * wdt, [float(next(r["gini"] for r in jr if r["feature_set"] == s and r["classifier"] == c)) for s in sets], wdt, label=c)
    nf = {s: next(r["n_features"] for r in jr if r["feature_set"] == s) for s in sets}
    ax.set_xticks(np.arange(len(sets)) + 0.4 - wdt / 2, [f"{s}\n({nf[s]} feat.)" for s in sets])
    ax.set_ylabel("Test Gini"); ax.set_ylim(0, 1); ax.set_title("Selector x classifier, held-out 20% test"); ax.legend(fontsize=8, ncol=4)
    fig.tight_layout(); fig.savefig(OUT / "selector_comparison.png", dpi=140); plt.close(fig)
    shap_status = "ok"
    try:
        import shap
        Xs = Xte[:, idx]
        if win["classifier"] in ("LightGBM", "RandomForest"):
            sv = shap.TreeExplainer(model).shap_values(Xs)
            sv = sv[1] if isinstance(sv, list) else (sv[..., 1] if np.ndim(sv) == 3 else sv)
        else:
            bg = shap.sample(Xtr[:, idx], 50, random_state=SEED)
            sv = shap.KernelExplainer(lambda z: model.predict_proba(z)[:, 1], bg).shap_values(Xs[:200], nsamples=100, silent=True); Xs = Xs[:200]
        shap.summary_plot(sv, Xs, feature_names=feats, max_display=10, show=False); plt.title("SHAP summary (NSGA-II winner)")
        plt.tight_layout(); plt.savefig(OUT / "shap_summary.png", dpi=130); plt.close("all")
        top = int(np.argmax(np.abs(sv).mean(0)))
        shap.dependence_plot(top, sv, Xs, feature_names=feats, show=False, interaction_index=None)
        plt.tight_layout(); plt.savefig(OUT / "shap_dependence_top1.png", dpi=130); plt.close("all")
    except Exception as e:  # report, do not hide
        shap_status = f"failed: {type(e).__name__}: {e}"
    di = json.loads(locate("data_integrity.json").read_text())
    g = {(r["feature_set"], r["classifier"]): float(r["gini"]) for r in jr}
    best_all = max(v for (s, _c), v in g.items() if s == "All-Features"); best_ns = max(v for (s, _c), v in g.items() if s == "NSGA-II")
    finite = all(all(0 <= float(r[k]) <= 1 for k in ("gini", "roc_auc", "ap")) for r in jr if r["gini"] != "nan") and all(r["gini"] != "nan" for r in jr)
    c = {
        "C1_data_split": dict(passed=bool(di["sha256_match"] and di["rows"] == 6819 and di["missing_values"] == 0 and di["active_features"] == 94
                                         and abs(di["minority_train"] - 0.0322) <= 0.0015 and abs(di["minority_test"] - 0.0322) <= 0.0015),
                              observed={k: di[k] for k in ("sha256_match", "rows", "missing_values", "active_features", "minority_train", "minority_test")}),
        "C2_parsimony": dict(passed=bool(sel["n_features"] <= 19 and best_ns >= 0.80 and best_ns / best_all >= 0.92),
                             observed=dict(n_features=sel["n_features"], reduction=round(1 - sel["n_features"] / di["active_features"], 4),
                                           best_nsga2_gini=best_ns, best_all_features_gini=best_all, retention=round(best_ns / best_all, 4))),
        "C3_comparison_calibration": dict(passed=bool(len(jr) == 20 and finite and len(sweep) == 9 and bt["f1"] > 0.30 and bt["tp"] > 0),
                                          observed=dict(rows=len(jr), all_finite_in_0_1=finite, thresholds=len(sweep), best_threshold=bt["threshold"], best_f1=bt["f1"], tp=bt["tp"])),
    }
    figs = ["pareto_frontier.png", "selector_comparison.png", "pr_curve.png", "confusion_matrix_optimal.png", "shap_summary.png", "shap_dependence_top1.png"]
    c["C4_artifacts"] = dict(passed=all((OUT / f).is_file() and (OUT / f).stat().st_size > 0 for f in figs), observed=dict(figures={f: (OUT / f).is_file() for f in figs}, shap=shap_status))
    val = {"criteria": c, "all_passed": all(v["passed"] for v in c.values()), "nsga2_winner": win["classifier"],
           "reference": "paper: 11 features, Gini 0.873, 96.0% retention, peak F1 near t=0.6", **stats("calibrate-and-report", t0)}
    (OUT / "validation_report.json").write_text(json.dumps(val, indent=1)); print(json.dumps(val, indent=1))
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as b:
        for q in sorted(OUT.iterdir()):
            if q.name not in ("results-bundle.tar.gz", "split.npz", "nsga2_winner.pkl"):
                b.add(q, arcname=q.name)
        for name in ["data_integrity.json", "judge_results.csv", "pareto_front.csv", "feature_overlap.json", "evaluate_metrics.json"] + [f"selected_{s}.json" for s in SELECTORS]:
            if not (OUT / name).is_file():
                b.add(locate(name), arcname=name)


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"prepare": prepare, "evaluate": evaluate, "report": report}.get(cmd, lambda: select(sys.argv[2]))()
