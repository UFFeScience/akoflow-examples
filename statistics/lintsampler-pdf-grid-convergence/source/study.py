"""lintsampler grid and tree sampling fidelity, resolution sweep and uniform null. All targets are analytic (synthetic); seed 42."""
import csv
import hashlib
import json
import os
import resource
import sys
import tarfile
import time
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SPEC = {
    "synthetic": True,
    "seed": 42,
    "samples": 100000,
    "grid_cells_per_axis": [16, 32, 64, 128],
    "tree_min_openings": 3,
    "tree_tolerances": [0.1, 0.03, 0.01, 0.003],
    "tree_leaf_tol": 0.1,
    "mixture_1d": {"domain": [-5.0, 5.0], "weights": [0.5, 0.5], "means": [-1.5, 1.5], "sds": [0.5, 0.8]},
    "mixture_2d": {"domain": [-5.0, 5.0], "weights": [0.5, 0.5], "means": [[-1.5, -1.0], [1.5, 1.2]],
                   "covariances": [[[0.6, 0.3], [0.3, 0.4]], [[0.5, -0.25], [-0.25, 0.7]]]},
    "uniform_null": {"domain": [-2.0, 2.0], "density": 0.0625},
    "histogram_bins_1d": 50,
    "histogram_bins_2d_per_axis": 25,
}


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def spec():
    return json.loads(locate("benchmark_spec.json").read_text())


def write_csv(name, rows):
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(name):
    with open(locate(name)) as handle:
        return list(csv.DictReader(handle))


def finish(stage, t0, **extra):
    info = {"stage": stage, "seconds": round(time.time() - t0, 3),
            "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), **extra}
    (OUT / f"stage-{stage}.json").write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(info))


def digest(*arrays):
    h = hashlib.sha256()
    for a in arrays:
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


class Mix1:
    def __init__(self, s):
        self.s = s["mixture_1d"]

    def pdf(self, x):
        from scipy.stats import norm
        x = np.asarray(x, float)
        x = x[..., 0] if x.ndim > 1 else x
        return sum(w * norm.pdf(x, m, sd) for w, m, sd in zip(self.s["weights"], self.s["means"], self.s["sds"]))

    def cdf(self, x):
        from scipy.stats import norm
        return sum(w * norm.cdf(x, m, sd) for w, m, sd in zip(self.s["weights"], self.s["means"], self.s["sds"]))


class Mix2:
    def __init__(self, s):
        self.s = s["mixture_2d"]
        self.w = np.array(self.s["weights"])
        self.m = np.array(self.s["means"])
        self.c = np.array(self.s["covariances"])

    def pdf(self, x):
        out = 0.0
        for w, m, c in zip(self.w, self.m, self.c):
            d = np.asarray(x, float) - m
            q = np.einsum("...i,ij,...j->...", d, np.linalg.inv(c), d)
            out = out + w * np.exp(-0.5 * q) / (2 * np.pi * np.sqrt(np.linalg.det(c)))
        return out

    def mean(self):
        return self.w @ self.m

    def cov(self):
        mu = self.mean()
        return sum(w * (c + np.outer(m - mu, m - mu)) for w, m, c in zip(self.w, self.m, self.c))

    def cdf(self, axis):
        from scipy.stats import norm
        return lambda x: sum(w * norm.cdf(x, m[axis], np.sqrt(c[axis, axis])) for w, m, c in zip(self.w, self.m, self.c))


def flat(x):
    return np.full(np.asarray(x).shape[0], 0.0625)


def draw_grid(pdf, lo, hi, cells, dim, s):
    from lintsampler import DensityGrid, LintSampler
    t = time.perf_counter()
    edges = np.linspace(lo, hi, cells + 1)
    grid = DensityGrid(edges if dim == 1 else (edges,) * dim, pdf, vectorizedpdf=True)
    t1 = time.perf_counter()
    x = LintSampler(grid, seed=s["seed"]).sample(N=s["samples"])
    return np.asarray(x), cells ** dim, t1 - t, time.perf_counter() - t1


