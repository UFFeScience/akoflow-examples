"""category_encoders 2.13.0 leakage-free benchmark (AkoFlow Community Explorer #1413).

All inputs are SYNTHETIC: generated with numpy (seed=42) inside the first activity.
"""
import csv, hashlib, json, math, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
SEED = 42
N_TRAIN, N_TEST = 6000, 1500
CATS = ["cat_low", "cat_med", "cat_high"]
KS = {"cat_low": 5, "cat_med": 25, "cat_high": 150}
NUMS = ["num_1", "num_2"]
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
FAMILIES = {
    "unsupervised": ["OneHotEncoder", "BinaryEncoder", "HashingEncoder", "OrdinalEncoder"],
    "supervised": ["TargetEncoder", "CatBoostEncoder", "WOEEncoder", "LeaveOneOutEncoder", "MEstimateEncoder"],
    "contrast": ["HelmertEncoder", "SumEncoder", "BackwardDifferenceEncoder"],
}
ALL = [e for v in FAMILIES.values() for e in v]


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(name, obj): (OUT / name).write_text(json.dumps(obj, indent=1, default=float))
def load(name): return json.loads((OUT / name).read_text())
def peak_mib(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def wcsv(name, rows):
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)


def rcsv(name):
    with open(OUT / name) as fh: return list(csv.DictReader(fh))


def make_encoder(name, cols=CATS):
    import category_encoders as ce
    kw = dict(cols=cols, handle_unknown="value", handle_missing="value")
    if name == "HashingEncoder":
        return ce.HashingEncoder(cols=cols, n_components=16, max_process=1)
    return getattr(ce, name)(**kw)


def zipf_probs(k, s=1.1):
    p = 1.0 / np.arange(1, k + 1) ** s
    return p / p.sum()


# ---------------------------------------------------------------- activity 1
def generate():
    rng = np.random.default_rng(SEED)
    effects = {c: rng.normal(0, 1.0, KS[c]) for c in CATS}
    probs = {"cat_low": np.full(5, 0.2), "cat_med": np.full(25, 1 / 25), "cat_high": zipf_probs(150)}

    def draw(n, unseen_frac=0.0, miss_frac=0.0):
        df = {}; logit = np.zeros(n)
        for c in CATS:
            idx = rng.choice(KS[c], size=n, p=probs[c])
            logit += effects[c][idx]
            vals = np.array([f"{c[4:]}_{i:03d}" for i in idx], dtype=object)
            if unseen_frac:
                m = rng.random(n) < unseen_frac
                vals[m] = [f"{c[4:]}_unseen_{j:03d}" for j in rng.integers(0, 50, m.sum())]
            if miss_frac:
                vals[rng.random(n) < miss_frac] = None
            df[c] = vals
        for c in NUMS:
            df[c] = rng.normal(0, 1, n)
        logit += 0.5 * df["num_1"] - 0.5 * df["num_2"] + rng.normal(0, 0.5, n)
        df["y"] = (rng.random(n) < 1 / (1 + np.exp(-(logit - np.median(logit))))).astype(int)
        return pd.DataFrame(df)

    train = draw(N_TRAIN)
    train["y_perm"] = rng.permutation(train["y"].to_numpy())
    test = draw(N_TEST, unseen_frac=0.05, miss_frac=0.05)
    train.to_csv(OUT / "train.csv", index=False); test.to_csv(OUT / "test.csv", index=False)
    from sklearn.model_selection import StratifiedKFold
    folds = [{"train": tr.tolist(), "test": te.tolist()} for tr, te in
             StratifiedKFold(5, shuffle=True, random_state=SEED).split(train, train["y"])]
    dump("splits.json", folds)
    eff = [{"feature": c, "category": f"{c[4:]}_{i:03d}", "true_log_odds": float(effects[c][i]),
            "train_count": int((train[c] == f"{c[4:]}_{i:03d}").sum())} for c in CATS for i in range(KS[c])]
    wcsv("true_effects.csv", eff)
    import category_encoders, sklearn
    meta = {"synthetic": True, "seed": SEED, "n_train": N_TRAIN, "n_test": N_TEST, "y_rate": float(train["y"].mean()),
            "train_categories_seen": {c: int(train[c].nunique()) for c in CATS},
            "test_unseen_rows": {c: int(test[c].fillna("").str.contains("unseen").sum()) for c in CATS},
            "test_missing_rows": {c: int(test[c].isna().sum()) for c in CATS},
            "category_encoders": category_encoders.__version__, "sklearn": sklearn.__version__,
            "sha256": {"train.csv": sha(OUT / "train.csv"), "test.csv": sha(OUT / "test.csv")}, "peak_rss_mib": peak_mib()}
    dump("dataset_meta.json", meta); print(json.dumps(meta, indent=1))


