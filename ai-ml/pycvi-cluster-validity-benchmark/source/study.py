"""PyCVI internal Cluster Validity Indices benchmark (Galmiche, JOSS 2024, doi:10.21105/joss.06841).
Real packaged data: zelnik1 (Barton benchmark) and Trace (UCR archive) shipped inside pycvi@01a78ae (MIT)."""
import csv, hashlib, json, os, resource, sys, tarfile, time
from pathlib import Path
import warnings
import numpy as np
warnings.filterwarnings("ignore", category=FutureWarning)

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
K_MAX = 10
SEED = 42
SCEN = {
    "barton_kmeans": dict(data=("zelnik1", "barton"), model="kmeans", ts=False, title="zelnik1 (static) + KMeans"),
    "barton_agglomerative": dict(data=("zelnik1", "barton"), model="agglo", ts=False, title="zelnik1 (static) + Agglomerative single linkage"),
    "ucr_tskmeans_msm": dict(data=("Trace", "UCR"), model="tskmeans", ts=True, title="Trace (UCR) + TimeSeriesKMeans MSM (ts_dist)"),
    "ucr_kmeans_euclidean": dict(data=("Trace", "UCR"), model="kmeans", ts=False, title="Trace (UCR) + KMeans Euclidean"),
}
CORE12 = ["Hartigan", "CalinskiHarabasz", "GapStatistic", "Silhouette", "ScoreFunction", "MaulikBandyopadhyay",
          "SD", "SDbw", "Dunn", "XB", "XB_star", "DB"]


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def stats(name, t0):
    return {"activity": name, "wall_s": round(time.time() - t0, 3),
            "cpu_s": round(time.process_time(), 3),
            "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}


def wjson(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=1, default=float))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def prepare():
    t0 = time.time()
    import pycvi
    from pycvi.datasets.benchmark import load_data
    base = Path(pycvi.__file__).parent / "datasets"
    man = {"pycvi_commit": "01a78ae6a47763097d14445f33e9e14021cfe66b", "datasets": {}}
    for name, src in [("zelnik1", "barton"), ("Trace", "UCR")]:
        X, y = load_data(name, src)
        X = np.asarray(X, dtype=float); y = np.asarray(y)
        np.savez(OUT / f"data_{name}.npz", X=X, y=y)
        files = sorted(base.rglob(f"{name}_*.csv"))
        labels, counts = np.unique(y, return_counts=True)
        man["datasets"][name] = {"shape": list(X.shape), "n_classes": int(len(labels)),
                                 "class_counts": {str(l): int(c) for l, c in zip(labels, counts)},
                                 "finite": bool(np.isfinite(X).all()),
                                 "files": {f.name: {"bytes": f.stat().st_size, "sha256": sha(f)} for f in files}}
    assert man["datasets"]["zelnik1"]["n_classes"] == 3 and man["datasets"]["Trace"]["n_classes"] == 4
    man.update(stats("prepare-datasets", t0))
    wjson("dataset_manifest.json", man)
    print(json.dumps(man, indent=1))


def evaluate(key):
    t0 = time.time()
    from sklearn.cluster import AgglomerativeClustering, KMeans
    from sklearn.preprocessing import StandardScaler
    from aeon.clustering import TimeSeriesKMeans
    from pycvi.cluster import generate_all_clusterings, get_clustering
    from pycvi.cvi import CVIs
    from pycvi.compute_scores import compute_all_scores
    from pycvi.vi import variation_information
    from pycvi.exceptions import SelectionError
    s = SCEN[key]
    d = np.load(locate(f"data_{s['data'][0]}.npz"))
    X, y = d["X"], d["y"]
    if s["model"] == "kmeans":
        mc, kw = KMeans, {"random_state": SEED, "n_init": 10}
    elif s["model"] == "agglo":
        mc, kw = AgglomerativeClustering, {"linkage": "single"}
    else:
        mc, kw = TimeSeriesKMeans, {"distance": "msm", "distance_params": {"window": 0.2}, "random_state": SEED}
    true = get_clustering(y); k_true = len(true)
    tc = time.time()
    clus = generate_all_clusterings(X, mc, model_kw=kw, n_clusters_range=range(K_MAX), ts_dist=s["ts"], scaler=StandardScaler())
    t_clus = time.time() - tc
    vi = {int(k): (None if c is None else float(variation_information(true, c))) for k, c in clus.items()}
    labels = {}
    for k, c in clus.items():
        lab = np.full(len(y), -1)
        if c is not None:
            for j, members in enumerate(c):
                lab[list(members)] = j
        labels[int(k)] = lab.tolist()
    cvis = []
    for cls in CVIs:
        cvi = cls(); t1 = time.time(); err = None
        try:
            sc = compute_all_scores(cvi, X, clus, ts_dist=s["ts"], scaler=StandardScaler())
        except Exception as e:  # recorded, not hidden
            sc, err = {}, f"{type(e).__name__}: {e}"
        try:
            ksel = None if err else int(cvi.select(sc))
        except SelectionError as e:
            ksel, err = None, f"SelectionError: {e}"
        cvis.append({"cvi": str(cvi), "class": cls.__name__, "scores": {int(k): (None if v is None else float(v)) for k, v in sc.items()},
                     "selected_k": ksel, "correct": ksel == k_true, "vi_at_selected": (vi.get(ksel) if ksel is not None else None),
                     "error": err, "seconds": round(time.time() - t1, 3)})
        print(f"{cvi}: k={ksel} ({time.time()-t1:.1f}s) {err or ''}")
    res = {"scenario": key, "title": s["title"], "dataset": s["data"][0], "model": mc.__name__, "model_kw": kw,
           "ts_dist": s["ts"], "k_true": k_true, "k_range": list(range(K_MAX)), "clustering_seconds": round(t_clus, 3),
           "vi": vi, "cvis": cvis, "labels": labels, **stats(f"eval-{key.replace('_','-')}", t0)}
    wjson(f"scenario_{key}.json", res)
    print(json.dumps({k: v for k, v in res.items() if k not in ("labels", "cvis")}, indent=1))