def draw_tree(pdf, lo, hi, tol, dim, s):
    from lintsampler import DensityTree, LintSampler
    t = time.perf_counter()
    tree = DensityTree([lo] * dim, [hi] * dim, pdf, vectorizedpdf=True, min_openings=s["tree_min_openings"])
    tree.refine(tol, leaf_tol=s["tree_leaf_tol"])
    t1 = time.perf_counter()
    x = LintSampler(tree, seed=s["seed"]).sample(N=s["samples"])
    boxes = np.array([np.concatenate([np.ravel(leaf.x), np.ravel(leaf.dx)]) for leaf in tree.leaves])
    return np.asarray(x), len(tree.leaves), t1 - t, time.perf_counter() - t1, boxes


def moments(x, mean, cov, cdfs):
    from scipy.stats import kstest
    dm = x.mean(axis=0) - mean
    c = np.cov(x.T)
    ks = [kstest(x[:, i], cdfs[i]) for i in range(2)]
    return {"mean_error_x": dm[0], "mean_error_y": dm[1], "cov_rel_frobenius": np.linalg.norm(c - cov) / np.linalg.norm(cov),
            "var_x": c[0, 0], "var_y": c[1, 1], "ks_d_x": ks[0].statistic, "ks_d_y": ks[1].statistic,
            "ks_p_x": ks[0].pvalue, "ks_p_y": ks[1].pvalue}


def exact_bins_2d(mix, lo, hi, bins, sub=20):
    h = (hi - lo) / (bins * sub)
    g = lo + h * (np.arange(bins * sub) + 0.5)
    p = mix.pdf(np.stack(np.meshgrid(g, g, indexing="ij"), axis=-1)) * h * h
    return p.reshape(bins, sub, bins, sub).sum(axis=(1, 3))


def interpolant_l1(pdf, lo, hi, cells, dim):
    """L1 distance between the normalised linear interpolant and the target: no sampling noise."""
    from scipy.interpolate import RegularGridInterpolator
    e = np.linspace(lo, hi, cells + 1)
    n = 8192 if dim == 1 else 1024
    h = (hi - lo) / n
    g = lo + h * (np.arange(n) + 0.5)
    pts = g[:, None] if dim == 1 else np.stack(np.meshgrid(g, g, indexing="ij"), axis=-1)
    nodes = e[:, None] if dim == 1 else np.stack(np.meshgrid(e, e, indexing="ij"), axis=-1)
    f = RegularGridInterpolator((e,) * dim, pdf(nodes))(pts)
    f = f / (f.sum() * h ** dim)
    return float(np.abs(f - pdf(pts)).sum() * h ** dim)


def noise_floor(p, n):
    """Expected L1 histogram error of n exact draws (normal approximation per bin)."""
    return float(np.sum(np.sqrt(2 * p * (1 - p) / (np.pi * n))))


def prepare():
    t0 = time.time()
    m2 = Mix2(SPEC)
    ref = dict(SPEC, reference={"mixture_2d_mean": m2.mean().tolist(), "mixture_2d_covariance": m2.cov().tolist(), "uniform_variance": 16 / 12})
    (OUT / "benchmark_spec.json").write_text(json.dumps(ref, indent=1) + "\n")
    finish("prepare", t0)


def mixture():
    t0 = time.time()
    s = spec()
    m = Mix2(s)
    lo, hi = s["mixture_2d"]["domain"]
    cdfs = [m.cdf(0), m.cdf(1)]
    rows, arrays = [], {}
    finest, tol = max(s["grid_cells_per_axis"]), min(s["tree_tolerances"])
    for method in ("grid", "tree"):
        draw = (lambda: draw_grid(m.pdf, lo, hi, finest, 2, s)) if method == "grid" else (lambda: draw_tree(m.pdf, lo, hi, tol, 2, s))
        r = draw()
        same = digest(r[0]) == digest(draw()[0])
        rows.append({"method": method, "setting": finest if method == "grid" else tol, "cells": r[1], **moments(r[0], m.mean(), m.cov(), cdfs),
                     "build_s": r[2], "sample_s": r[3], "samples_per_s": s["samples"] / r[3], "repeat_identical": same, "samples_sha256": digest(r[0])})
        arrays[method] = r[0]
        if method == "tree":
            arrays["tree_boxes"] = r[4]
    write_csv("branch_a_2d_metrics.csv", rows)
    np.savez_compressed(OUT / "branch_a_samples.npz", **arrays)
    finish("mixture", t0)