def load_data():
    tr = pd.read_csv(OUT / "train.csv", keep_default_na=False, na_values=[""])
    te = pd.read_csv(OUT / "test.csv", keep_default_na=False, na_values=[""])
    for d in (tr, te):
        for c in CATS: d[c] = d[c].astype(object).where(d[c].notna(), None)
    return tr, te, load("splits.json")


def pipeline(enc_name, model):
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    clf = (Pipeline([("scale", StandardScaler()), ("lr", LogisticRegression(max_iter=3000))]) if model == "LogisticRegression"
           else HistGradientBoostingClassifier(random_state=SEED))
    return Pipeline([("enc", make_encoder(enc_name)), ("clf", clf)])


def cv_eval(enc_name, model, target="y"):
    from sklearn.metrics import roc_auc_score, log_loss
    tr, _, folds = load_data(); X = tr[CATS + NUMS]; y = tr[target].to_numpy()
    aucs, lls, fit_s, tf_s = [], [], [], []
    for f in folds:
        p = pipeline(enc_name, model)
        t0 = time.perf_counter(); p.fit(X.iloc[f["train"]], y[f["train"]]); t1 = time.perf_counter()
        pr = p.predict_proba(X.iloc[f["test"]])[:, 1]; t2 = time.perf_counter()
        aucs.append(roc_auc_score(y[f["test"]], pr)); lls.append(log_loss(y[f["test"]], pr))
        fit_s.append(t1 - t0); tf_s.append(t2 - t1)
    return {"auc_mean": float(np.mean(aucs)), "auc_std": float(np.std(aucs)), "logloss_mean": float(np.mean(lls)),
            "fit_s_mean": float(np.mean(fit_s)), "predict_s_mean": float(np.mean(tf_s)), "auc_folds": [float(a) for a in aucs]}


def dims(enc_name):
    tr, _, _ = load_data(); X = tr[CATS + NUMS]
    e = make_encoder(enc_name).fit(X, tr["y"]); Z = e.transform(X)
    per = {}
    for c in CATS:
        if enc_name == "HashingEncoder": per[c] = "shared(16)"; continue
        per[c] = int(sum(1 for col in Z.columns if col == c or col.startswith(c + "_")))
    return int(Z.shape[1]), per


def branch(family):
    t0 = time.time(); rows = []
    for enc in FAMILIES[family]:
        total, per = dims(enc)
        for model in ["LogisticRegression", "HistGradientBoosting"]:
            r = cv_eval(enc, model)
            rows.append({"family": family, "encoder": enc, "model": model, "auc_mean": round(r["auc_mean"], 6),
                         "auc_std": round(r["auc_std"], 6), "logloss_mean": round(r["logloss_mean"], 6),
                         "n_output_columns": total, "cols_cat_low": per["cat_low"], "cols_cat_med": per["cat_med"],
                         "cols_cat_high": per["cat_high"], "fit_s_mean": round(r["fit_s_mean"], 4),
                         "predict_s_mean": round(r["predict_s_mean"], 4)})
            print(rows[-1], flush=True)
    wcsv(f"metrics_{family}.csv", rows)
    return rows, time.time() - t0