def plot_scenario(r, X, y, path):
    import matplotlib.pyplot as plt
    ts = X.ndim >= 2 and X.shape[1] > 2
    n = len(r["cvis"]) + 2; cols = 4; rows = -(-n // cols)
    fig, axs = plt.subplots(rows, cols, figsize=(4 * cols, 3 * rows), squeeze=False)
    Xf = X.reshape(len(X), -1)
    def draw(ax, lab, title):
        lab = np.asarray(lab)
        if ts:
            cmap = plt.get_cmap("tab10")
            for i in range(len(Xf)):
                ax.plot(Xf[i], color=cmap(int(lab[i]) % 10) if lab[i] >= 0 else "grey", lw=0.5, alpha=0.6)
        else:
            ax.scatter(Xf[:, 0], Xf[:, 1], c=lab, cmap="tab10", s=6)
        ax.set_title(title, fontsize=8); ax.set_xticks([]); ax.set_yticks([])
    _, yi = np.unique(y, return_inverse=True)
    draw(axs.flat[0], yi, f"True clusters (k={r['k_true']})")
    kt = str(r["k_true"])
    draw(axs.flat[1], r["labels"][kt], f"Clustering at k_true, VI={r['vi'][kt]:.3f}")
    for ax, c in zip(list(axs.flat)[2:], r["cvis"]):
        if c["selected_k"] is None:
            ax.text(0.5, 0.5, "no k selected", ha="center"); ax.set_title(c["cvi"], fontsize=8); ax.axis("off")
        else:
            draw(ax, r["labels"][str(c["selected_k"])], f"{c['cvi']}: k={c['selected_k']}, VI={c['vi_at_selected']:.2f}")
    for ax in list(axs.flat)[n:]:
        ax.axis("off")
    fig.suptitle(r["title"] + " (real data, pycvi@01a78ae)"); fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)