def sweep():
    from scipy.stats import kstest
    t0 = time.time()
    s = spec()
    m1, m2 = Mix1(s), Mix2(s)
    lo, hi = s["mixture_1d"]["domain"]
    e1 = np.linspace(lo, hi, s["histogram_bins_1d"] + 1)
    p1 = np.diff(m1.cdf(e1))
    b2 = s["histogram_bins_2d_per_axis"]
    e2 = np.linspace(lo, hi, b2 + 1)
    p2 = exact_bins_2d(m2, lo, hi, b2)
    rows, hists = [], {"exact_2d": p2}
    for dim, mix in ((1, m1), (2, m2)):
        for method, settings in (("grid", s["grid_cells_per_axis"]), ("tree", s["tree_tolerances"])):
            for v in settings:
                r = draw_grid(mix.pdf, lo, hi, v, dim, s) if method == "grid" else draw_tree(mix.pdf, lo, hi, v, dim, s)
                x = r[0]
                if dim == 1:
                    x = x.ravel()
                    h = np.histogram(x, e1)[0] / len(x)
                    exact, ks = p1, kstest(x, mix.cdf).statistic
                else:
                    h = np.histogram2d(x[:, 0], x[:, 1], (e2, e2))[0] / len(x)
                    exact, ks = p2, max(kstest(x[:, i], mix.cdf(i)).statistic for i in (0, 1))
                    hists[f"{method}_{v}"] = h
                rows.append({"dim": dim, "method": method, "setting": v, "cells": r[1], "l1_histogram_error": np.abs(h - exact).sum(),
                             "ks_d_max": ks, "l1_interpolant_error": interpolant_l1(mix.pdf, lo, hi, v, dim) if method == "grid" else "not computed",
                             "l1_expected_sampling_noise": noise_floor(exact, len(x)), "build_s": r[2], "sample_s": r[3], "samples_sha256": digest(r[0])})
    write_csv("branch_b_convergence.csv", rows)
    np.savez_compressed(OUT / "branch_b_histograms.npz", **hists)
    finish("sweep", t0)


def uniform():
    t0 = time.time()
    s = spec()
    lo, hi = s["uniform_null"]["domain"]
    cdf = lambda x: (np.asarray(x) - lo) / (hi - lo)
    rows, arrays = [], {}
    for method in ("grid", "tree"):
        r = draw_grid(flat, lo, hi, max(s["grid_cells_per_axis"]), 2, s) if method == "grid" else draw_tree(flat, lo, hi, min(s["tree_tolerances"]), 2, s)
        rows.append({"method": method, "cells": r[1], **moments(r[0], np.zeros(2), np.eye(2) * 16 / 12, [cdf, cdf]),
                     "build_s": r[2], "sample_s": r[3], "samples_sha256": digest(r[0])})
        arrays[method] = r[0]
    write_csv("branch_c_null_metrics.csv", rows)
    np.savez_compressed(OUT / "branch_c_samples.npz", **arrays)
    finish("uniform", t0)