def cardinality_sweep():
    rng = np.random.default_rng(SEED + 1); rows = []
    for k in [10, 50, 150]:
        idx = rng.choice(k, size=N_TRAIN, p=zipf_probs(k)); eff = rng.normal(0, 1, k)
        X = pd.DataFrame({"cat": [f"c_{i:03d}" for i in idx]})
        y = (rng.random(N_TRAIN) < 1 / (1 + np.exp(-eff[idx]))).astype(int)
        for enc in ["OneHotEncoder", "BinaryEncoder", "TargetEncoder"]:
            times = []
            for _ in range(3):
                e = make_encoder(enc, cols=["cat"]); t0 = time.perf_counter(); Z = e.fit(X, y).transform(X); times.append(time.perf_counter() - t0)
            rows.append({"K": k, "observed_categories": int(X["cat"].nunique()), "encoder": enc, "n_output_columns": int(Z.shape[1]),
                         "fit_transform_s_median": round(float(np.median(times)), 5)})
            print(rows[-1], flush=True)
    wcsv("cardinality_scaling.csv", rows)


def act_unsupervised():
    _, s = branch("unsupervised"); dump("timing_unsupervised.json", {"seconds": s, "peak_rss_mib": peak_mib()})


def act_supervised():
    _, s = branch("supervised"); dump("timing_supervised.json", {"seconds": s, "peak_rss_mib": peak_mib()})


def act_contrast():
    t0 = time.time(); branch("contrast"); cardinality_sweep()
    dump("timing_contrast.json", {"seconds": time.time() - t0, "peak_rss_mib": peak_mib()})


def act_controls():
    t0 = time.time(); tr, te, _ = load_data()
    perm = []
    for enc in FAMILIES["supervised"]:
        r = cv_eval(enc, "LogisticRegression", target="y_perm")
        perm.append({"encoder": enc, "target": "y_perm", "auc_mean": round(r["auc_mean"], 6), "auc_std": round(r["auc_std"], 6),
                     "auc_min_fold": round(min(r["auc_folds"]), 6), "auc_max_fold": round(max(r["auc_folds"]), 6)}); print(perm[-1], flush=True)
    wcsv("leakage_control.csv", perm)
    rob = []
    for enc in ALL:
        e = make_encoder(enc).fit(tr[CATS + NUMS], tr["y"]); Z = e.transform(te[CATS + NUMS]).to_numpy(dtype=float)
        rob.append({"encoder": enc, "test_rows": len(te), "n_output_columns": Z.shape[1],
                    "nan_count": int(np.isnan(Z).sum()), "inf_count": int(np.isinf(Z).sum())})
    wcsv("unseen_missing_robustness.csv", rob)
    det = []
    for enc in ALL:
        mats, mets = [], []
        for _ in range(2):
            e = make_encoder(enc).fit(tr[CATS + NUMS], tr["y"]); mats.append(e.transform(te[CATS + NUMS]).to_numpy(dtype=float))
        a, b = cv_eval(enc, "LogisticRegression"), cv_eval(enc, "LogisticRegression")
        det.append({"encoder": enc, "matrix_max_abs_diff": float(np.max(np.abs(mats[0] - mats[1]))),
                    "auc_abs_diff": abs(a["auc_mean"] - b["auc_mean"]), "logloss_abs_diff": abs(a["logloss_mean"] - b["logloss_mean"])})
    wcsv("determinism.csv", det)
    dump("timing_controls.json", {"seconds": time.time() - t0, "peak_rss_mib": peak_mib()})