def aggregate():
    t0 = time.time()
    import matplotlib.pyplot as plt
    man = json.loads(locate("dataset_manifest.json").read_text())
    R = {k: json.loads(locate(f"scenario_{k}.json").read_text()) for k in SCEN}
    with open(OUT / "vi_curves.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["scenario", "k", "vi"])
        for k, r in R.items():
            for kk, v in r["vi"].items():
                w.writerow([k, kk, "" if v is None else round(v, 6)])
    with open(OUT / "cvi_summary.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["scenario", "cvi", "k_true", "selected_k", "correct", "vi_at_selected", "seconds", "error"])
        for k, r in R.items():
            for c in r["cvis"]:
                w.writerow([k, c["cvi"], r["k_true"], "" if c["selected_k"] is None else c["selected_k"], c["correct"],
                            "" if c["vi_at_selected"] is None else round(c["vi_at_selected"], 6), c["seconds"], c["error"] or ""])
    for k, r in R.items():
        d = np.load(locate(f"data_{r['dataset']}.npz"))
        plot_scenario(r, d["X"], d["y"], OUT / f"fig_{k}.png")
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.2))
    for k, r in R.items():
        ks = sorted(int(x) for x in r["vi"]); vs = [r["vi"][str(x)] for x in ks]
        axs[0].plot(ks, [np.nan if v is None else v for v in vs], marker="o", label=r["title"])
        axs[0].axvline(r["k_true"], color="grey", ls=":", lw=0.6)
    axs[0].set_xlabel("k"); axs[0].set_ylabel("Variation of Information vs. truth (lower = better)"); axs[0].legend(fontsize=7)
    names = [c["cvi"] for c in R["barton_kmeans"]["cvis"]]
    M = np.array([[next((c["selected_k"] for c in R[k]["cvis"] if c["cvi"] == n), None) or -1 for k in SCEN] for n in names], dtype=float)
    M[M < 0] = np.nan
    im = axs[1].imshow(M, cmap="viridis", aspect="auto", vmin=0, vmax=K_MAX - 1)
    for i in range(M.shape[0]):
        for j, k in enumerate(SCEN):
            v = M[i, j]; ok = (not np.isnan(v)) and int(v) == R[k]["k_true"]
            axs[1].text(j, i, "—" if np.isnan(v) else f"{int(v)}{'✓' if ok else ''}", ha="center", va="center", color="w", fontsize=8)
    axs[1].set_xticks(range(len(SCEN)), [k.replace("_", "\n") for k in SCEN], fontsize=7)
    axs[1].set_yticks(range(len(names)), names, fontsize=7); axs[1].set_title("k selected by each CVI (✓ = true k)")
    fig.colorbar(im, ax=axs[1]); fig.tight_layout(); fig.savefig(OUT / "fig_vi_comparison.png", dpi=120); plt.close(fig)

    def core(r):
        return [c for c in r["cvis"] if any(c["class"].startswith(n) or c["cvi"].startswith(n) for n in CORE12)
                and not c["cvi"].startswith(("Inertia", "Diameter"))]
    bk, ba = R["barton_kmeans"], R["barton_agglomerative"]
    c = {}
    c["C1_static_vi_separation"] = dict(passed=bool(ba["vi"]["3"] <= 0.01 and bk["vi"]["3"] >= 1.50 and ba["vi"]["3"] + 1.50 <= bk["vi"]["3"]),
                                        observed={"vi_agglomerative_k3": ba["vi"]["3"], "vi_kmeans_k3": bk["vi"]["3"]})
    miss = [x["cvi"] for x in core(ba) if x["selected_k"] != 3]
    c["C2_cvi_fail_concentric"] = dict(passed=len(miss) >= 10, observed={"core_cvis": len(core(ba)), "miss_k3": len(miss), "missing_list": miss})
    obs3 = {}
    ok3 = True
    for k in ("ucr_tskmeans_msm", "ucr_kmeans_euclidean"):
        r = R[k]; vis = [r["vi"][str(i)] for i in range(1, K_MAX)]
        fin = all(v is not None and np.isfinite(v) and 0 <= v <= 4.0 for v in vis)
        valid = sum(1 for x in core(r) if x["selected_k"] is not None or (x["error"] or "").startswith("SelectionError"))
        obs3[k] = {"vi_k2": r["vi"]["2"], "vi_k4": r["vi"]["4"], "vi_finite_0_4": fin, "core_valid_or_selection_error": valid}
        ok3 &= fin and valid >= 10 and r["vi"]["2"] <= 1.20
    c["C3_timeseries"] = dict(passed=bool(ok3), observed=obs3)
    req = ["cvi_summary.csv", "vi_curves.csv", "fig_vi_comparison.png"] + [f"fig_{k}.png" for k in SCEN] + [f"scenario_{k}.json" for k in SCEN]
    missing_cvi = sum(1 for r in R.values() for x in r["cvis"] if x["selected_k"] is None and not (x["error"] or "").startswith("SelectionError"))
    c["C4_artifacts"] = dict(passed=all((OUT / f).exists() or locate(f) for f in req) and missing_cvi == 0,
                             observed={"files": req, "cvi_entries_without_result": missing_cvi})
    val = {"criteria": c, "passed": all(v["passed"] for v in c.values()),
           "reference_output": "examples/full_example/output-full_example.txt (pycvi, no random_state)",
           "clustering_seconds": {k: r["clustering_seconds"] for k, r in R.items()},
           "dataset_files": man["datasets"], **stats("aggregate-and-validate", t0)}
    wjson("validation_report.json", val)
    print(json.dumps(val, indent=1))
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as b:
        for q in sorted(OUT.iterdir()):
            if q.name != "results-bundle.tar.gz":
                b.add(q, arcname=q.name)
        for name in ["dataset_manifest.json"] + [f"scenario_{k}.json" for k in SCEN]:
            if not (OUT / name).is_file():
                b.add(locate(name), arcname=name)


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"prepare": prepare, "aggregate": aggregate}.get(cmd, lambda: evaluate(sys.argv[2]))()
