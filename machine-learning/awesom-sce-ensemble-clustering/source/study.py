"""Single SOM vs. Statistically Combined Ensemble (SCE) clustering with aweSOM on CPU
(AkoFlow Community Explorer #1416; method adaptation of Ha, Nattila & Davelaar, JOSS 2025,
code tvh0021/aweSOM @ 8591dbf5, MIT).

All data are SYNTHETIC: a deterministic 6-feature, 4-regime plasma-turbulence-inspired
generator (seed=42) and an isotropic Gaussian null (seed=42).
"""
import csv, hashlib, json, os, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings("ignore")
SEED, N, D, K = 42, 12000, 6, 4
XY = 8
TRAIN = int(os.environ.get("SOM_TRAIN", "60000"))
ALPHA0 = 0.5
SEEDS_A = list(range(6))          # main ensemble (M = 6)
SEEDS_B = list(range(6, 12))      # disjoint ensemble for consensus stability
REGIMES = ["laminar_background", "shear_layer", "current_sheet", "magnetic_island"]
SIZES = [5400, 2800, 2000, 1800]
FEATS = ["B_perp", "B_par", "J_par", "E_dot_J", "rho_v", "vorticity"]
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SIL_N = 4000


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


# ---------------------------------------------------------------- synthetic data
def generate():
    rng = np.random.default_rng(SEED)
    parts, labels = [], []
    # 0 laminar background: broad, mildly anisotropic Gaussian
    n = SIZES[0]
    parts.append(rng.normal(0, 1, (n, D)) * np.array([1.0, 0.8, 0.5, 0.4, 0.9, 0.6]))
    # 1 shear layer: elongated along a tilted direction in (B_perp, rho_v, vorticity)
    n = SIZES[1]; t = rng.uniform(-3, 3, n)
    x = rng.normal(0, 0.35, (n, D)); d = np.array([0.7, 0.0, 0.0, 0.0, 0.5, 0.5])
    parts.append(x + np.outer(t, d) + np.array([0.0, 4.5, 0.0, 0.0, 0.0, 3.0]))
    # 2 current sheet: thin, intermittent, heavy-tailed J_par and E.J
    n = SIZES[2]
    x = rng.normal(0, 0.3, (n, D))
    x[:, 2] = 5.0 + rng.standard_t(4, n) * 0.6
    x[:, 3] = 3.5 + 0.6 * (x[:, 2] - 5.0) + rng.normal(0, 0.3, n)
    x[:, 0] = rng.uniform(-2.5, 2.5, n)
    parts.append(x)
    # 3 magnetic island: ring in (B_perp, B_par) plane, offset in vorticity / rho_v
    n = SIZES[3]; th = rng.uniform(0, 2 * np.pi, n); r = 2.0 + rng.normal(0, 0.2, n)
    x = rng.normal(0, 0.3, (n, D))
    x[:, 0] = r * np.cos(th); x[:, 1] = r * np.sin(th) - 4.0
    x[:, 4] = -4.0 + rng.normal(0, 0.3, n); x[:, 5] = -3.0 + rng.normal(0, 0.3, n)
    parts.append(x)
    for k, n in enumerate(SIZES): labels.append(np.full(n, k, dtype=np.int32))
    X = np.vstack(parts); y = np.concatenate(labels)
    perm = rng.permutation(len(y)); X, y = X[perm], y[perm]
    X = (X - X.mean(0)) / X.std(0)
    Xn = np.random.default_rng(SEED).standard_normal((N, D))
    Xn = (Xn - Xn.mean(0)) / Xn.std(0)
    return X.astype(np.float64), y, Xn.astype(np.float64)


def data():
    return np.load(OUT / "structured_X.npy"), np.load(OUT / "structured_y.npy"), np.load(OUT / "null_X.npy")


# ---------------------------------------------------------------- SOM helpers
def train_som(X, seed, xy=XY, train=TRAIN):
    from aweSOM import Lattice
    lat = Lattice(xy, xy, ALPHA0, train)
    lat.seed = int(seed)
    t0 = time.perf_counter()
    lat.train_lattice(X, FEATS, None, history=False)
    t_train = time.perf_counter() - t0
    lat.umat = lat.compute_umat(smoothing=None)
    lat.assign_cluster_to_lattice(smoothing=None, target_clusters=K)
    labels, dist = lat.predict(X, return_distance=True)
    return lat, np.asarray(labels, dtype=np.int32), np.asarray(dist), time.perf_counter() - t0, t_train


