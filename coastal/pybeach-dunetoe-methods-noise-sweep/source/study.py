"""pybeach dune-toe method comparison, noise/resolution sweep and planar null. All data are deterministic synthetic transects (seed 20261210)."""
import csv
import hashlib
import itertools
import json
import os
import resource
import sys
import tarfile
import time
import warnings
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 20261210
GRID = 0.5
X = np.arange(0.0, 80.0 + 1e-9, GRID)  # 161 points
SIGMAS = (0.0, 0.05, 0.10, 0.20, 0.35)
STEPS = (1, 2, 4)  # spacing 0.5, 1.0, 2.0 m
REPS = 10
METHODS = ("mc", "rr", "pd")
CREST_X = 8.0
TOE_Z = 1.5
HEIGHTS = (1.5, 2.5, 3.5, 4.5)  # dune height above toe (m)
FACE = (0.30, 0.45, 0.60)  # dune-face slope
BERM = (0.05, 0.08)  # beach slope toe->shoreline
NULL_SLOPES = (0.03, 0.05, 0.08, 0.12)
NULL_SHORE = (50.0, 60.0, 70.0)
warnings.filterwarnings("ignore")


def peak_rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def read_csv(name):
    path = locate(name)
    with open(path) as handle:
        return list(csv.DictReader(handle))


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def structured(h, sd, b):
    xt = CREST_X + h / sd
    xs = xt + TOE_Z / b
    z = np.where(X < CREST_X, 0.02 * (X - CREST_X) + TOE_Z + h,
         np.where(X < xt, TOE_Z + h - sd * (X - CREST_X),
          np.where(X < xs, b * (xs - X), -0.1 * (X - xs))))
    return z, xt, xs


def planar(s, xs):
    return s * (xs - X)


def profiles():
    rows, zs = [], []
    for i, (h, sd, b) in enumerate(itertools.product(HEIGHTS, FACE, BERM)):
        z, xt, xs = structured(h, sd, b)
        rows.append((f"S{i:02d}", "structured", h, sd, b, CREST_X, xt, TOE_Z, xs))
        zs.append(z)
    for j, (s, xs) in enumerate(itertools.product(NULL_SLOPES, NULL_SHORE)):
        rows.append((f"N{j:02d}", "planar", "", s, "", "", "", "", xs))
        zs.append(planar(s, xs))
    return rows, np.array(zs)


def load_profiles():
    z = np.load(locate("profiles.npz"))["z"]
    truth = read_csv("ground_truth.csv")
    return truth, z


def estimate(x, z):
    """Return dict method -> (x_toe, z_toe) plus crest and shoreline x (NaN on failure)."""
    from pybeach.beach import Profile
    res = {}
    try:
        p = Profile(x, z)
    except Exception:
        nan = (float("nan"), float("nan"))
        return {**{m: nan for m in METHODS}, "crest": float("nan"), "shore": float("nan")}
    funcs = {"mc": p.predict_dunetoe_mc, "rr": p.predict_dunetoe_rr, "pd": p.predict_dunetoe_pd}
    for name, fn in funcs.items():
        try:
            idx = int(np.asarray(fn(verbose=False) if name == "rr" else fn()).ravel()[0])
            res[name] = (float(np.ravel(p.x)[idx]), float(np.ravel(p.z)[idx]))
        except Exception:
            res[name] = (float("nan"), float("nan"))
    for key, fn in (("crest", p.predict_dunecrest), ("shore", p.predict_shoreline)):
        try:
            idx = int(np.asarray(fn()).ravel()[0])
            res[key] = float(np.ravel(p.x)[idx])
        except Exception:
            res[key] = float("nan")
    return res


def spread(vals):
    vals = [v for v in vals if np.isfinite(v)]
    if len(vals) < 2:
        return float("nan")
    return float(np.mean([abs(a - b) for a, b in itertools.combinations(vals, 2)]))


def finish(stage, t0, extra=None):
    info = {"stage": stage, "seconds": round(time.time() - t0, 3), "peak_rss_mb": round(peak_rss_mb(), 1)}
    info.update(extra or {})
    (OUT / f"stage-{stage}.json").write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(info))


