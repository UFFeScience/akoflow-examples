"""TSB-AD 1.5 unsupervised anomaly-detection slice on 4 SYNTHETIC univariate series (T=2000, seed 2024, CC0-1.0).
All data are synthetic and generated deterministically inside the workflow; no external download at runtime."""
import csv, hashlib, json, os, resource, sys, time
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SEED, T = 2024, 2000
SERIES = ["point_spikes", "freq_shift", "shape_flatline", "mixed"]
SUBSEQ = ["freq_shift", "shape_flatline"]
DETECTORS = {"sub-iforest": "Sub_IForest", "sub-lof": "Sub_LOF", "sub-pca": "Sub_PCA", "sr": "SR"}
METRICS = ["VUS-PR", "VUS-ROC", "AUC-PR", "AUC-ROC", "Standard-F1"]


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


def make_series(kind, rng):
    t = np.arange(T); period = 50
    x = np.sin(2 * np.pi * t / period) + 0.1 * rng.standard_normal(T)
    y = np.zeros(T, dtype=int)
    if kind in ("point_spikes", "mixed"):
        idx = rng.choice(np.arange(300, T - 50), size=10, replace=False)
        x[idx] += rng.choice([-1, 1], size=10) * rng.uniform(3, 5, size=10); y[idx] = 1
    if kind in ("freq_shift", "mixed"):
        for s in ([700, 1400] if kind == "freq_shift" else [1500]):
            seg = slice(s, s + 100); x[seg] = np.sin(2 * np.pi * t[seg] / (period / 3)) + 0.1 * rng.standard_normal(100); y[seg] = 1
    if kind in ("shape_flatline", "mixed"):
        for s in ([600, 1600] if kind == "shape_flatline" else [900]):
            seg = slice(s, s + 80); x[seg] = x[s - 1] + 0.02 * rng.standard_normal(80); y[seg] = 1
    return x, y


def generate():
    t0 = time.perf_counter(); rng = np.random.default_rng(SEED); arr = {}
    for k in SERIES:
        x, y = make_series(k, rng); arr[f"x_{k}"] = x; arr[f"y_{k}"] = y
    np.savez(OUT / "series.npz", **arr)
    meta = dict(seed=SEED, length=T, series=SERIES, synthetic=True, license="CC0-1.0",
                anomaly_ratio={k: float(arr[f"y_{k}"].mean()) for k in SERIES},
                series_sha256=sha(OUT / "series.npz"), **stats("generate", t0))
    (OUT / "series_meta.json").write_text(json.dumps(meta, indent=1)); print(json.dumps(meta))


