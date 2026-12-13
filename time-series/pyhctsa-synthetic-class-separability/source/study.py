"""pyhctsa synthetic five-class separability study. All series are synthetic (seeded); no empirical data.

Subcommands: generate, extract-stochastic, extract-oscillatory, extract-shuffled, classify, render.
Outputs go to ./outputs; dependency outputs are read from ./inputs (or ./outputs when produced by the same activity).
"""
import csv
import gzip
import hashlib
import io
import json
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
N_PER_CLASS = 20
LENGTH = 500
CLASSES = ["white_noise", "ar1_phi0.9", "random_walk", "sine_plus_noise", "logistic_r3.9"]
STOCH = [0, 1, 2]
OSC = [3, 4]
CONFIG = "feature_subset.yaml"
N_REPEAT = 10
CV_FOLDS = 5
N_SHUFFLES = 20
ACC_MIN = 0.90
NULL_MAX = 0.35
FINITE_MIN = 0.90


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def write_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def read_json(name):
    return json.loads(locate(name).read_text())


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        w = csv.writer(handle, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def sha(arr):
    return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()


def make_series():
    rng = np.random.default_rng(SEED)
    data, labels = [], []
    for c in range(5):
        for _ in range(N_PER_CLASS):
            if c == 0:
                x = rng.normal(size=LENGTH)
            elif c == 1:
                e = rng.normal(size=LENGTH + 100)
                z = np.zeros(LENGTH + 100)
                for t in range(1, LENGTH + 100):
                    z[t] = 0.9 * z[t - 1] + e[t]
                x = z[100:]
            elif c == 2:
                x = np.cumsum(rng.normal(size=LENGTH))
            elif c == 3:
                phase = rng.uniform(0, 2 * np.pi)
                x = np.sin(2 * np.pi * np.arange(LENGTH) / 50.0 + phase) + 0.5 * rng.normal(size=LENGTH)
            else:
                v = rng.uniform(0.1, 0.9)
                z = np.zeros(LENGTH + 100)
                for t in range(LENGTH + 100):
                    v = 3.9 * v * (1 - v)
                    z[t] = v
                x = z[100:]
            data.append(x)
            labels.append(c)
    return np.array(data), np.array(labels)


def load_series():
    d = np.load(locate("series.npz"))
    return d["data"], d["labels"]


def extract(data):
    from pyhctsa.calculator import FeatureCalculator

    fc = FeatureCalculator(config_path=str(Path(__file__).with_name(CONFIG)))
    t = time.perf_counter()
    df = fc.extract(np.asarray(data, dtype=float))
    return df, time.perf_counter() - t


def save_features(name, df, labels, series_ids, seconds):
    df = df.copy()
    df.insert(0, "label", labels)
    df.insert(0, "series_id", series_ids)
    df.to_csv(OUT / name, index=False, float_format="%.12g")
    write_json(name.replace(".csv", "-timing.json"), {"n_series": len(df), "n_features": df.shape[1] - 2, "extract_seconds": round(seconds, 3),
                                                      "seconds_per_series": round(seconds / len(df), 3)})


def read_features(name):
    import pandas as pd

    return pd.read_csv(locate(name))


# ---------------------------------------------------------------- activities
def generate():
    import pyhctsa

    data, labels = make_series()
    data2, _l2 = make_series()
    np.savez_compressed(OUT / "series.npz", data=data, labels=labels)
    write_json("generator.json", {
        "seed": SEED, "classes": CLASSES, "series_per_class": N_PER_CLASS, "length": LENGTH,
        "sha256_series": sha(data), "sha256_second_generation": sha(data2), "identical_across_two_generations": bool(sha(data) == sha(data2)),
        "versions": {"pyhctsa": getattr(pyhctsa, "__version__", "2.0.0"), "numpy": np.__version__},
        "synthetic": True,
        "note": "AR(1) phi=0.9 with 100 burn-in steps; sine period 50 samples plus N(0,0.25) noise; logistic map r=3.9 after 100 transient steps.",
    })


def extract_branch(classes, name):
    data, labels = load_series()
    idx = [i for i, c in enumerate(labels) if c in classes]
    df, sec = extract(data[idx])
    save_features(name, df, [CLASSES[labels[i]] for i in idx], [f"s{i:03d}" for i in idx], sec)


def extract_stochastic():
    extract_branch(STOCH, "features-stochastic.csv")


def extract_oscillatory():
    extract_branch(OSC, "features-oscillatory.csv")


def extract_shuffled():
    data, labels = load_series()
    rng = np.random.default_rng(SEED + 1)
    idx = [i for i, c in enumerate(labels) if c in (1, 4)]
    shuf = np.array([rng.permutation(data[i]) for i in idx])
    df, sec = extract(shuf)
    save_features("features-shuffled.csv", df, ["shuffled_" + CLASSES[labels[i]] for i in idx], [f"s{i:03d}" for i in idx], sec)
    rep = [i for c in range(5) for i in range(c * N_PER_CLASS, c * N_PER_CLASS + 2)]
    df2, sec2 = extract(data[rep])
    save_features("features-repeat.csv", df2, [CLASSES[labels[i]] for i in rep], [f"s{i:03d}" for i in rep], sec2)


def prep(X):
    X = X.replace([np.inf, -np.inf], np.nan)
    keep = X.columns[X.notna().all(axis=0) & (X.std(axis=0) > 0)]
    return X[keep]


def cv_accuracy(X, y, seed, folds=CV_FOLDS):
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    pipe = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, random_state=seed))
    return float(np.mean(cross_val_score(pipe, X, y, cv=cv)))