def generate():
    t0 = time.time()
    rows, zs = profiles()
    np.savez_compressed(OUT / "profiles.npz", x=X, z=zs)
    write_csv("ground_truth.csv", ["id", "kind", "dune_height_m", "face_slope", "beach_slope", "x_crest_m", "x_toe_m", "z_toe_m", "x_shore_m"], rows)
    finish("generate", t0, {"structured": 24, "planar": 12, "points": len(X)})


def compare():
    t0 = time.time()
    truth, zs = load_profiles()
    rows = []
    for t, z in zip(truth, zs):
        if t["kind"] != "structured":
            continue
        r = estimate(X, z)
        xt, zt = float(t["x_toe_m"]), float(t["z_toe_m"])
        for m in METHODS:
            rows.append((t["id"], m, xt, r[m][0], r[m][0] - xt, zt, r[m][1], r[m][1] - zt))
        rows.append((t["id"], "crest", float(t["x_crest_m"]), r["crest"], r["crest"] - float(t["x_crest_m"]), "", "", ""))
        rows.append((t["id"], "shore", float(t["x_shore_m"]), r["shore"], r["shore"] - float(t["x_shore_m"]), "", "", ""))
    write_csv("method_comparison.csv", ["profile", "target", "x_true", "x_est", "x_error", "z_true", "z_est", "z_error"], rows)
    finish("compare", t0, {"rows": len(rows)})


def sweep_once():
    truth, zs = load_profiles()
    rows = []
    k = 0
    for t, z in zip(truth, zs):
        if t["kind"] != "structured":
            continue
        xt, zt = float(t["x_toe_m"]), float(t["z_toe_m"])
        for sigma in SIGMAS:
            for step in STEPS:
                for rep in range(REPS):
                    rng = np.random.default_rng([SEED, k, int(sigma * 1000), step, rep])
                    zn = z + rng.normal(0.0, sigma, z.shape) if sigma > 0 else z.copy()
                    r = estimate(X[::step], zn[::step])
                    for m in METHODS:
                        rows.append((t["id"], sigma, GRID * step, rep, m, xt, r[m][0], r[m][0] - xt, r[m][1] - zt))
        k += 1
    return rows


def sweep():
    t0 = time.time()
    rows = sweep_once()
    header = ["profile", "sigma_z_m", "dx_m", "replicate", "method", "x_true", "x_est", "x_error", "z_error"]
    write_csv("noise_resolution_sweep.csv", header, rows)
    digest = hashlib.sha256((OUT / "noise_resolution_sweep.csv").read_bytes()).hexdigest()
    rows2 = sweep_once()
    write_csv("_repeat.csv", header, rows2)
    digest2 = hashlib.sha256((OUT / "_repeat.csv").read_bytes()).hexdigest()
    (OUT / "_repeat.csv").unlink()
    finish("sweep", t0, {"rows": len(rows), "sha256": digest, "repeat_sha256": digest2, "bit_identical": digest == digest2})


def null():
    t0 = time.time()
    truth, zs = load_profiles()
    rows = []
    for t, z in zip(truth, zs):
        r = estimate(X, z)
        rows.append((t["id"], t["kind"], r["mc"][0], r["rr"][0], r["pd"][0], spread([r["mc"][0], r["rr"][0], r["pd"][0]])))
    write_csv("planar_null.csv", ["profile", "kind", "x_mc", "x_rr", "x_pd", "pairwise_spread_m"], rows)
    finish("null", t0, {"rows": len(rows)})


def spearman(a, b):
    from scipy.stats import spearmanr
    return float(spearmanr(a, b)[0])