def topographic_error(W, X, xdim):
    bad = 0
    for s in range(0, len(X), 2000):
        d = ((X[s:s + 2000, None, :] - W[None, :, :]) ** 2).sum(-1)
        two = np.argsort(d, axis=1)[:, :2]
        x1, y1 = two[:, 0] % xdim, two[:, 0] // xdim
        x2, y2 = two[:, 1] % xdim, two[:, 1] // xdim
        bad += int(np.sum(np.maximum(np.abs(x1 - x2), np.abs(y1 - y2)) > 1))
    return bad / len(X)


def scores(X, y, lab):
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score
    k = len(np.unique(lab))
    sil = float(silhouette_score(X, lab, sample_size=SIL_N, random_state=0)) if k > 1 else float("nan")
    out = {"n_clusters": int(k), "silhouette": sil}
    if y is not None:
        out["ari"] = float(adjusted_rand_score(y, lab)); out["nmi"] = float(normalized_mutual_info_score(y, lab))
    return out


def sce(label_sets, workdir):
    """Run the aweSOM SCE pipeline on a list of label vectors; returns consensus labels and info."""
    from aweSOM import sce as S
    from aweSOM.make_sce_clusters import anchored_sce_labels
    wd = Path(workdir); wd.mkdir(parents=True, exist_ok=True)
    cwd = os.getcwd(); os.chdir(wd)
    try:
        files = []
        for i, lab in enumerate(label_sets):
            f = f"r{i:02d}.npy"; np.save(f, lab.astype(np.int32)); files.append(f)
        nids = S.find_number_of_clusters(files)
        os.makedirs("SCE", exist_ok=True); Path("SCE/multimap_mappings.txt").write_text("")
        t0 = time.perf_counter()
        S.loop_over_all_clusters(files, nids, np.array([len(label_sets[0])]), "SCE", write_masks=False)
        labels, signals, info = anchored_sce_labels("SCE/multimap_mappings.txt", ".", [len(label_sets[0])])
        dt = time.perf_counter() - t0
        gsum_lines = Path("SCE/multimap_mappings.txt").read_text().count("\n")
    finally:
        os.chdir(cwd)
    agreement = (signals.max(0) / signals.sum(0)).astype(float)
    return np.asarray(labels, dtype=np.int32), {"sce_seconds": dt, "medoid": info["medoid"],
            "mean_ari_per_run": info["mean_ari"], "n_groups": len(info["groups"]),
            "mapping_lines": gsum_lines}, agreement


def pairwise_ari(sets):
    from sklearn.metrics import adjusted_rand_score
    return [float(adjusted_rand_score(sets[i], sets[j])) for i in range(len(sets)) for j in range(i + 1, len(sets))]