# ---------------------------------------------------------------- fan-in
def aggregate():
    rows = rcsv("metrics_unsupervised.csv") + rcsv("metrics_supervised.csv") + rcsv("metrics_contrast.csv")
    rob = {r["encoder"]: r for r in rcsv("unseen_missing_robustness.csv")}
    for r in rows:
        r["test_nan_count"] = rob[r["encoder"]]["nan_count"]; r["test_inf_count"] = rob[r["encoder"]]["inf_count"]
    wcsv("benchmark_summary.csv", rows)
    lr = {r["encoder"]: r for r in rows if r["model"] == "LogisticRegression"}
    c = []
    def add(i, d, ok, obs): c.append({"id": i, "criterion": d, "passed": bool(ok), "observed": obs})
    ordauc = float(lr["OrdinalEncoder"]["auc_mean"])
    for e in ["TargetEncoder", "CatBoostEncoder"]:
        a = float(lr[e]["auc_mean"])
        add(f"C1_{e}", f"{e}+LR 5-fold AUC >= 0.80 and >= Ordinal+0.05", a >= 0.80 and a - ordauc >= 0.05,
            {"auc": a, "ordinal_auc": ordauc, "delta": a - ordauc})
    hi = {r["encoder"]: r["cols_cat_high"] for r in rows if r["model"] == "LogisticRegression"}
    seen_high = load("dataset_meta.json")["train_categories_seen"]["cat_high"]
    ok1 = all(hi[e] == "1" for e in FAMILIES["supervised"])
    add("C2a", "supervised encoders map cat_high (K=150) to exactly 1 column", ok1, {e: hi[e] for e in FAMILIES["supervised"]})
    exp_bin = math.ceil(math.log2(150 + 1))
    add("C2b", f"BinaryEncoder maps cat_high to ceil(log2(K+1)) = {exp_bin} columns", hi["BinaryEncoder"] == str(exp_bin), hi["BinaryEncoder"])
    add("C2c", "OneHotEncoder maps cat_high to >= 100 columns", int(hi["OneHotEncoder"]) >= 100,
        {"columns": int(hi["OneHotEncoder"]), "train_categories_seen": seen_high})
    perm = rcsv("leakage_control.csv")
    add("C3", "permuted-target supervised encoders 5-fold AUC within [0.46, 0.54]",
        all(0.46 <= float(r["auc_mean"]) <= 0.54 for r in perm), {r["encoder"]: float(r["auc_mean"]) for r in perm})
    add("C4", "0 NaN and 0 Inf on held-out split (unseen + 5% missing) for all 12 encoders",
        all(r["nan_count"] == "0" and r["inf_count"] == "0" for r in rob.values()),
        {"total_nan": sum(int(r["nan_count"]) for r in rob.values()), "total_inf": sum(int(r["inf_count"]) for r in rob.values())})
    det = rcsv("determinism.csv")
    add("C5", "dual run max_abs_diff == 0.0 on encoded matrices and metrics",
        all(float(r["matrix_max_abs_diff"]) == 0 and float(r["auc_abs_diff"]) == 0 and float(r["logloss_abs_diff"]) == 0 for r in det),
        max(max(float(r["matrix_max_abs_diff"]), float(r["auc_abs_diff"]), float(r["logloss_abs_diff"])) for r in det))
    import category_encoders, sklearn
    rep = {"synthetic_data": True, "criteria": c, "passed": sum(x["passed"] for x in c), "total": len(c),
           "two_slot_speedup": "not measured (1-slot reference run only)",
           "category_encoders": category_encoders.__version__, "sklearn": sklearn.__version__}
    dump("validation_report.json", rep); print(json.dumps(rep, indent=1))