def aggregate():
    t0 = time.time()
    cmp_rows = read_csv("method_comparison.csv")
    sw = read_csv("noise_resolution_sweep.csv")
    nl = read_csv("planar_null.csv")
    summary = []

    def f(v):
        return float(v) if v not in ("", "nan") else float("nan")

    def stats(errs):
        a = np.array([e for e in errs if np.isfinite(e)])
        return (float(np.mean(np.abs(a))), float(np.sqrt(np.mean(a ** 2))), len(errs) - len(a)) if len(a) else (float("nan"), float("nan"), len(errs))

    for target in ("mc", "rr", "pd", "crest", "shore"):
        mae, rmse, fails = stats([f(r["x_error"]) for r in cmp_rows if r["target"] == target])
        summary.append(("zero_noise", target, "", "", mae, rmse, fails))
    for m in METHODS:
        for sigma in SIGMAS:
            for dx in (0.5, 1.0, 2.0):
                errs = [f(r["x_error"]) for r in sw if r["method"] == m and float(r["sigma_z_m"]) == sigma and float(r["dx_m"]) == dx]
                mae, rmse, fails = stats(errs)
                summary.append(("sweep", m, sigma, dx, mae, rmse, fails))
    write_csv("summary_metrics.csv", ["section", "target", "sigma_z_m", "dx_m", "mae_m", "rmse_m", "failed_estimates"], summary)

    zn = {r[1]: r for r in summary if r[0] == "zero_noise"}
    c1_crest, c1_shore = zn["crest"][4], zn["shore"][4]
    toe_ok = {m: zn[m][4] <= 2.5 for m in METHODS}
    c1 = (c1_crest <= 1.0) and (c1_shore <= 1.0) and sum(toe_ok.values()) >= 2
    rm = [next(r[5] for r in summary if r[0] == "sweep" and r[1] == "mc" and r[2] == s and r[3] == 0.5) for s in SIGMAS]
    rho = spearman(list(SIGMAS), rm)
    c2 = rm[-1] > rm[0] and rho >= 0.80
    struct_sp = []
    for pid in sorted({r["profile"] for r in cmp_rows}):
        xs = [f(r["x_est"]) for r in cmp_rows if r["profile"] == pid and r["target"] in METHODS]
        struct_sp.append(spread(xs))
    s_struct = float(np.nanmean(struct_sp))
    s_null = float(np.nanmean([f(r["pairwise_spread_m"]) for r in nl if r["kind"] == "planar"]))
    ratio = s_null / s_struct if s_struct > 0 else float("inf")
    c3 = ratio >= 2.0
    stage = json.loads((OUT / "stage-sweep.json").read_text()) if (OUT / "stage-sweep.json").exists() else None
    if stage is None:
        for root, _d, files in os.walk("inputs"):
            if "stage-sweep.json" in files:
                stage = json.loads((Path(root) / "stage-sweep.json").read_text())
    finite = all(np.isfinite(r[4]) and np.isfinite(r[5]) for r in summary)
    c4 = bool(finite and stage and stage["bit_identical"])
    report = {
        "seed": SEED,
        "criterion_1_zero_noise": {"passed": bool(c1), "crest_mae_m": c1_crest, "shore_mae_m": c1_shore,
                                    "toe_mae_m": {m: zn[m][4] for m in METHODS}, "methods_within_2_5m": int(sum(toe_ok.values()))},
        "criterion_2_noise_monotonicity_mc": {"passed": bool(c2), "rmse_by_sigma_m": dict(zip(map(str, SIGMAS), rm)), "spearman_rho": rho},
        "criterion_3_null_separation": {"passed": bool(c3), "structured_spread_m": s_struct, "planar_null_spread_m": s_null, "ratio": ratio},
        "criterion_4_determinism_completeness": {"passed": c4, "summary_metrics_finite": bool(finite), "sweep_repeat_bit_identical": bool(stage and stage["bit_identical"]), "sweep_sha256": stage and stage["sha256"]},
    }
    (OUT / "validation_report.json").write_text(json.dumps(report, indent=1) + "\n")
    finish("aggregate", t0, {"passed": [c1, c2, c3, c4]})