# ---------------------------------------------------------------- activities
def act_generate():
    X, y, Xn = generate()
    np.save(OUT / "structured_X.npy", X); np.save(OUT / "structured_y.npy", y); np.save(OUT / "null_X.npy", Xn)
    with open(OUT / "structured_dataset.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(FEATS + ["regime"])
        for r, l in zip(X, y): w.writerow([f"{v:.6f}" for v in r] + [REGIMES[l]])
    dump("dataset_manifest.json", {
        "synthetic": True, "seed": SEED, "n": N, "features": FEATS, "regimes": dict(zip(REGIMES, SIZES)),
        "standardized": "z-score per feature", "null": "isotropic standard normal, z-scored, seed 42",
        "finite": bool(np.isfinite(X).all() and np.isfinite(Xn).all()),
        "sha256": {f: sha(OUT / f) for f in ["structured_X.npy", "structured_y.npy", "null_X.npy", "structured_dataset.csv"]},
        "peak_rss_mib": peak_mib()})


def act_single():
    X, y, _ = data()
    rows, labs = [], []
    for s in SEEDS_A:
        lat, lab, dist, dt, tt = train_som(X, s)
        sc = scores(X, y, lab)
        rows.append({"seed": s, "lattice": f"{XY}x{XY}", **sc, "quantization_error": float(dist.mean()),
                     "umat_mean": float(np.mean(lat.umat)), "umat_max": float(np.max(lat.umat)),
                     "train_seconds": round(tt, 3), "total_seconds": round(dt, 3)})
        labs.append(lab)
        if s == SEEDS_A[0]:
            np.save(OUT / "single_seed0_umat.npy", lat.umat)
            np.save(OUT / "single_seed0_lattice_clusters.npy", lat.lattice_assigned_clusters)
    np.save(OUT / "single_labels.npy", np.stack(labs))
    wcsv("single_som_runs.csv", rows)
    aris = [r["ari"] for r in rows]
    dump("single_summary.json", {"median_ari": float(np.median(aris)), "var_ari": float(np.var(aris)),
         "pairwise_ari": pairwise_ari(labs), "peak_rss_mib": peak_mib()})


def act_sce():
    X, y, _ = data()
    labsA, labsB, t_som = [], [], 0.0
    for s in SEEDS_A + SEEDS_B:
        _, lab, _, dt, _ = train_som(X, s); t_som += dt
        (labsA if s in SEEDS_A else labsB).append(lab)
    cA, infoA, agrA = sce(labsA, "/tmp/sceA")
    cB, infoB, _ = sce(labsB, "/tmp/sceB")
    from sklearn.metrics import adjusted_rand_score
    scA, scB = scores(X, y, cA), scores(X, y, cB)
    allfin = bool(np.isfinite(agrA).all())
    np.save(OUT / "sce_labels_A.npy", cA); np.save(OUT / "sce_labels_B.npy", cB)
    np.save(OUT / "sce_agreement_A.npy", agrA.astype(np.float32))
    wcsv("sce_ensembles.csv", [{"ensemble": "A (seeds 0-5)", **scA, "sce_seconds": round(infoA["sce_seconds"], 3), "medoid": infoA["medoid"]},
                               {"ensemble": "B (seeds 6-11)", **scB, "sce_seconds": round(infoB["sce_seconds"], 3), "medoid": infoB["medoid"]}])
    dump("sce_summary.json", {"A": {**scA, **infoA}, "B": {**scB, **infoB},
         "ari_A_vs_B": float(adjusted_rand_score(cA, cB)), "var_ari_sce_AB": float(np.var([scA["ari"], scB["ari"]])),
         "pairwise_ari_single_B": pairwise_ari(labsB), "agreement_mean": float(agrA.mean()),
         "agreement_finite": allfin, "som_seconds_total": round(t_som, 2), "peak_rss_mib": peak_mib()})


def act_lattice():
    X, y, _ = data()
    rows = []
    for xy in (6, 8, 12):
        lat, lab, dist, dt, tt = train_som(X, 0, xy=xy)
        rows.append({"lattice": f"{xy}x{xy}", "neurons": xy * xy, **scores(X, y, lab),
                     "quantization_error": float(dist.mean()),
                     "topographic_error": topographic_error(lat.lattice, X, xy),
                     "train_seconds": round(tt, 3), "total_seconds": round(dt, 3)})
    wcsv("lattice_sensitivity.csv", rows)
    dump("lattice_summary.json", {"rows": rows, "topographic_neighbourhood": "8-neighbour (Chebyshev <= 1)", "peak_rss_mib": peak_mib()})


def act_null_det():
    X, y, Xn = data()
    from sklearn.metrics import adjusted_rand_score
    labs = [train_som(Xn, s)[1] for s in SEEDS_A]
    cN, infoN, _ = sce(labs, "/tmp/sceN")
    scN = scores(Xn, None, cN)
    shuffled = np.random.default_rng(SEED).integers(0, K, N)
    ari_shuf = float(adjusted_rand_score(shuffled, cN))
    l1, a1, *_ = train_som(X, 0); l2, a2, *_ = train_som(X, 0)
    ari_rep = float(adjusted_rand_score(a1, a2)); wdiff = float(np.max(np.abs(l1.lattice - l2.lattice)))
    sc1 = sce([train_som(X, s)[1] for s in SEEDS_A[:3]], "/tmp/sceD1")[0]
    sc2 = sce([train_som(X, s)[1] for s in SEEDS_A[:3]], "/tmp/sceD2")[0]
    np.save(OUT / "null_sce_labels.npy", cN)
    dump("null_determinism_summary.json", {"null": {**scN, **infoN, "ari_vs_shuffled": ari_shuf},
         "determinism": {"ari_repeat_single": ari_rep, "weight_max_abs_diff": wdiff,
                         "ari_repeat_sce3": float(adjusted_rand_score(sc1, sc2)),
                         "labels_identical": bool(np.array_equal(a1, a2))}, "peak_rss_mib": peak_mib()})


def act_aggregate():
    s1, se, la, nd = load("single_summary.json"), load("sce_summary.json"), load("lattice_summary.json"), load("null_determinism_summary.json")
    A = se["A"]; c = []
    def add(i, d, ok, obs): c.append({"id": i, "criterion": d, "passed": (None if ok is None else bool(ok)), "observed": obs})
    add("C1a", "ARI_sce >= 0.85", A["ari"] >= 0.85, round(A["ari"], 4))
    add("C1b", "NMI_sce >= 0.82", A["nmi"] >= 0.82, round(A["nmi"], 4))
    add("C1c", "Silhouette_sce >= 0.40 and no NaN/Inf", A["silhouette"] >= 0.40 and se["agreement_finite"], round(A["silhouette"], 4))
    var_single = s1["var_ari"]
    add("C2a", "ARI_sce >= median(ARI_single) - 0.02", A["ari"] >= s1["median_ari"] - 0.02, {"ari_sce": round(A["ari"], 4), "median_single": round(s1["median_ari"], 4)})
    add("C2b", "SCE run-to-run ARI variance < single-SOM variance", se["var_ari_sce_AB"] < var_single, {"var_sce_AB": se["var_ari_sce_AB"], "var_single": var_single})
    n = nd["null"]
    add("C3a", "Silhouette_null <= 0.18", n["silhouette"] <= 0.18, round(n["silhouette"], 4))
    add("C3b", "Silhouette gap >= 0.22", A["silhouette"] - n["silhouette"] >= 0.22, round(A["silhouette"] - n["silhouette"], 4))
    add("C3c", "ARI_null vs shuffled in [-0.05, 0.05]", abs(n["ari_vs_shuffled"]) <= 0.05, round(n["ari_vs_shuffled"], 5))
    d = nd["determinism"]
    add("C4a", "ARI_repeat >= 0.9999", d["ari_repeat_single"] >= 0.9999, d["ari_repeat_single"])
    add("C4b", "weight max |diff| <= 1e-10", d["weight_max_abs_diff"] <= 1e-10, d["weight_max_abs_diff"])
    add("C5a", "2-slot speedup >= 1.25x", None, "not measured (1-slot reference run only)")
    need = ["single_som_runs.csv", "sce_ensembles.csv", "lattice_sensitivity.csv", "dataset_manifest.json"]
    add("C5b", "expected outputs exist and are non-empty", all((OUT / f).exists() and (OUT / f).stat().st_size > 0 for f in need), need)
    dump("summary_metrics.json", {"criteria": c, "single": s1, "sce": se, "lattice": la, "null_determinism": nd})
    rows = [{"method": f"single SOM seed {r}", "ari": None, "nmi": None} for r in []]
    import pandas as pd
    sr = pd.read_csv(OUT / "single_som_runs.csv")
    rows = [{"method": f"single 8x8 seed {int(r.seed)}", "ari": r.ari, "nmi": r.nmi, "silhouette": r.silhouette, "n_clusters": int(r.n_clusters)} for r in sr.itertuples()]
    rows += [{"method": f"SCE ensemble {k}", "ari": se[k]["ari"], "nmi": se[k]["nmi"], "silhouette": se[k]["silhouette"], "n_clusters": se[k]["n_clusters"]} for k in ("A", "B")]
    rows += [{"method": "SCE on isotropic null", "ari": "", "nmi": "", "silhouette": n["silhouette"], "n_clusters": n["n_clusters"]}]
    wcsv("comparison_table.csv", rows)
    lines = ["# Validation report (#1416, synthetic data)", "", "| id | criterion | passed | observed |", "|---|---|---|---|"]
    for x in c: lines.append(f"| {x['id']} | {x['criterion']} | {'not measured' if x['passed'] is None else x['passed']} | {x['observed']} |")
    (OUT / "validation_report.md").write_text("\n".join(lines) + "\n")


def act_gallery():
    import matplotlib.pyplot as plt
    import pandas as pd
    from sklearn.decomposition import PCA
    X, y, Xn = data()
    single = np.load(OUT / "single_labels.npy"); cA = np.load(OUT / "sce_labels_A.npy")
    agr = np.load(OUT / "sce_agreement_A.npy"); cN = np.load(OUT / "null_sce_labels.npy")
    P = PCA(2, random_state=0).fit_transform(X); idx = np.random.default_rng(0).choice(N, 4000, replace=False)
    fig, ax = plt.subplots(1, 3, figsize=(16, 5), sharex=True, sharey=True)
    for a, lab, t in zip(ax, [y, single[0], cA], ["Ground-truth regimes (synthetic)", "Single 8x8 SOM (seed 0)", "SCE consensus (M = 6)"]):
        a.scatter(P[idx, 0], P[idx, 1], c=lab[idx], cmap="tab10", s=4, vmin=0, vmax=9); a.set_title(t); a.set_xlabel("PC1")
    ax[0].set_ylabel("PC2"); fig.suptitle("aweSOM on a 6-D, 4-regime synthetic dataset (N = 12,000)")
    savefig(fig, "fig1_sce_vs_ground_truth.png")
    um = np.load(OUT / "single_seed0_umat.npy"); lc = np.load(OUT / "single_seed0_lattice_clusters.npy")
    fig, ax = plt.subplots(1, 3, figsize=(16, 5))
    im = ax[0].pcolormesh(np.log10(um.T), cmap="viridis"); ax[0].set_aspect("equal"); ax[0].set_title("U-matrix (log10), 8x8, seed 0"); fig.colorbar(im, ax=ax[0], fraction=0.046)
    ax[1].pcolormesh(lc.T, cmap="tab10", vmin=0, vmax=9); ax[1].set_aspect("equal"); ax[1].set_title("Lattice clusters (target_clusters = 4)")
    for k in range(K): ax[2].hist(agr[y == k], bins=30, range=(0, 1), histtype="step", lw=2, label=REGIMES[k])
    ax[2].set_xlabel("SCE vote share of winning group"); ax[2].set_ylabel("points"); ax[2].set_title("Ensemble agreement per true regime"); ax[2].legend(fontsize=8)
    savefig(fig, "fig2_umatrix_and_ensemble_agreement.png")
    la = pd.read_csv(OUT / "lattice_sensitivity.csv"); s = load("summary_metrics.json")
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.5))
    xs = np.arange(len(la)); w = 0.27
    for i, m in enumerate(["ari", "nmi", "silhouette"]): ax[0].bar(xs + (i - 1) * w, la[m], w, label=m.upper() if m != "silhouette" else "Silhouette")
    ax[0].set_xticks(xs, la.lattice); ax[0].set_ylim(0, 1.05); ax[0].legend(); ax[0].set_title("Lattice resolution sensitivity")
    ax[1].plot(la.neurons, la.quantization_error, "o-", label="quantization error"); ax[1].plot(la.neurons, la.topographic_error, "s-", label="topographic error")
    ax[1].set_xlabel("neurons"); ax[1].legend(); ax[1].set_title("Map quality vs. size")
    ax[2].bar(["structured SCE", "isotropic null SCE"], [s["sce"]["A"]["silhouette"], s["null_determinism"]["null"]["silhouette"]], color=["tab:blue", "tab:gray"])
    ax[2].axhline(0.40, ls="--", c="tab:blue", lw=1); ax[2].axhline(0.18, ls="--", c="tab:gray", lw=1); ax[2].set_ylabel("Silhouette"); ax[2].set_title("Negative control")
    savefig(fig, "fig3_lattice_sensitivity_and_null.png")
    sr = pd.read_csv(OUT / "single_som_runs.csv")
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.scatter(sr.seed, sr.ari, label="single 8x8 SOM", c="tab:orange")
    ax.axhline(s["sce"]["A"]["ari"], c="tab:blue", label="SCE ensemble A (seeds 0-5)"); ax.axhline(s["sce"]["B"]["ari"], c="tab:green", ls="--", label="SCE ensemble B (seeds 6-11)")
    ax.axhline(0.85, c="k", ls=":", label="C1 threshold 0.85"); ax.set_xlabel("SOM seed"); ax.set_ylabel("ARI vs ground truth"); ax.legend(fontsize=8); ax.set_title("Single realizations vs. SCE consensus")
    savefig(fig, "fig4_single_vs_sce_ari.png")
    figs = sorted(x.name for x in OUT.glob("*.png"))
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for f in sorted(OUT.iterdir()):
            if f.name != "results-bundle.tar.gz" and f.suffix != ".npy": tf.add(f, arcname=f"results/{f.name}")
    dump("gallery_meta.json", {"figures": figs, "bundle_sha256": sha(OUT / "results-bundle.tar.gz"), "peak_rss_mib": peak_mib()})


ACTS = {"generate-regimes": act_generate, "single-som-baseline": act_single, "sce-ensemble": act_sce,
        "lattice-sensitivity": act_lattice, "null-control-determinism": act_null_det,
        "aggregate-and-validate": act_aggregate, "render-gallery": act_gallery}

if __name__ == "__main__":
    name = sys.argv[1]; t0 = time.time()
    ACTS[name]()
    print(json.dumps({"activity": name, "seconds": round(time.time() - t0, 2), "peak_rss_mib": peak_mib()}))