def gallery():
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    rows = rcsv("benchmark_summary.csv"); col = {"unsupervised": "tab:blue", "supervised": "tab:orange", "contrast": "tab:green"}
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), sharey=True)
    for ax, model in zip(axes, ["LogisticRegression", "HistGradientBoosting"]):
        for r in rows:
            if r["model"] != model: continue
            ax.scatter(int(r["n_output_columns"]), float(r["auc_mean"]), color=col[r["family"]], s=60)
            ax.annotate(r["encoder"].replace("Encoder", ""), (int(r["n_output_columns"]), float(r["auc_mean"])), fontsize=7, xytext=(3, 3), textcoords="offset points")
        ax.set_xscale("log"); ax.set_xlabel("output columns (log scale)"); ax.set_title(model); ax.grid(alpha=.3)
    axes[0].set_ylabel("5-fold CV ROC-AUC")
    for f, cc in col.items(): axes[1].scatter([], [], color=cc, label=f)
    axes[1].legend(); fig.suptitle("Accuracy vs. dimensionality of 12 category_encoders (synthetic data, seed 42)")
    fig.tight_layout(); fig.savefig(OUT / "fig1_auc_vs_dimensionality.png", dpi=130); plt.close(fig)

    sc = rcsv("cardinality_scaling.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3))
    for enc in ["OneHotEncoder", "BinaryEncoder", "TargetEncoder"]:
        s = [r for r in sc if r["encoder"] == enc]
        axes[0].plot([int(r["K"]) for r in s], [int(r["n_output_columns"]) for r in s], "o-", label=enc)
        axes[1].plot([int(r["K"]) for r in s], [1000 * float(r["fit_transform_s_median"]) for r in s], "o-", label=enc)
    axes[0].set_yscale("log"); axes[0].set_ylabel("output columns"); axes[1].set_ylabel("fit+transform (ms, median of 3)")
    for ax in axes: ax.set_xlabel("cardinality K"); ax.grid(alpha=.3); ax.legend()
    fig.suptitle("Cardinality scaling: O(K) vs O(log K) vs O(1) (synthetic, n=6000)"); fig.tight_layout()
    fig.savefig(OUT / "fig2_cardinality_scaling.png", dpi=130); plt.close(fig)

    perm = {r["encoder"]: float(r["auc_mean"]) for r in rcsv("leakage_control.csv")}
    real = {r["encoder"]: float(r["auc_mean"]) for r in rows if r["model"] == "LogisticRegression"}
    enc = FAMILIES["supervised"]; x = np.arange(len(enc))
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(x - .2, [real[e] for e in enc], .4, label="real target y"); ax.bar(x + .2, [perm[e] for e in enc], .4, label="permuted target y_perm")
    ax.axhspan(0.46, 0.54, color="grey", alpha=.25, label="chance band [0.46, 0.54]")
    ax.set_xticks(x); ax.set_xticklabels([e.replace("Encoder", "") for e in enc]); ax.set_ylim(0.4, 1.0)
    ax.set_ylabel("5-fold CV ROC-AUC (LogisticRegression)"); ax.legend(); ax.set_title("Target-leakage negative control inside sklearn Pipeline")
    fig.tight_layout(); fig.savefig(OUT / "fig3_leakage_negative_control.png", dpi=130); plt.close(fig)

    from sklearn.model_selection import cross_val_predict
    tr, _, _ = load_data(); eff = [r for r in rcsv("true_effects.csv") if r["feature"] == "cat_high"]
    import category_encoders as ce
    e = ce.TargetEncoder(cols=["cat_high"]).fit(tr[["cat_high"]], tr["y"])
    enc_map = e.transform(pd.DataFrame({"cat_high": [r["category"] for r in eff]}))["cat_high"].to_numpy()
    cnt = np.array([int(r["train_count"]) for r in eff]); tru = np.array([float(r["true_log_odds"]) for r in eff])
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    axes[0].bar(np.arange(150), cnt, color="tab:purple"); axes[0].set_yscale("log"); axes[0].set_xlabel("cat_high category rank")
    axes[0].set_ylabel("training rows"); axes[0].set_title("Zipf long tail of cat_high (synthetic, K=150)")
    p = axes[1].scatter(tru, enc_map, c=np.log10(cnt + 1), cmap="viridis", s=18)
    axes[1].set_xlabel("true per-category log-odds"); axes[1].set_ylabel("TargetEncoder value (smoothed P(y=1))")
    axes[1].set_title("Target encoding recovers the latent effect; rare categories shrink"); fig.colorbar(p, ax=axes[1], label="log10(count+1)")
    fig.tight_layout(); fig.savefig(OUT / "fig4_zipf_and_target_encoding.png", dpi=130); plt.close(fig)

    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for p_ in sorted(OUT.glob("*.csv")) + sorted(OUT.glob("*.json")) + sorted(OUT.glob("*.png")):
            tf.add(p_, arcname=f"results/{p_.name}")
    dump("gallery_meta.json", {"figures": sorted(x.name for x in OUT.glob("*.png")), "bundle_sha256": sha(OUT / "results-bundle.tar.gz")})


ACTS = {"generate-dataset": generate, "unsupervised-encoders": act_unsupervised, "supervised-encoders": act_supervised,
        "contrast-and-cardinality": act_contrast, "leakage-and-determinism": act_controls,
        "aggregate-and-validate": aggregate, "generate-gallery": gallery}

if __name__ == "__main__":
    t0 = time.time(); ACTS[sys.argv[1]]()
    print(f"[{sys.argv[1]}] done in {time.time() - t0:.1f}s peak_rss={peak_mib()} MiB", flush=True)