def classify():
    import pandas as pd

    a, b = read_features("features-stochastic.csv"), read_features("features-oscillatory.csv")
    shf, rep = read_features("features-shuffled.csv"), read_features("features-repeat.csv")
    allf = pd.concat([a, b], ignore_index=True).sort_values("series_id").reset_index(drop=True)
    cols = [c for c in allf.columns if c not in ("series_id", "label")]
    X = allf[cols].astype(float)
    finite_frac = float(np.isfinite(X.values).mean())
    col_finite = np.isfinite(X.values).all(axis=0)
    failing = [c for c, ok in zip(cols, col_finite) if not ok]
    write_csv("features-with-nonfinite-values.csv", ["feature"], [[c] for c in failing])
    y = allf["label"].map({c: i for i, c in enumerate(CLASSES)}).values
    Xp = prep(X)
    acc = cv_accuracy(Xp.values, y, SEED)
    rng = np.random.default_rng(SEED)
    nulls = [cv_accuracy(Xp.values, rng.permutation(y), SEED) for _ in range(N_SHUFFLES)]
    # repeatability on the repeat subset
    merged = allf.set_index("series_id").loc[rep["series_id"]]
    R = rep.set_index("series_id")[cols].astype(float)
    M = merged[cols].astype(float)
    both = np.isfinite(R.values) & np.isfinite(M.values)
    diff = np.where(both, np.abs(R.values - M.values), 0.0)
    nonfinite_mismatch = (np.isfinite(R.values) != np.isfinite(M.values)).any(axis=0)
    col_diff = (diff.max(axis=0) > 1e-8) | nonfinite_mismatch
    differing = [c for c, d in zip(cols, col_diff) if d]
    write_csv("repeatability-differing-features.csv", ["feature", "max_abs_difference"],
              [[c, f"{diff[:, i].max():.6g}" if not nonfinite_mismatch[i] else "finite/non-finite mismatch"] for i, c in enumerate(cols) if col_diff[i]])
    # structure-destroyed control: white noise vs ar1 (original) and white noise vs shuffled ar1
    wn = allf[allf["label"] == CLASSES[0]]
    ar = allf[allf["label"] == CLASSES[1]]
    sh = shf[shf["label"] == "shuffled_" + CLASSES[1]]
    def pair_acc(p, q):
        Z = pd.concat([p, q], ignore_index=True)
        Zp = prep(Z[cols].astype(float))
        return cv_accuracy(Zp.values, np.array([0] * len(p) + [1] * len(q)), SEED)
    ctrl = {"white_vs_ar1_original": pair_acc(wn, ar), "white_vs_ar1_shuffled": pair_acc(wn, sh)}
    shf_l = shf[shf["label"] == "shuffled_" + CLASSES[4]]
    lg = allf[allf["label"] == CLASSES[4]]
    ctrl["logistic_original_vs_shuffled"] = pair_acc(lg, shf_l)
    write_csv("classification-summary.csv", ["quantity", "value"], [
        ["n_series", len(allf)], ["n_features_extracted", len(cols)], ["finite_fraction", f"{finite_frac:.6f}"],
        ["n_features_used_after_dropping_nonfinite_or_constant", Xp.shape[1]], ["cv_accuracy_real_labels", f"{acc:.4f}"],
        ["cv_accuracy_shuffled_mean", f"{np.mean(nulls):.4f}"], ["cv_accuracy_shuffled_max", f"{np.max(nulls):.4f}"],
        ["cv_accuracy_shuffled_min", f"{np.min(nulls):.4f}"], ["n_repeat_features_differing_gt_1e-8", len(differing)],
        *[[k, f"{v:.4f}"] for k, v in ctrl.items()]])
    write_csv("shuffled-null-accuracies.csv", ["shuffle", "cv_accuracy"], [[i, f"{v:.4f}"] for i, v in enumerate(nulls)])
    gen = read_json("generator.json")
    n_feat = len(cols)
    checks = {
        "C1_data_identical_across_two_generations": {"passed": bool(gen["identical_across_two_generations"]), "criterion": "SHA-256 of the generated array identical across two generations", "observed": {"sha256": gen["sha256_series"]}},
        "C2_feature_matrix_and_finite_fraction": {"passed": bool(len(allf) == 100 and finite_frac >= FINITE_MIN), "criterion": f"100 rows and at least 90% of the {n_feat} extracted subset features finite (full default set has 6406; not used, see README)", "observed": {"rows": len(allf), "features": n_feat, "finite_fraction_of_values": finite_frac, "n_features_with_any_nonfinite": len(failing)}},
        "C3_cv_accuracy_real_labels": {"passed": bool(acc >= ACC_MIN), "criterion": "5-fold stratified CV accuracy >= 0.90", "observed": {"accuracy": acc}},
        "C4_shuffled_label_null": {"passed": bool(np.mean(nulls) <= NULL_MAX), "criterion": "mean accuracy over 20 label shuffles <= 0.35", "observed": {"mean": float(np.mean(nulls)), "max": float(np.max(nulls))}},
        "C5_repeatability": {"passed": len(differing) == 0, "criterion": "re-extraction of 10 series equal within 1e-8 for all features", "observed": {"n_features_differing": len(differing), "examples": differing[:10]}},
    }
    write_json("validation-report.json", {"checks": checks, "all_passed": all(c["passed"] for c in checks.values()), "control_branch_accuracies": ctrl,
                                          "note": "C5 as written allows excluding stochastic features; no feature was excluded here, differing features are listed instead."})


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    from sklearn.decomposition import PCA
    from sklearn.feature_selection import f_classif
    from sklearn.preprocessing import StandardScaler

    allf = pd.concat([read_features("features-stochastic.csv"), read_features("features-oscillatory.csv")], ignore_index=True)
    cols = [c for c in allf.columns if c not in ("series_id", "label")]
    X = prep(allf[cols].astype(float))
    y = allf["label"].map({c: i for i, c in enumerate(CLASSES)}).values
    order = np.argsort(y, kind="stable")
    Z = StandardScaler().fit_transform(X.values)
    P = PCA(n_components=2, random_state=SEED).fit_transform(Z)
    fig, ax = plt.subplots(figsize=(6.5, 5))
    for i, c in enumerate(CLASSES):
        ax.scatter(P[y == i, 0], P[y == i, 1], s=22, label=c)
    ax.set_xlabel("PC1")
    ax.set_ylabel("PC2")
    ax.set_title("Synthetic series in pyhctsa feature space (PCA, 100 series)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(OUT / "feature-embedding.png", dpi=140)
    F, _p = f_classif(Z, y)
    top = np.argsort(np.nan_to_num(F))[::-1][:40]
    fig2, ax2 = plt.subplots(figsize=(9, 5.5))
    im = ax2.imshow(np.clip(Z[order][:, top].T, -3, 3), aspect="auto", cmap="RdBu_r", vmin=-3, vmax=3)
    ax2.set_xlabel("series (sorted by class, 20 each)")
    ax2.set_ylabel("40 highest-F features")
    ax2.set_yticks([])
    ax2.set_title("Feature heatmap (z-scored, clipped at 3)")
    fig2.colorbar(im, ax=ax2)
    fig2.tight_layout()
    fig2.savefig(OUT / "feature-heatmap.png", dpi=140)
    summ = {r["quantity"]: float(r["value"]) for r in csv.DictReader(open(locate("classification-summary.csv"))) if r["value"].replace(".", "", 1).isdigit()}
    nulls = [float(r["cv_accuracy"]) for r in csv.DictReader(open(locate("shuffled-null-accuracies.csv")))]
    fig3, ax3 = plt.subplots(1, 2, figsize=(10, 4))
    ax3[0].hist(nulls, bins=10, color="#999999", label="20 label shuffles")
    ax3[0].axvline(summ["cv_accuracy_real_labels"], color="#ee6677", label="real labels")
    ax3[0].axvline(0.2, color="k", ls=":", label="chance 0.20")
    ax3[0].axvline(NULL_MAX, color="k", ls="--", label="null limit 0.35")
    ax3[0].set_xlabel("5-fold CV accuracy")
    ax3[0].legend(fontsize=7)
    ax3[0].set_title("Real labels against shuffled-label null")
    ks = ["white_vs_ar1_original", "white_vs_ar1_shuffled", "logistic_original_vs_shuffled"]
    ax3[1].bar(range(3), [summ[k] for k in ks], color="#4477aa")
    ax3[1].set_xticks(range(3))
    ax3[1].set_xticklabels(["white vs AR(1)", "white vs shuffled AR(1)", "logistic vs shuffled logistic"], fontsize=7)
    ax3[1].axhline(0.5, color="k", ls=":")
    ax3[1].set_ylabel("2-class CV accuracy")
    ax3[1].set_title("Structure-destroyed control (chance 0.5)")
    fig3.tight_layout()
    fig3.savefig(OUT / "accuracy-vs-shuffled-null.png", dpi=140)
    files = ["generator.json", "features-stochastic.csv", "features-oscillatory.csv", "features-shuffled.csv", "features-repeat.csv", "features-stochastic-timing.json",
             "features-oscillatory-timing.json", "features-shuffled-timing.json", "features-repeat-timing.json", "classification-summary.csv", "shuffled-null-accuracies.csv",
             "features-with-nonfinite-values.csv", "repeatability-differing-features.csv", "validation-report.json", "feature-embedding.png", "feature-heatmap.png", "accuracy-vs-shuffled-null.png"]
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        for f in files:
            data = (OUT / f).read_bytes() if (OUT / f).exists() else locate(f).read_bytes()
            (OUT / f).write_bytes(data)
            info = tarfile.TarInfo(f)
            info.size, info.mtime, info.uid, info.gid = len(data), 0, 0, 0
            tar.addfile(info, io.BytesIO(data))
    with open(OUT / "results-bundle.tar.gz", "wb") as handle:
        with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0) as gz:
            gz.write(raw.getvalue())


if __name__ == "__main__":
    {"generate": generate, "extract-stochastic": extract_stochastic, "extract-oscillatory": extract_oscillatory, "extract-shuffled": extract_shuffled,
     "classify": classify, "render": render}[sys.argv[1]]()