def detect(key):
    from TSB_AD.model_wrapper import run_Unsupervise_AD
    from TSB_AD.evaluation.metrics import get_metrics
    from TSB_AD.utils.slidingWindows import find_length_rank
    t0 = time.perf_counter(); d = np.load(locate("series.npz")); res = {}; scores = {}
    for k in SERIES:
        x, y = d[f"x_{k}"].reshape(-1, 1), d[f"y_{k}"]
        s0 = time.perf_counter(); sc = np.asarray(run_Unsupervise_AD(DETECTORS[key], x), dtype=float).ravel()
        win = int(find_length_rank(x, rank=1))
        m = get_metrics(sc, y, slidingWindow=win) if np.all(np.isfinite(sc)) else {}
        res[k] = {"window": win, "seconds": round(time.perf_counter() - s0, 3), "nan_scores": int((~np.isfinite(sc)).sum()),
                  **{n: float(m[n]) for n in METRICS if n in m}}
        scores[k] = sc
    np.savez(OUT / f"scores_{key}.npz", **scores)
    out = {"detector": key, "ad_name": DETECTORS[key], "series": res, "scores_sha256": sha(OUT / f"scores_{key}.npz"), **stats(f"detect-{key}", t0)}
    (OUT / f"metrics_{key}.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out))


def aggregate():
    from TSB_AD.evaluation.metrics import get_metrics
    from TSB_AD.utils.slidingWindows import find_length_rank
    t0 = time.perf_counter(); d = np.load(locate("series.npz")); rng = np.random.default_rng(SEED + 1)
    M = {k: json.loads(locate(f"metrics_{k}.json").read_text()) for k in DETECTORS}
    rand = {}
    for s in SERIES:
        x, y = d[f"x_{s}"].reshape(-1, 1), d[f"y_{s}"]
        m = get_metrics(rng.random(T), y, slidingWindow=int(find_length_rank(x, rank=1)))
        rand[s] = {n: float(m[n]) for n in METRICS}
    rmean = float(np.mean([rand[s]["VUS-PR"] for s in SERIES]))
    rows = []
    for k in DETECTORS:
        for s in SERIES:
            rows.append({"detector": k, "series": s, **{n: M[k]["series"][s].get(n) for n in METRICS}})
    for s in SERIES:
        rows.append({"detector": "random", "series": s, **rand[s]})
    with open(OUT / "summary.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=["detector", "series"] + METRICS); w.writeheader(); w.writerows(rows)
    mean = {k: float(np.mean([M[k]["series"][s]["VUS-PR"] for s in SERIES])) for k in DETECTORS}
    c1_pass = [k for k in DETECTORS if mean[k] >= 0.60 and mean[k] >= rmean + 0.35]
    sub = {k: {s: M[k]["series"][s]["VUS-PR"] for s in SUBSEQ} for k in ["sub-iforest", "sub-lof", "sub-pca"]}
    c2 = all(v >= 0.55 for k in sub for v in sub[k].values())
    vals = [r[n] for r in rows for n in METRICS]
    c3 = all(v is not None and np.isfinite(v) and 0 <= v <= 1 for v in vals) and all(M[k]["series"][s]["nan_scores"] == 0 for k in DETECTORS for s in SERIES)
    val = {"C1": {"pass": len(c1_pass) >= 3, "mean_vus_pr": mean, "random_mean_vus_pr": rmean, "passing": c1_pass},
           "C2": {"pass": c2, "subseq_vus_pr": sub}, "C3": {"pass": bool(c3)},
           "C4": {"note": "determinism checked by hash on local rerun", "scores_sha256": {k: M[k]["scores_sha256"] for k in DETECTORS}},
           "random": rand, **stats("aggregate-and-validate", t0)}
    (OUT / "validation.json").write_text(json.dumps(val, indent=1)); print(json.dumps(val, indent=1))


def render():
    import matplotlib.pyplot as plt, tarfile
    t0 = time.perf_counter(); d = np.load(locate("series.npz")); val = json.loads(locate("validation.json").read_text())
    sc = {k: np.load(locate(f"scores_{k}.npz")) for k in DETECTORS}
    fig, axes = plt.subplots(len(SERIES), 1, figsize=(12, 10), sharex=True)
    for ax, s in zip(axes, SERIES):
        x, y = d[f"x_{s}"], d[f"y_{s}"]; ax.plot(x, lw=0.6, color="k")
        ax.fill_between(np.arange(T), x.min(), x.max(), where=y > 0, color="red", alpha=0.25, label="labelled anomaly")
        a2 = ax.twinx()
        for k in DETECTORS:
            v = sc[k][s]; a2.plot((v - v.min()) / (np.ptp(v) or 1), lw=0.6, alpha=0.7, label=k)
        a2.set_ylim(0, 3); ax.set_title(f"{s} (synthetic)"); ax.set_ylabel("value")
    axes[0].legend(loc="upper left"); a2.legend(loc="upper right", fontsize=7); axes[-1].set_xlabel("time step")
    fig.tight_layout(); fig.savefig(OUT / "series_and_scores.png", dpi=130); plt.close(fig)
    rows = list(csv.DictReader(open(locate("summary.csv"))))
    dets = list(DETECTORS) + ["random"]
    H = np.array([[float(next(r for r in rows if r["detector"] == k and r["series"] == s)["VUS-PR"]) for s in SERIES] for k in dets])
    fig, ax = plt.subplots(figsize=(7, 4)); im = ax.imshow(H, vmin=0, vmax=1, cmap="viridis")
    ax.set_xticks(range(len(SERIES)), SERIES, rotation=20); ax.set_yticks(range(len(dets)), dets)
    for i in range(len(dets)):
        for j in range(len(SERIES)):
            ax.text(j, i, f"{H[i, j]:.2f}", ha="center", va="center", color="w" if H[i, j] < 0.6 else "k")
    fig.colorbar(im, label="VUS-PR"); ax.set_title("VUS-PR by detector and series"); fig.tight_layout(); fig.savefig(OUT / "vus_pr_heatmap.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4)); m = val["C1"]["mean_vus_pr"]
    ax.bar(list(m) + ["random"], list(m.values()) + [val["C1"]["random_mean_vus_pr"]], color=["C0"] * len(m) + ["grey"])
    ax.axhline(0.60, ls="--", color="r", label="C1 threshold 0.60"); ax.set_ylim(0, 1); ax.set_ylabel("mean VUS-PR"); ax.legend()
    ax.set_title("Mean VUS-PR across 4 synthetic series"); fig.tight_layout(); fig.savefig(OUT / "mean_vus_pr.png", dpi=150); plt.close(fig)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as b:
        for p in sorted(OUT.iterdir()):
            if p.name != "results-bundle.tar.gz":
                b.add(p, arcname=p.name)
    print(json.dumps(stats("render-gallery", t0)))


if __name__ == "__main__":
    {"generate": generate, "detect": lambda: detect(sys.argv[2]), "aggregate": aggregate, "render": render}[sys.argv[1]]()