def render():
    t0 = time.time()
    import matplotlib.pyplot as plt
    truth, zs = load_profiles()
    cmp_rows = read_csv("method_comparison.csv")
    sw = read_csv("noise_resolution_sweep.csv")
    nl = read_csv("planar_null.csv")
    colors = {"mc": "#4477aa", "rr": "#ee6677", "pd": "#228833"}
    struct = [(t, z) for t, z in zip(truth, zs) if t["kind"] == "structured"]
    pick = [struct[i] for i in (0, 9, 14, 23)]
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), sharex=True)
    for ax, (t, z) in zip(axes.ravel(), pick):
        ax.plot(X, z, color="black", lw=1.5, label="synthetic profile")
        ax.axvline(float(t["x_toe_m"]), color="black", ls=":", label="true toe")
        for m in METHODS:
            r = next(r for r in cmp_rows if r["profile"] == t["id"] and r["target"] == m)
            ax.plot(float(r["x_est"]), float(r["z_est"]), "o", color=colors[m], label=m)
        c = next(r for r in cmp_rows if r["profile"] == t["id"] and r["target"] == "crest")
        s = next(r for r in cmp_rows if r["profile"] == t["id"] and r["target"] == "shore")
        ax.axvline(float(c["x_est"]), color="grey", ls="--", lw=0.8)
        ax.axvline(float(s["x_est"]), color="steelblue", ls="--", lw=0.8)
        ax.set_title(f"{t['id']} (h={t['dune_height_m']} m, face slope {t['face_slope']})", fontsize=9)
        ax.set_ylabel("elevation (m)")
    axes[1, 0].set_xlabel("cross-shore x (m)")
    axes[1, 1].set_xlabel("cross-shore x (m)")
    axes[0, 0].legend(fontsize=7)
    fig.suptitle("Noise-free synthetic transects: dune-toe estimates (dashed: crest grey, shoreline blue)")
    fig.tight_layout()
    fig.savefig(OUT / "profiles_overlay.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(12, 4), sharey=True)
    for ax, dx in zip(axes, (0.5, 1.0, 2.0)):
        for m in METHODS:
            ys = []
            for s in SIGMAS:
                e = np.array([float(r["x_error"]) for r in sw if r["method"] == m and float(r["sigma_z_m"]) == s and float(r["dx_m"]) == dx and r["x_error"] != "nan"])
                ys.append(float(np.sqrt(np.mean(e ** 2))) if len(e) else np.nan)
            ax.plot(SIGMAS, ys, "-o", color=colors[m], label=m)
        ax.set_title(f"cross-shore spacing {dx} m")
        ax.set_xlabel("elevation noise $\\sigma_z$ (m)")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("dune-toe RMSE (m)")
    axes[0].legend()
    fig.tight_layout()
    fig.savefig(OUT / "noise_sweep_curves.png", dpi=150)
    plt.close(fig)

    ss = []
    for pid in sorted({r["profile"] for r in cmp_rows}):
        xs = [float(r["x_est"]) for r in cmp_rows if r["profile"] == pid and r["target"] in METHODS]
        ss.append(spread(xs))
    ns = [float(r["pairwise_spread_m"]) for r in nl if r["kind"] == "planar"]
    fig, ax = plt.subplots(figsize=(5.5, 4.2))
    ax.boxplot([ss, ns], labels=["structured dunes\n(noise-free, n=24)", "planar-slope null\n(n=12)"])
    for i, v in enumerate((ss, ns), start=1):
        ax.plot(np.full(len(v), i) + np.linspace(-0.12, 0.12, len(v)), v, "k.", alpha=0.5)
    ax.set_ylabel("mean pairwise |x_a - x_b| of mc/rr/pd toes (m)")
    ax.set_title("Inter-method dune-toe dispersion (synthetic)")
    fig.tight_layout()
    fig.savefig(OUT / "null_dispersion_comparison.png", dpi=150)
    plt.close(fig)

    bundle = OUT / "results-bundle.tar.gz"
    with tarfile.open(bundle, "w:gz") as tar:
        for name in ("profiles.npz", "ground_truth.csv", "method_comparison.csv", "noise_resolution_sweep.csv", "planar_null.csv",
                     "summary_metrics.csv", "validation_report.json", "profiles_overlay.png", "noise_sweep_curves.png", "null_dispersion_comparison.png"):
            tar.add(locate(name), arcname=name)
        for root, _d, files in os.walk("inputs"):
            for fn in files:
                if fn.startswith("stage-") and fn.endswith(".json"):
                    tar.add(Path(root) / fn, arcname=fn)
    finish("render", t0)


if __name__ == "__main__":
    {"generate": generate, "compare": compare, "sweep": sweep, "nullctl": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