def aggregate():
    t0 = time.time()
    a, b, c = (read_csv(n) for n in ("branch_a_2d_metrics.csv", "branch_b_convergence.csv", "branch_c_null_metrics.csv"))
    summary = []
    for section, rows in (("mixture_2d", a), ("sweep", b), ("uniform_null", c)):
        for r in rows:
            label = "-".join(str(r[k]) for k in ("dim", "method", "setting") if k in r)
            for k, v in r.items():
                if k not in ("dim", "method", "setting", "samples_sha256", "repeat_identical") and v != "not computed":
                    summary.append({"section": section, "case": label, "metric": k, "value": v})
    write_csv("summary_metrics.csv", summary)
    f = lambda r, k: float(r[k])
    c1 = {r["method"]: {"abs_mean_error_max": max(abs(f(r, "mean_error_x")), abs(f(r, "mean_error_y"))),
                        "cov_rel_frobenius": f(r, "cov_rel_frobenius"), "ks_d_max": max(f(r, "ks_d_x"), f(r, "ks_d_y"))} for r in a}
    for v in c1.values():
        v["passed"] = v["abs_mean_error_max"] <= 0.03 and v["cov_rel_frobenius"] <= 0.05 and v["ks_d_max"] <= 0.015
    c2 = {}
    for dim in ("1", "2"):
        g = {int(r["setting"]): f(r, "l1_histogram_error") for r in b if r["dim"] == dim and r["method"] == "grid"}
        c2[dim + "d"] = {"l1_at_16": g[16], "l1_at_128": g[128], "ratio": g[16] / g[128], "passed": g[16] / g[128] >= 2.0}
    c3 = {r["method"]: {"abs_mean_max": max(abs(f(r, "mean_error_x")), abs(f(r, "mean_error_y"))),
                        "variance_rel_error_max": max(abs(f(r, k) / (16 / 12) - 1) for k in ("var_x", "var_y")),
                        "ks_p_min": min(f(r, "ks_p_x"), f(r, "ks_p_y"))} for r in c}
    for v in c3.values():
        v["passed"] = v["abs_mean_max"] <= 0.03 and v["variance_rel_error_max"] <= 0.05 and v["ks_p_min"] > 0.01
    finite = all(np.isfinite(float(r["value"])) for r in summary)
    same = all(r["repeat_identical"] == "True" for r in a)
    report = {"synthetic_data": True, "seed": spec()["seed"],
              "criterion_1_mixture_2d_fidelity": {"passed": all(v["passed"] for v in c1.values()), **c1},
              "criterion_2_resolution_sweep": {"passed": all(v["passed"] for v in c2.values()), **c2},
              "criterion_3_uniform_null": {"passed": all(v["passed"] for v in c3.values()), **c3},
              "criterion_4_reproducibility": {"finite_metrics": finite, "in_run_repeat_identical": same, "one_vs_two_slot_identity": "not measured"}}
    (OUT / "validation_report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report))
    finish("aggregate", t0)


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation, PillowWriter
    from matplotlib.collections import PatchCollection
    from matplotlib.patches import Rectangle
    t0 = time.time()
    s = spec()
    m = Mix2(s)
    A = np.load(locate("branch_a_samples.npz"))
    g = np.linspace(-5, 5, 300)
    P = m.pdf(np.stack(np.meshgrid(g, g, indexing="ij"), axis=-1))
    fig, axes = plt.subplots(1, 4, figsize=(17, 4.4), sharex=True, sharey=True, constrained_layout=True)
    vm = P.max()
    axes[0].pcolormesh(g, g, P.T, cmap="viridis", vmin=0, vmax=vm, shading="auto")
    axes[0].set_title("Analytic target density")
    for ax, k, t in ((axes[1], "grid", "DensityGrid, 128 x 128 cells"), (axes[2], "tree", f"DensityTree, {len(A['tree_boxes'])} leaves")):
        im = ax.hist2d(A[k][:, 0], A[k][:, 1], bins=100, range=[[-5, 5]] * 2, density=True, cmap="viridis", vmin=0, vmax=vm)[3]
        ax.contour(g, g, P.T, levels=vm * np.array([0.1, 0.4, 0.8]), colors="white", linewidths=0.8)
        ax.set_title(t + "\n100,000 samples, target contours in white", fontsize=10)
    fig.colorbar(im, ax=axes[:3], label="density", shrink=0.9)
    axes[3].add_collection(PatchCollection([Rectangle(b[:2], b[2], b[3]) for b in A["tree_boxes"]], fc="none", ec="#4477aa", lw=0.4))
    axes[3].set_title("Adaptive tree leaves")
    for ax in axes:
        ax.set_xlabel("x")
        ax.set_aspect("equal")
    axes[0].set_xlim(-5, 5)
    axes[0].set_ylim(-5, 5)
    axes[0].set_ylabel("y")
    fig.savefig(OUT / "fig_2d_mixture_sampling.png", dpi=140, bbox_inches="tight")
    plt.close(fig)

    B = read_csv("branch_b_convergence.csv")
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.3), constrained_layout=True)
    for ax, dim in zip(axes, ("1", "2")):
        for method, col in (("grid", "#4477aa"), ("tree", "#ee6677")):
            r = sorted((r for r in B if r["dim"] == dim and r["method"] == method), key=lambda r: int(r["cells"]))
            n = [int(q["cells"]) for q in r]
            ax.loglog(n, [float(q["l1_histogram_error"]) for q in r], "o-", color=col, label=f"{method}: L1 histogram")
            ax.loglog(n, [float(q["ks_d_max"]) for q in r], "s:", color=col, label=f"{method}: KS D")
            if method == "grid":
                ax.loglog(n, [float(q["l1_interpolant_error"]) for q in r], "k^--", ms=4, label="grid: L1 interpolant, no sampling")
        ax.axhline(float(r[0]["l1_expected_sampling_noise"]), color="grey", lw=1, label="expected sampling noise (L1)")
        ax.set_title(f"{dim}D mixture")
        ax.set_xlabel("number of cells or leaves")
        ax.set_ylabel("error")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7)
    for method, col in (("grid", "#4477aa"), ("tree", "#ee6677")):
        r = sorted((r for r in B if r["dim"] == "2" and r["method"] == method), key=lambda r: int(r["cells"]))
        n = [int(q["cells"]) for q in r]
        axes[2].loglog(n, [float(q["build_s"]) for q in r], "o-", color=col, label=f"{method}: build")
        axes[2].loglog(n, [float(q["sample_s"]) for q in r], "s:", color=col, label=f"{method}: draw 100,000")
    axes[2].set(title="2D runtime", xlabel="number of cells or leaves", ylabel="seconds")
    axes[2].grid(alpha=0.3)
    axes[2].legend(fontsize=8)
    fig.savefig(OUT / "fig_resolution_convergence.png", dpi=140)
    plt.close(fig)

    C = np.load(locate("branch_c_samples.npz"))
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.3), constrained_layout=True)
    for ax, k in zip(axes, ("grid", "tree")):
        im = ax.hist2d(C[k][:, 0], C[k][:, 1], bins=25, range=[[-2, 2]] * 2, density=True, cmap="viridis", vmin=0.05, vmax=0.075)[3]
        ax.set(title=f"Uniform null, {k} (target 0.0625)", xlabel="x", ylabel="y", aspect="equal")
    fig.colorbar(im, ax=axes[:2], label="density")
    u = np.linspace(-2, 2, 400)
    for k, col in (("grid", "#4477aa"), ("tree", "#ee6677")):
        for i, ls in ((0, "-"), (1, ":")):
            e = np.searchsorted(np.sort(C[k][:, i]), u) / len(C[k])
            axes[2].plot(u, e - (u + 2) / 4, ls, color=col, label=f"{k}, {'xy'[i]}")
    d = 1.63 / np.sqrt(len(C["grid"]))
    axes[2].axhspan(-d, d, color="grey", alpha=0.15, label="99% KS band")
    axes[2].set(title="Marginal CDF minus uniform CDF", xlabel="coordinate", ylabel="difference")
    axes[2].legend(fontsize=8)
    fig.savefig(OUT / "fig_uniform_null_check.png", dpi=140)
    plt.close(fig)

    H = np.load(locate("branch_b_histograms.npz"))
    err = {int(r["setting"]): float(r["l1_histogram_error"]) for r in B if r["dim"] == "2" and r["method"] == "grid"}
    ns = sorted(err)
    area = (10 / H["exact_2d"].shape[0]) ** 2
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.4), constrained_layout=True)
    kw = dict(origin="lower", extent=[-5, 5, -5, 5])
    i0 = axes[0].imshow(H[f"grid_{ns[0]}"].T / area, cmap="viridis", vmin=0, vmax=H["exact_2d"].max() / area, **kw)
    i1 = axes[1].imshow((H[f"grid_{ns[0]}"] - H["exact_2d"]).T / area, cmap="RdBu_r", vmin=-0.02, vmax=0.02, **kw)
    fig.colorbar(i0, ax=axes[0], label="density")
    fig.colorbar(i1, ax=axes[1], label="sampled minus exact density")

    def frame(i):
        n = ns[i]
        i0.set_data(H[f"grid_{n}"].T / area)
        i1.set_data((H[f"grid_{n}"] - H["exact_2d"]).T / area)
        axes[0].set_title(f"Sampled density, {n} x {n} grid")
        axes[1].set_title(f"Error, L1 = {err[n]:.3f}")
    FuncAnimation(fig, frame, frames=len(ns)).save(OUT / "resolution_animation.gif", writer=PillowWriter(fps=1), dpi=90)
    plt.close(fig)

    names = ["benchmark_spec.json", "branch_a_2d_metrics.csv", "branch_b_convergence.csv", "branch_c_null_metrics.csv", "summary_metrics.csv",
             "validation_report.json"] + [f"stage-{k}.json" for k in ("prepare", "mixture", "sweep", "uniform", "aggregate")]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:
        for name in names:
            tar.add(locate(name), arcname=name)
    finish("render", t0)


if __name__ == "__main__":
    {"prepare": prepare, "mixture": mixture, "sweep": sweep, "uniform": uniform, "aggregate": aggregate, "render": render}[sys.argv[1]]()
