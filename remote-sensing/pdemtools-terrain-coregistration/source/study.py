"""pDEMtools terrain attributes against analytic surfaces, coregistration offset recovery and a planar null control.

Subcommands: generate, terrain, coreg, planar, aggregate, render. Outputs go to ./outputs; dependency outputs are
read from ./inputs (or ./outputs when produced by the same activity).
"""
import csv
import gzip
import hashlib
import io
import json
import math
import os
import sys
import tarfile
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 20261210
CRS = "EPSG:3413"
A_HILL, S_HILL = 50.0, 60.0
SHIFT = (6.0, -4.0, 3.0)  # imposed (dx, dy, dz) in metres: moved DEM = reference sampled at (x + 6, y - 4), plus 3 m
NOISE_SD = 0.1
TILT_DEG = 10.0
METHODS = ("Florinsky", "ZevenbergThorne")
CURV = ["plan_curvature", "horizontal_curvature", "vertical_curvature", "horizontal_excess", "vertical_excess",
        "mean_curvature", "gaussian_curvature", "unsphericity_curvature", "minimal_curvature", "maximal_curvature"]
SINE = (8.0, 120.0, 160.0)  # amplitude (m), wavelengths (m) in x and y


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        w = csv.writer(handle, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as handle:
        return list(csv.DictReader(handle))


def write_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def grid(res, n=None):
    """Cell-centre coordinates (x east, y north descending) of a square 400 m DEM centred on the origin."""
    n = n or int(round(400.0 / res))
    x = res * np.arange(n) + res / 2 - 200.0
    y = 200.0 - res * np.arange(n) - res / 2
    return np.meshgrid(x, y), x, y


def hill(X, Y):
    return A_HILL * np.exp(-(X ** 2 + Y ** 2) / (2 * S_HILL ** 2))


def sine(X, Y):
    a, lx, ly = SINE
    return a * np.sin(2 * np.pi * X / lx) * np.sin(2 * np.pi * Y / ly)


def combined(X, Y):
    return hill(X, Y) + 12.0 * np.sin(X / 25.0) * np.cos(Y / 35.0) + 0.05 * X


def analytic(kind, X, Y):
    """Return z, slope (degrees) and mean curvature H = -[(1+q^2) r - 2 p q s + (1+p^2) t] / (2 (1+p^2+q^2)^1.5)."""
    if kind == "hill":
        z = hill(X, Y)
        p = -X / S_HILL ** 2 * z
        q = -Y / S_HILL ** 2 * z
        r = (X ** 2 / S_HILL ** 4 - 1 / S_HILL ** 2) * z
        t = (Y ** 2 / S_HILL ** 4 - 1 / S_HILL ** 2) * z
        s = X * Y / S_HILL ** 4 * z
    else:
        a, lx, ly = SINE
        kx, ky = 2 * np.pi / lx, 2 * np.pi / ly
        sx, cx, sy, cy = np.sin(kx * X), np.cos(kx * X), np.sin(ky * Y), np.cos(ky * Y)
        z = a * sx * sy
        p, q = a * kx * cx * sy, a * ky * sx * cy
        r, t, s = -a * kx ** 2 * sx * sy, -a * ky ** 2 * sx * sy, a * kx * ky * cx * cy
    g = p ** 2 + q ** 2
    h = -((1 + q ** 2) * r - 2 * p * q * s + (1 + p ** 2) * t) / (2 * (1 + g) ** 1.5)
    return z, np.degrees(np.arctan(np.sqrt(g))), h


def to_dem(z, res):
    import rioxarray  # noqa: F401
    import xarray as xr
    n = z.shape[0]
    x = res * np.arange(n) + res / 2 - 200.0
    y = 200.0 - res * np.arange(n) - res / 2
    da = xr.DataArray(np.asarray(z, dtype="float64"), dims=("y", "x"), coords={"y": y, "x": x})
    return da.rio.write_crs(CRS)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def generate():
    rng = np.random.default_rng(SEED)
    files = {}
    (X2, Y2), _, _ = grid(2.0)
    (X4, Y4), _, _ = grid(4.0)
    files["hill_2m.npy"] = hill(X2, Y2)
    files["hill_4m.npy"] = hill(X4, Y4)
    files["sine_2m.npy"] = sine(X2, Y2)
    files["sine_4m.npy"] = sine(X4, Y4)
    files["plane_2m.npy"] = np.tan(np.radians(TILT_DEG)) * X2
    files["coreg_reference.npy"] = combined(X2, Y2)
    files["coreg_moved.npy"] = combined(X2 + SHIFT[0], Y2 + SHIFT[1]) + SHIFT[2] + rng.normal(0, NOISE_SD, X2.shape)
    rows = []
    for name, arr in files.items():
        np.save(OUT / name, arr)
        rows.append([name, arr.shape[0], arr.shape[1], f"{arr.min():.6f}", f"{arr.max():.6f}", sha(OUT / name)])
    write_csv("dem-manifest.csv", ["file", "rows", "cols", "min_m", "max_m", "sha256"], rows)
    write_json("generator.json", {"seed": SEED, "crs": CRS, "extent_m": 400, "hill": {"amplitude_m": A_HILL, "sigma_m": S_HILL},
                                  "sine": {"amplitude_m": SINE[0], "wavelength_x_m": SINE[1], "wavelength_y_m": SINE[2]},
                                  "tilt_deg": TILT_DEG, "imposed_shift_xyz_m": list(SHIFT), "noise_sd_m": NOISE_SD})


def interior(arr, res, margin_m=20.0):
    k = int(round(margin_m / res))
    return arr[k:-k, k:-k]


def terrain():
    rows = []
    for method in METHODS:
        for kind in ("hill", "sine"):
            for res in (2.0, 4.0):
                tag = f"{kind}_{int(res)}m"
                z = np.load(locate(f"{tag}.npy"))
                (X, Y), _, _ = grid(res)
                _, sl_a, h_a = analytic(kind, X, Y)
                t = to_dem(z, res).pdt.terrain(["slope", "mean_curvature"], method=method, resolution=res)
                e = interior(t["slope"].values - sl_a, res)
                h = interior(t["mean_curvature"].values, res)
                ha = interior(h_a, res)
                hr = float(ha.max() - ha.min())
                herr = h - ha
                rows.append([method, kind, res, f"{np.nanmedian(np.abs(e)):.6f}", f"{math.sqrt(np.nanmean(e ** 2)):.6f}",
                             f"{np.nanmean(e):.6f}", f"{math.sqrt(np.nanmean(herr ** 2)):.9f}", f"{hr:.9f}",
                             f"{100 * math.sqrt(np.nanmean(herr ** 2)) / hr:.4f}", int(np.isnan(t['slope'].values).sum())])
                if tag == "hill_2m":
                    np.save(OUT / f"slope-error-hill-2m-{method}.npy", (t["slope"].values - sl_a).astype("float32"))
    write_csv("terrain-vs-analytic.csv", ["method", "surface", "spacing_m", "slope_median_abs_error_deg", "slope_rmse_deg",
                                           "slope_mean_error_deg", "mean_curvature_rmse_per_m", "analytic_curvature_range_per_m",
                                           "curvature_rmse_percent_of_range", "nan_cells"], rows)


def coreg():
    import pdemtools  # noqa: F401
    ref = to_dem(np.load(locate("coreg_reference.npy")), 2.0)
    mov = to_dem(np.load(locate("coreg_moved.npy")), 2.0)
    pre = float(np.sqrt(np.nanmean((mov.values - ref.values) ** 2)))
    out, stats = mov.pdt.coregister_dems(ref, return_stats=True, verbose=False)
    post = float(np.sqrt(np.nanmean((out.values - ref.values) ** 2)))
    # control: a DEM identical to the reference apart from the same noise must not be moved
    rng = np.random.default_rng(SEED + 1)
    ctl = to_dem(np.load(locate("coreg_reference.npy")) + rng.normal(0, NOISE_SD, ref.shape), 2.0)
    _, cstats = ctl.pdt.coregister_dems(ref, return_stats=True, verbose=False)
    dx, dy, dz = (float(stats[k]) for k in ("x_offset", "y_offset", "z_offset"))
    write_csv("coregistration.csv", ["case", "x_offset_m", "y_offset_m", "z_offset_m", "horizontal_error_m", "vertical_error_m", "rmse_before_m", "rmse_after_m", "status"],
              [["shifted_noisy_copy", f"{dx:.6f}", f"{dy:.6f}", f"{dz:.6f}", f"{math.hypot(dx + SHIFT[0], dy + SHIFT[1]):.6f}",
                f"{abs(dz - SHIFT[2]):.6f}", f"{pre:.6f}", f"{post:.6f}", stats.get("coreg_status")],
               ["noise_only_control", f"{float(cstats['x_offset']):.6f}", f"{float(cstats['y_offset']):.6f}", f"{float(cstats['z_offset']):.6f}",
                f"{math.hypot(float(cstats['x_offset']), float(cstats['y_offset'])):.6f}", f"{abs(float(cstats['z_offset'])):.6f}", "", "", cstats.get("coreg_status")]])
    np.save(OUT / "coreg-before-after.npy", np.stack([mov.values - ref.values, out.values - ref.values]).astype("float32"))


def planar():
    z = np.load(locate("plane_2m.npy"))
    rows = []
    for method in METHODS:
        t = to_dem(z, 2.0).pdt.terrain(["slope"] + CURV, method=method, resolution=2.0)
        sl = interior(t["slope"].values, 2.0)
        rows.append([method, "slope_deg", f"{np.nanmin(sl):.9f}", f"{np.nanmax(sl):.9f}", f"{TILT_DEG}", f"{np.nanmax(np.abs(sl - TILT_DEG)):.9f}", f"{np.tan(np.radians(np.nanmedian(sl))) / np.tan(np.radians(TILT_DEG)):.9f}"])
        for name in CURV:
            v = interior(t[name].values, 2.0)
            rows.append([method, name, f"{np.nanmin(v):.3e}", f"{np.nanmax(v):.3e}", "0", f"{np.nanmax(np.abs(v)):.3e}", ""])
    write_csv("planar-null.csv", ["method", "layer", "interior_min", "interior_max", "expected", "max_abs_deviation", "tan_slope_ratio"], rows)


def tf(x):
    return float(x)


def aggregate():
    ter = read_csv("terrain-vs-analytic.csv")
    co = read_csv("coregistration.csv")
    pl = read_csv("planar-null.csv")
    checks = []

    def add(cid, text, ok, detail):
        checks.append({"id": cid, "criterion": text, "passed": bool(ok), "observed": detail})

    def row(m, k, r):
        return next(x for x in ter if x["method"] == m and x["surface"] == k and float(x["spacing_m"]) == r)
    for m in METHODS:
        h2, h4 = row(m, "hill", 2.0), row(m, "hill", 4.0)
        ok = (tf(h2["slope_median_abs_error_deg"]) <= 0.5 and tf(h2["curvature_rmse_percent_of_range"]) <= 5.0
              and tf(h2["slope_rmse_deg"]) <= tf(h4["slope_rmse_deg"]))
        add(f"C1-{m}", f"[{m}] Gaussian hill at 2 m: median |slope error| <= 0.5 deg, mean-curvature RMSE <= 5% of range, slope RMSE not larger than at 4 m", ok,
            f"median |slope error| {h2['slope_median_abs_error_deg']} deg; curvature RMSE {h2['curvature_rmse_percent_of_range']}% of range; slope RMSE 2 m {h2['slope_rmse_deg']} deg vs 4 m {h4['slope_rmse_deg']} deg")
    s = co[0]
    add("C2", "coregistration recovers the imposed shift (horizontal error <= 1 m, vertical error <= 0.25 m) and lowers RMSE",
        tf(s["horizontal_error_m"]) <= 1.0 and tf(s["vertical_error_m"]) <= 0.25 and tf(s["rmse_after_m"]) < tf(s["rmse_before_m"]),
        f"offsets (x, y, z) = ({s['x_offset_m']}, {s['y_offset_m']}, {s['z_offset_m']}) m; horizontal error {s['horizontal_error_m']} m, vertical error {s['vertical_error_m']} m; RMSE {s['rmse_before_m']} -> {s['rmse_after_m']} m; noise-only control offset {co[1]['horizontal_error_m']} m horizontal")
    for m in METHODS:
        sl = next(r for r in pl if r["method"] == m and r["layer"] == "slope_deg")
        curv = [tf(r["max_abs_deviation"]) for r in pl if r["method"] == m and r["layer"] in CURV]
        add(f"C3-{m}", f"[{m}] planar 10 deg surface: slope within 0.01 deg of 10 everywhere in the interior and every curvature layer max |value| <= 1e-9 per m",
            tf(sl["max_abs_deviation"]) <= 0.01 and max(curv) <= 1e-9,
            f"slope range {sl['interior_min']} to {sl['interior_max']} deg (max deviation {sl['max_abs_deviation']}; tan-slope ratio {sl['tan_slope_ratio']}); largest curvature magnitude {max(curv):.3e} per m")
    files = ["dem-manifest.csv", "generator.json", "terrain-vs-analytic.csv", "coregistration.csv", "planar-null.csv"]
    finite = all(math.isfinite(tf(v)) for r in ter for v in (r["slope_rmse_deg"], r["mean_curvature_rmse_per_m"])) and all(math.isfinite(tf(r[k])) for r in co for k in ("x_offset_m", "y_offset_m", "z_offset_m"))
    add("C5", "all result tables are non-empty and finite", finite and all(locate(f).stat().st_size > 0 for f in files), f"{len(files)} tables, finite={finite}")
    write_json("validation-report.json", {"checks": checks, "all_passed": all(c["passed"] for c in checks)})
    print(json.dumps({c["id"]: c["passed"] for c in checks}))


def render():
    import matplotlib.pyplot as plt
    ter = read_csv("terrain-vs-analytic.csv")
    pl = read_csv("planar-null.csv")
    fig, ax = plt.subplots(2, 2, figsize=(11, 9))
    for i, m in enumerate(METHODS):
        e = np.load(locate(f"slope-error-hill-2m-{m}.npy"))
        im = ax[0, i].imshow(e, cmap="RdBu_r", vmin=-5, vmax=5, extent=[-200, 200, -200, 200])
        ax[0, i].set_title(f"Slope error on the Gaussian hill, {m}\n(degrees, estimated minus analytic)")
        ax[0, i].set_xlabel("x (m)")
        ax[0, i].set_ylabel("y (m)")
        fig.colorbar(im, ax=ax[0, i], shrink=0.8)
    b = np.load(locate("coreg-before-after.npy"))
    for i, (name, a) in enumerate((("Before coregistration", b[0]), ("After coregistration", b[1]))):
        im = ax[1, i].imshow(a, cmap="RdBu_r", vmin=-6, vmax=6, extent=[-200, 200, -200, 200])
        ax[1, i].set_title(f"{name}: shifted noisy DEM minus reference (m)")
        ax[1, i].set_xlabel("x (m)")
        ax[1, i].set_ylabel("y (m)")
        fig.colorbar(im, ax=ax[1, i], shrink=0.8)
    fig.tight_layout()
    fig.savefig(OUT / "terrain-and-coregistration-maps.png", dpi=140)
    fig2, ax2 = plt.subplots(1, 2, figsize=(11, 4.2))
    labels = [f"{m[:4]} {k} {int(float(r['spacing_m']))} m" for r in ter for m, k in [(r["method"], r["surface"])]]
    ax2[0].bar(range(len(ter)), [float(r["slope_rmse_deg"]) for r in ter], color=["#4477aa" if r["method"] == "Florinsky" else "#ee6677" for r in ter])
    ax2[0].set_xticks(range(len(ter)), labels, rotation=60, ha="right", fontsize=7)
    ax2[0].set_ylabel("slope RMSE against analytic (degrees)")
    ax2[0].set_title("Terrain-slope accuracy by method, surface and spacing")
    ratios = [(r["method"], float(r["tan_slope_ratio"])) for r in pl if r["layer"] == "slope_deg"]
    ax2[1].bar([m for m, _ in ratios], [v for _, v in ratios], color=["#4477aa", "#ee6677"])
    ax2[1].axhline(1.0, color="k", ls="--", lw=0.8)
    ax2[1].set_ylabel("tan(estimated slope) / tan(true slope)")
    ax2[1].set_title("Exact planar surface (10 degrees)")
    for i, (_, v) in enumerate(ratios):
        ax2[1].text(i, v + 0.01, f"{v:.4f}", ha="center")
    fig2.tight_layout()
    fig2.savefig(OUT / "slope-accuracy-and-planar-null.png", dpi=140)
    files = ["dem-manifest.csv", "generator.json", "terrain-vs-analytic.csv", "coregistration.csv", "planar-null.csv", "validation-report.json"]
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        for f in files + ["terrain-and-coregistration-maps.png", "slope-accuracy-and-planar-null.png"]:
            data = (locate(f) if f not in ("terrain-and-coregistration-maps.png", "slope-accuracy-and-planar-null.png") else OUT / f).read_bytes()
            (OUT / f).write_bytes(data)
            info = tarfile.TarInfo(f)
            info.size, info.mtime, info.uid, info.gid = len(data), 0, 0, 0
            tar.addfile(info, io.BytesIO(data))
    with open(OUT / "results-bundle.tar.gz", "wb") as handle:
        with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0) as gz:
            gz.write(raw.getvalue())


if __name__ == "__main__":
    import pdemtools  # noqa: F401  (registers the .pdt accessor)
    {"generate": generate, "terrain": terrain, "coreg": coreg, "planar": planar, "aggregate": aggregate, "render": render}[sys.argv[1]]()
