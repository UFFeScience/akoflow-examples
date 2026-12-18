"""Vigilance-controlled ART clustering (FuzzyART, GaussianART, HypersphereART) with artlib 0.1.12
(AkoFlow Community Explorer #1419; method adaptation of Melton, Tanksley & Wunsch, JOSS 2025, MIT).

All data are SYNTHETIC: sklearn make_blobs (N=1200, 6 centers, 4 features, std 0.45, seed 42),
min-max normalised to [0, 1], plus a null control in which each feature column is permuted
independently (seed 123), which destroys the joint cluster structure.
"""
import csv, hashlib, json, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings("ignore")
SEED, NULL_SEED, N, K, D, STD = 42, 123, 1200, 6, 4, 0.45
RHOS = [0.30, 0.50, 0.70, 0.85]
MODELS = ["fuzzy_art", "gaussian_art", "hypersphere_art"]
LABEL = {"fuzzy_art": "FuzzyART", "gaussian_art": "GaussianART", "hypersphere_art": "HypersphereART"}
# Parameters: FuzzyART alpha/beta from the issue; HypersphereART r_hat=0.8 and beta=1.0 follow
# examples/demo_hypersphere_art.py; GaussianART sigma_init=0.5 per dimension follows
# examples/demo_gaussian_art.py (alpha library default 1e-10).
PARAMS = {
    "fuzzy_art": {"alpha": 0.01, "beta": 1.0},
    "gaussian_art": {"sigma_init": [0.5] * D, "alpha": 1e-10},
    "hypersphere_art": {"alpha": 0.01, "beta": 1.0, "r_hat": 0.8},
}
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(name, obj): (OUT / name).write_text(json.dumps(obj, indent=1, default=float))
def load(name): return json.loads((OUT / name).read_text())
def peak_mib(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def savefig(fig, name):
    import matplotlib.pyplot as plt
    fig.savefig(OUT / name, dpi=150, bbox_inches="tight"); plt.close(fig)


def make(kind, rho):
    from artlib import FuzzyART, GaussianART, HypersphereART
    p = PARAMS[kind]
    if kind == "fuzzy_art": return FuzzyART(rho=rho, alpha=p["alpha"], beta=p["beta"])
    if kind == "gaussian_art": return GaussianART(rho=rho, sigma_init=np.array(p["sigma_init"]), alpha=p["alpha"])
    return HypersphereART(rho=rho, alpha=p["alpha"], beta=p["beta"], r_hat=p["r_hat"])


def data(name):
    arr = np.loadtxt(OUT / name, delimiter=",", skiprows=1)
    return arr[:, :D], arr[:, D].astype(int)


def fit(kind, rho, X, y):
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
    m = make(kind, rho)
    Xp = m.prepare_data(X)
    t = time.perf_counter(); m.fit(Xp); fit_s = time.perf_counter() - t
    pred = np.asarray(m.labels_, dtype=int)
    ari = float(adjusted_rand_score(y, pred)); nmi = float(normalized_mutual_info_score(y, pred))
    finite = bool(np.isfinite([ari, nmi]).all() and all(np.isfinite(np.asarray(w, dtype=float)).all() for w in m.W))
    return {"model": LABEL[kind], "rho": rho, "ari": ari, "nmi": nmi, "n_clusters": int(m.n_clusters),
            "fit_seconds": round(fit_s, 4), "finite": finite}, pred


def write_csv(name, X, y):
    with open(OUT / name, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow([f"x{i}" for i in range(D)] + ["label"])
        for row, lab in zip(X, y): w.writerow([f"{v:.10f}" for v in row] + [int(lab)])


def act_prepare():
    from sklearn.datasets import make_blobs
    X, y = make_blobs(n_samples=N, centers=K, n_features=D, cluster_std=STD, random_state=SEED)
    X = (X - X.min(0)) / (X.max(0) - X.min(0))
    rng = np.random.default_rng(NULL_SEED)
    Xn = np.column_stack([X[rng.permutation(N), j] for j in range(D)])
    write_csv("dataset_real.csv", X, y); write_csv("dataset_null.csv", Xn, y)
    dump("dataset_manifest.json", {"synthetic": True, "generator": "sklearn.datasets.make_blobs", "n_samples": N,
         "centers": K, "n_features": D, "cluster_std": STD, "random_state": SEED, "normalisation": "min-max to [0,1]",
         "null_control": f"each column permuted independently, numpy default_rng({NULL_SEED})",
         "class_counts": np.bincount(y).tolist(),
         "sha256": {f: sha(OUT / f) for f in ["dataset_real.csv", "dataset_null.csv"]}, "peak_rss_mib": peak_mib()})


def act_branch(kind):
    X, y = data("dataset_real.csv")
    t = time.perf_counter(); rows, preds = [], {}
    for rho in RHOS:
        r, p = fit(kind, rho, X, y); rows.append(r); preds[rho] = p
    best = max(rows, key=lambda r: (r["ari"], r["nmi"]))
    np.save(OUT / f"{kind}_best_pred.npy", preds[best["rho"]])
    dump(f"{kind}_metrics.json", {"model": LABEL[kind], "params": PARAMS[kind], "sweep": rows, "best": best,
         "activity_seconds": round(time.perf_counter() - t, 3), "peak_rss_mib": peak_mib()})


def act_null_det():
    from sklearn.metrics import adjusted_rand_score
    X, y = data("dataset_real.csv"); Xn, _ = data("dataset_null.csv")
    # The control runs every family on the null data at each rho, and the best real-data configuration
    # (selected by ARI) of each family; the activity is independent of the sweep branches.
    t = time.perf_counter(); null_rows = []
    for kind in MODELS:
        for rho in RHOS:
            r, _ = fit(kind, rho, Xn, y); null_rows.append(r)
    a, pa = fit("fuzzy_art", 0.70, X, y); b, pb = fit("fuzzy_art", 0.70, X, y)
    keys = ["ari", "nmi", "n_clusters"]
    dump("control_determinism_metrics.json", {"null": null_rows,
         "determinism": {"model": "FuzzyART", "rho": 0.70, "run_a": a, "run_b": b,
                         "ari_between_runs": float(adjusted_rand_score(pa, pb)),
                         "labels_identical": bool(np.array_equal(pa, pb)),
                         "max_abs_diff": max(abs(a[k] - b[k]) for k in keys)},
         "activity_seconds": round(time.perf_counter() - t, 3), "peak_rss_mib": peak_mib()})


def act_aggregate():
    br = {k: load(f"{k}_metrics.json") for k in MODELS}; cd = load("control_determinism_metrics.json")
    c = []
    def add(i, d, ok, obs): c.append({"id": i, "criterion": d, "passed": (None if ok is None else bool(ok)), "observed": obs})
    best = {k: br[k]["best"] for k in MODELS}
    finite = all(r["finite"] for k in MODELS for r in br[k]["sweep"]) and all(r["finite"] for r in cd["null"])
    good = [LABEL[k] for k in MODELS if best[k]["ari"] >= 0.80 and best[k]["nmi"] >= 0.82]
    add(1, ">=2 of 3 families best ARI>=0.80 and NMI>=0.82; 0 NaN/Inf", len(good) >= 2 and finite,
        {"passing": good, "finite": finite, **{LABEL[k]: {"rho": best[k]["rho"], "ari": round(best[k]["ari"], 4), "nmi": round(best[k]["nmi"], 4)} for k in MODELS}})
    mono = {}
    for k in ["fuzzy_art", "hypersphere_art"]:
        n = {r["rho"]: r["n_clusters"] for r in br[k]["sweep"]}; mono[LABEL[k]] = {"n_0.30": n[0.30], "n_0.85": n[0.85]}
    add(2, "n_clusters(0.85) >= n_clusters(0.30) for FuzzyART and HypersphereART",
        all(v["n_0.85"] >= v["n_0.30"] for v in mono.values()), mono)
    top = max(MODELS, key=lambda k: best[k]["ari"])
    nb = [r for r in cd["null"] if r["model"] == LABEL[top] and r["rho"] == best[top]["rho"]][0]
    add(3, "null ARI<=0.05, NMI<=0.08, ARI_best-ARI_null>=0.75 (best configuration)",
        nb["ari"] <= 0.05 and nb["nmi"] <= 0.08 and best[top]["ari"] - nb["ari"] >= 0.75,
        {"model": LABEL[top], "rho": best[top]["rho"], "ari_null": round(nb["ari"], 4), "nmi_null": round(nb["nmi"], 4),
         "margin": round(best[top]["ari"] - nb["ari"], 4), "max_null_ari_any_config": round(max(r["ari"] for r in cd["null"]), 4)})
    d = cd["determinism"]
    add(4, "FuzzyART repeat: ARI between runs == 1.0, max_abs_diff <= 1e-12",
        d["ari_between_runs"] == 1.0 and d["max_abs_diff"] <= 1e-12, {"ari_between_runs": d["ari_between_runs"], "max_abs_diff": d["max_abs_diff"]})
    add(5, "2-slot makespan speedup >= 1.25x", None, "not measured (only the 1-slot reference run was executed)")
    need = ["dataset_real.csv", "dataset_null.csv", "dataset_manifest.json", "control_determinism_metrics.json"] + [f"{k}_metrics.json" for k in MODELS]
    add(6, "all expected tables exist and are non-empty (figures checked by render-gallery)",
        all((OUT / f).exists() and (OUT / f).stat().st_size > 0 for f in need), need)
    with open(OUT / "benchmark_summary.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["dataset", "model", "rho", "ari", "nmi", "n_clusters", "fit_seconds"])
        for k in MODELS:
            for r in br[k]["sweep"]: w.writerow(["real", r["model"], r["rho"], f"{r['ari']:.6f}", f"{r['nmi']:.6f}", r["n_clusters"], r["fit_seconds"]])
        for r in cd["null"]: w.writerow(["null", r["model"], r["rho"], f"{r['ari']:.6f}", f"{r['nmi']:.6f}", r["n_clusters"], r["fit_seconds"]])
    dump("validation_report.json", {"criteria": c, "best_model": LABEL[top], "best_key": top, "peak_rss_mib": peak_mib()})
    lines = ["# Validation report (#1419)", ""] + [f"- C{x['id']} {'PASS' if x['passed'] else ('NOT MEASURED' if x['passed'] is None else 'FAIL')}: {x['criterion']} -> {json.dumps(x['observed'])}" for x in c]
    (OUT / "validation_report.md").write_text("\n".join(lines) + "\n")


def act_gallery():
    import matplotlib.pyplot as plt
    from sklearn.decomposition import PCA
    X, y = data("dataset_real.csv"); Xn, _ = data("dataset_null.csv")
    br = {k: load(f"{k}_metrics.json") for k in MODELS}; cd = load("control_determinism_metrics.json"); v = load("validation_report.json")
    colors = {"fuzzy_art": "tab:blue", "gaussian_art": "tab:orange", "hypersphere_art": "tab:green"}
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for k in MODELS:
        s = br[k]["sweep"]; r = [q["rho"] for q in s]
        ax[0].plot(r, [q["ari"] for q in s], "o-", color=colors[k], label=f"{LABEL[k]} ARI")
        ax[0].plot(r, [q["nmi"] for q in s], "s--", color=colors[k], alpha=.6, label=f"{LABEL[k]} NMI")
        ax[1].plot(r, [q["n_clusters"] for q in s], "o-", color=colors[k], label=LABEL[k])
    ax[0].axhline(0.80, color="grey", lw=.8, ls=":"); ax[0].set(xlabel="vigilance rho", ylabel="score", title="Cluster recovery vs vigilance", ylim=(-0.05, 1.05))
    ax[1].axhline(K, color="grey", lw=.8, ls=":"); ax[1].set(xlabel="vigilance rho", ylabel="learned categories", yscale="log", title="Category proliferation (true k = 6)")
    ax[0].legend(fontsize=7); ax[1].legend(fontsize=8); fig.suptitle("artlib 0.1.12 on SYNTHETIC make_blobs data (N=1200, 4-D)")
    savefig(fig, "vigilance_tradeoff.png")
    P = PCA(2, random_state=SEED).fit(X); Z = P.transform(X)
    fig, ax = plt.subplots(1, 4, figsize=(16, 4))
    ax[0].scatter(Z[:, 0], Z[:, 1], c=y, cmap="tab10", s=5); ax[0].set_title("Ground truth (6 synthetic clusters)")
    for a, k in zip(ax[1:], MODELS):
        b = br[k]["best"]; p = np.load(OUT / f"{k}_best_pred.npy")
        a.scatter(Z[:, 0], Z[:, 1], c=p % 20, cmap="tab20", s=5)
        a.set_title(f"{LABEL[k]} rho={b['rho']}\nARI={b['ari']:.3f}, {b['n_clusters']} categories", fontsize=9)
    for a in ax: a.set_xticks([]); a.set_yticks([])
    fig.suptitle("Best-vigilance assignments, PCA projection of the 4-D data"); savefig(fig, "cluster_prototypes_2d.png")
    fig, ax = plt.subplots(figsize=(8, 4)); w = .2; xs = np.arange(len(MODELS))
    nullbest = [[r for r in cd["null"] if r["model"] == LABEL[k] and r["rho"] == br[k]["best"]["rho"]][0] for k in MODELS]
    ax.bar(xs - 1.5 * w, [br[k]["best"]["ari"] for k in MODELS], w, label="ARI real")
    ax.bar(xs - .5 * w, [n["ari"] for n in nullbest], w, label="ARI null")
    ax.bar(xs + .5 * w, [br[k]["best"]["nmi"] for k in MODELS], w, label="NMI real")
    ax.bar(xs + 1.5 * w, [n["nmi"] for n in nullbest], w, label="NMI null")
    ax.set_xticks(xs, [LABEL[k] for k in MODELS]); ax.set_ylim(0, 1.05); ax.legend(fontsize=8)
    ax.set_title(f"Real vs column-permuted null (same rho); FuzzyART repeat ARI = {cd['determinism']['ari_between_runs']:.3f}")
    savefig(fig, "negative_control_comparison.png")
    fig, ax = plt.subplots(1, 2, figsize=(9, 4))
    for a, M, t in ((ax[0], X, "real"), (ax[1], Xn, "null (columns permuted)")):
        a.scatter(M[:, 0], M[:, 1], c=y, cmap="tab10", s=4); a.set(xlabel="x0", ylabel="x1", title=f"SYNTHETIC data: {t}")
    savefig(fig, "dataset_real_vs_null.png")
    figs = sorted(x.name for x in OUT.glob("*.png"))
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for f in sorted(OUT.iterdir()):
            if f.name != "results-bundle.tar.gz" and f.suffix != ".npy": tf.add(f, arcname=f"results/{f.name}")
    dump("gallery_meta.json", {"figures": figs, "bundle_sha256": sha(OUT / "results-bundle.tar.gz"), "peak_rss_mib": peak_mib()})
    print(json.dumps(v["criteria"], indent=1))


ACTS = {"prepare-dataset": act_prepare, "fuzzy-art": lambda: act_branch("fuzzy_art"),
        "gaussian-art": lambda: act_branch("gaussian_art"), "hypersphere-art": lambda: act_branch("hypersphere_art"),
        "null-control-determinism": act_null_det, "aggregate-and-validate": act_aggregate, "render-gallery": act_gallery}

if __name__ == "__main__":
    ACTS[sys.argv[1]]()
