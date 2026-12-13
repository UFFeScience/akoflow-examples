"""CGC co-/tri-clustering study. All data are deterministic SYNTHETIC cubes (seed 42)."""
import csv
import hashlib
import json
import os
import sys
import tarfile
import time
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 42
SIGMA = 0.15
NRUNS = 30
MAXIT = 100
SWEEP = ((2, 2), (3, 3), (4, 4))


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as handle:
        return list(csv.DictReader(handle))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def planted(rng, shape, ks):
    """Block-constant cube with distinct block means plus Gaussian noise; returns cube and labels per mode."""
    labels = [np.repeat(np.arange(k), n // k + 1)[:n] for n, k in zip(shape, ks)]
    labels = [rng.permutation(lab) for lab in labels]
    means = 0.8 * rng.permutation(int(np.prod(ks))).reshape(ks).astype(float)
    grid = np.ix_(*labels)
    z = means[grid] + rng.normal(0.0, SIGMA, shape)
    return z, labels


def generate():
    rng = np.random.default_rng(SEED)
    z2, (r2, c2) = planted(rng, (60, 45), (3, 3))
    np.savez(OUT / "cube_2d.npz", Z=z2, row=r2, col=c2)
    z3, (r3, c3, b3) = planted(rng, (36, 30, 18), (3, 3, 2))
    np.savez(OUT / "cube_3d.npz", Z=z3, row=r3, col=c3, bnd=b3)
    np.savez(OUT / "cube_null.npz", Z=np.ones((30, 30)))
    write_csv("datasets.csv", ["cube", "shape", "planted_blocks", "noise_sigma", "seed", "label", "sha256"],
              [["cube_2d", "60x45", "3x3", SIGMA, SEED, "synthetic", sha256(OUT / "cube_2d.npz")],
               ["cube_3d", "36x30x18", "3x3x2", SIGMA, SEED, "synthetic", sha256(OUT / "cube_3d.npz")],
               ["cube_null", "30x30", "1", 0, SEED, "synthetic", sha256(OUT / "cube_null.npz")]])
    print("generated cubes")


def ari(a, b):
    from sklearn.metrics import adjusted_rand_score
    return float(adjusted_rand_score(a, b))


def recon2(z, row, col, kr, kc):
    cent = np.zeros((kr, kc))
    for i in range(kr):
        for j in range(kc):
            sel = z[np.ix_(row == i, col == j)]
            cent[i, j] = sel.mean() if sel.size else 0.0
    return cent[np.ix_(row, col)]


def coclust():
    from cgc.coclustering import Coclustering
    d = np.load(locate("cube_2d.npz"))
    z = d["Z"]
    rows, times = [], []
    for kr, kc in SWEEP:
        np.random.seed(SEED)
        t0 = time.perf_counter()
        res = Coclustering(z, kr, kc, max_iterations=MAXIT, nruns=NRUNS).run_with_threads(nthreads=1)
        sec = time.perf_counter() - t0
        row, col = np.asarray(res.row_clusters), np.asarray(res.col_clusters)
        rmse = float(np.sqrt(np.mean((z - recon2(z, row, col, kr, kc)) ** 2)))
        rows.append([kr, kc, float(res.error), ari(d["row"], row), ari(d["col"], col), rmse,
                     res.nruns_converged])
        times.append([kr, kc, round(sec, 4)])
        if (kr, kc) == (3, 3):
            np.savez(OUT / "coclust_labels_3x3.npz", row=row, col=col)
    write_csv("coclustering-sweep.csv", ["k_row", "k_col", "bregman_error", "ari_row", "ari_col", "recon_rmse", "runs_converged"], rows)
    write_csv("timings-coclustering.csv", ["k_row", "k_col", "seconds"], times)
    print("coclustering done")


def triclust():
    """CGC maps cube axes (axis0, axis1, axis2) to (bnd, row, col) clusters, so the cube (space, time, variable)
    with planted (3, 3, 2) is clustered with nclusters_bnd=3 (space), nclusters_row=3 (time), nclusters_col=2 (variable)."""
    from cgc.triclustering import Triclustering
    d = np.load(locate("cube_3d.npz"))
    z = d["Z"]
    np.random.seed(SEED)
    t0 = time.perf_counter()
    res = Triclustering(z, 3, 2, 3, max_iterations=MAXIT, nruns=NRUNS).run_with_threads(nthreads=1)
    sec = time.perf_counter() - t0
    space, time_, var = (np.asarray(x) for x in (res.bnd_clusters, res.row_clusters, res.col_clusters))
    cent = np.zeros((3, 3, 2))
    for i in range(3):
        for j in range(3):
            for k in range(2):
                sel = z[np.ix_(space == i, time_ == j, var == k)]
                cent[i, j, k] = sel.mean() if sel.size else 0.0
    rmse = float(np.sqrt(np.mean((z - cent[np.ix_(space, time_, var)]) ** 2)))
    write_csv("triclustering.csv", ["bregman_error", "ari_row", "ari_col", "ari_bnd", "recon_rmse", "runs_converged"],
              [[float(res.error), ari(d["row"], space), ari(d["col"], time_), ari(d["bnd"], var), rmse, res.nruns_converged]])
    write_csv("timings-triclustering.csv", ["seconds"], [[round(sec, 4)]])
    print("triclustering done")


def null():
    from cgc.coclustering import Coclustering
    z = np.load(locate("cube_null.npz"))["Z"]
    np.random.seed(SEED)
    res = Coclustering(z, 2, 2, max_iterations=MAXIT, nruns=NRUNS).run_with_threads(nthreads=1)
    row, col = np.asarray(res.row_clusters), np.asarray(res.col_clusters)
    rmse = float(np.sqrt(np.mean((z - recon2(z, row, col, 2, 2)) ** 2)))
    write_csv("null-control.csv", ["k_row", "k_col", "bregman_error", "recon_rmse"], [[2, 2, float(res.error), rmse]])
    print("null done")


def aggregate():
    sw = {(int(r["k_row"]), int(r["k_col"])): r for r in read_csv("coclustering-sweep.csv")}
    tri = read_csv("triclustering.csv")[0]
    nul = read_csv("null-control.csv")[0]
    p, u = sw[(3, 3)], sw[(2, 2)]
    checks = [
        ("coclust_ari_row_ge_0.90", float(p["ari_row"]) >= 0.90, f"ARI_row(3,3)={float(p['ari_row']):.4f}"),
        ("coclust_ari_col_ge_0.90", float(p["ari_col"]) >= 0.90, f"ARI_col(3,3)={float(p['ari_col']):.4f}"),
        ("objective_3x3_lt_2x2", float(p["bregman_error"]) < float(u["bregman_error"]),
         f"eps(3,3)={float(p['bregman_error']):.4f} eps(2,2)={float(u['bregman_error']):.4f}"),
        ("triclust_ari_all_modes_ge_0.85", min(float(tri[k]) for k in ("ari_row", "ari_col", "ari_bnd")) >= 0.85,
         f"ARI row/col/bnd={float(tri['ari_row']):.4f}/{float(tri['ari_col']):.4f}/{float(tri['ari_bnd']):.4f}"),
        ("null_rmse_le_1e-12", float(nul["recon_rmse"]) <= 1e-12, f"RMSE={float(nul['recon_rmse']):.3e}"),
    ]
    write_csv("validation.csv", ["criterion", "passed", "detail"], [[n, int(ok), d] for n, ok, d in checks])
    report = {"seed": SEED, "noise_sigma": SIGMA, "nruns": NRUNS, "all_criteria_passed": all(ok for _, ok, _ in checks),
              "criteria": [{"name": n, "passed": bool(ok), "detail": d} for n, ok, d in checks],
              "sha256": {n: sha256(locate(n)) for n in ("datasets.csv", "coclustering-sweep.csv", "triclustering.csv", "null-control.csv")}}
    (OUT / "validation-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("criteria passed:", report["all_criteria_passed"])


BUNDLE = ("datasets.csv", "coclustering-sweep.csv", "timings-coclustering.csv", "triclustering.csv",
          "timings-triclustering.csv", "null-control.csv", "validation.csv", "validation-report.json")


def render():
    import matplotlib.pyplot as plt

    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name)
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with open(locate(name), "rb") as handle:
                bundle.addfile(info, handle)

    d = np.load(locate("cube_2d.npz"))
    lab = np.load(locate("coclust_labels_3x3.npz"))
    z = d["Z"]
    ro, co = np.argsort(lab["row"], kind="stable"), np.argsort(lab["col"], kind="stable")
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.4))
    axes[0].imshow(z, aspect="auto", cmap="viridis")
    axes[0].set_title("Synthetic 2D cube (space x time), raw")
    axes[1].imshow(z[np.ix_(ro, co)], aspect="auto", cmap="viridis")
    axes[1].set_title("Reordered by recovered co-clusters (3,3)")
    for ax in axes:
        ax.set_xlabel("time")
        ax.set_ylabel("space")
    fig.tight_layout()
    fig.savefig(OUT / "coclustering-2d-heatmap.png", dpi=150)
    plt.close(fig)

    sw = read_csv("coclustering-sweep.csv")
    labels = [f"({r['k_row']},{r['k_col']})" for r in sw]
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 4.2))
    axes[0].plot(labels, [float(r["bregman_error"]) for r in sw], marker="o")
    axes[0].set_title("Bregman objective vs (k_row,k_col), synthetic")
    axes[0].set_ylabel("final error")
    axes[1].plot(labels, [float(r["ari_row"]) for r in sw], marker="o", label="ARI row")
    axes[1].plot(labels, [float(r["ari_col"]) for r in sw], marker="s", label="ARI col")
    axes[1].axhline(0.9, ls="--", color="gray")
    axes[1].set_ylim(0, 1.05)
    axes[1].set_title("Recovery vs planted (3,3)")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(OUT / "coclustering-k-sweep.png", dpi=150)
    plt.close(fig)

    tri = read_csv("triclustering.csv")[0]
    nul = read_csv("null-control.csv")[0]
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.2))
    names = ["space", "time", "variable"]
    vals = [float(tri["ari_row"]), float(tri["ari_col"]), float(tri["ari_bnd"])]
    axes[0].bar(names, vals, color="#4477aa")
    axes[0].axhline(0.85, ls="--", color="gray")
    axes[0].set_ylim(0, 1.05)
    axes[0].set_title("3D tri-clustering ARI per mode (synthetic)")
    axes[1].bar(["tri recon RMSE", "null recon RMSE"], [float(tri["recon_rmse"]), max(float(nul["recon_rmse"]), 1e-17)], color=["#ee6677", "#228833"])
    axes[1].set_yscale("log")
    axes[1].set_title("Reconstruction RMSE (log)")
    fig.tight_layout()
    fig.savefig(OUT / "triclustering-3d-ari.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    {"generate": generate, "coclust": coclust, "triclust": triclust, "null-control": null,
     "aggregate": aggregate, "render": render}[sys.argv[1]]()
