"""xagg gridded-to-polygon aggregation: analytical benchmark, resolution sweep, uniform null. Synthetic and deterministic."""
import csv
import json
import os
import resource
import sys
import tarfile
import time
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SPEC = {
    "synthetic": True,
    "seed": 20261210,
    "field": "T(lon, lat) = 20 + 0.8 lon - 0.5 lat (degrees C, synthetic)",
    "null_value": 15.0,
    "population": "synthetic density exp(-((lon-12)^2 + (lat+2)^2) / (2*5^2)), peak outside the domain toward the warm south-east",
    "grid_extent": [-1.0, 11.0],
    "resolutions": [1.0, 0.5, 0.25, 0.1],
    "benchmark_resolution": 0.1,
    "quadrature_step": 0.004,
    "densify_max_segment_deg": 0.05,
    "polygons": "9 jittered tessellation cells over [0.5, 9.5]^2 plus 3 overlay shapes (disk, hexagon, ellipse) that overlap the cells",
    "tolerances": {"benchmark_abs": 0.05, "weight_sum": 1e-6, "null_abs": 1e-9, "null_sd": 1e-9, "convergence_ratio": 0.25},
}


def T(lon, lat):
    return 20.0 + 0.8 * lon - 0.5 * lat


def POP(lon, lat):
    return np.exp(-((lon - 12.0) ** 2 + (lat + 2.0) ** 2) / (2 * 5.0 ** 2))


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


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


def polygons():
    from shapely import wkt
    return [(r["name"], r["kind"], wkt.loads(r["wkt"])) for r in read_csv("polygons.csv")]


def gdf(polys):
    import geopandas as gpd
    return gpd.GeoDataFrame({"name": [p[0] for p in polys]}, geometry=[p[2] for p in polys], crs="EPSG:4326")


def grid(res):
    import xarray as xr
    ds = xr.open_dataset(locate(f"grid_{res}.nc")).load()
    return ds


def run_xagg(ds, var, g, weights=None):
    import xagg as xa
    xa.set_options(silent=True)
    t0 = time.perf_counter()
    wm = xa.pixel_overlaps(ds[[var]], g, weights=weights, subset_bbox=False)
    t1 = time.perf_counter()
    agg = xa.aggregate(ds[[var]], wm)
    df = agg.to_dataframe()
    t2 = time.perf_counter()
    return wm, df, t1 - t0, t2 - t1


def weight_check(wm, use_pop):
    """Effective per-pixel weights as xagg combines them: rel_area (x auxiliary weight), renormalised per polygon."""
    out = []
    for _i, row in wm.agg.iterrows():
        rel = np.asarray(row["rel_area"], dtype=float).ravel()
        coords = np.asarray(row["coords"], dtype=float).reshape(-1, 2)
        lat, lon = coords[:, 0], coords[:, 1]
        w = rel * (POP(lon, lat) if use_pop else 1.0)
        w_eff = w / w.sum()
        out.append({"rel_area_sum": float(rel.sum()), "eff_sum": float(w_eff.sum()), "min_weight": float(min(rel.min(), w_eff.min())),
                    "pixels": int(rel.size), "reconstructed": float(np.sum(w_eff * T(lon, lat)))})
    return out


def exact(poly, step):
    """Quadrature on the sphere (cos-latitude area element) at a fine step inside the polygon."""
    import shapely
    x0, y0, x1, y1 = poly.bounds
    lon = np.arange(x0 + step / 2, x1, step)
    lat = np.arange(y0 + step / 2, y1, step)
    LON, LAT = np.meshgrid(lon, lat)
    inside = shapely.contains_xy(poly, LON, LAT)
    lo, la = LON[inside], LAT[inside]
    a = np.cos(np.radians(la))
    t = T(lo, la)
    p = POP(lo, la)
    return {"exact_area_sphere": float(np.sum(a * t) / a.sum()), "exact_pop_sphere": float(np.sum(a * p * t) / np.sum(a * p)),
            "quadrature_points": int(inside.sum())}


def prepare():
    t0 = time.time()
    import xarray as xr
    from shapely import affinity
    from shapely.geometry import Point, Polygon
    rng = np.random.default_rng(SPEC["seed"])
    xs = np.linspace(0.5, 9.5, 4)
    V = np.stack(np.meshgrid(xs, xs), -1)  # [row(lat), col(lon), (lon,lat)]
    V[1:3, 1:3] += rng.uniform(-0.6, 0.6, size=(2, 2, 2))
    rows = []
    for i in range(3):
        for j in range(3):
            ring = [V[i, j], V[i, j + 1], V[i + 1, j + 1], V[i + 1, j]]
            rows.append({"name": f"cell_{i}{j}", "kind": "tessellation", "wkt": Polygon([tuple(p) for p in ring]).wkt})
    c = rng.uniform(-0.3, 0.3, size=(3, 2))
    disk = Point(3.5 + c[0, 0], 6.5 + c[0, 1]).buffer(1.6, quad_segs=32)
    hexa = Polygon([(6.8 + c[1, 0] + 1.8 * np.cos(k * np.pi / 3), 3.2 + c[1, 1] + 1.8 * np.sin(k * np.pi / 3)) for k in range(6)])
    ell = affinity.rotate(affinity.scale(Point(5.0 + c[2, 0], 5.0 + c[2, 1]).buffer(1.0, quad_segs=32), 2.6, 1.0), 35)
    rows += [{"name": "overlay_disk", "kind": "overlay", "wkt": disk.wkt}, {"name": "overlay_hexagon", "kind": "overlay", "wkt": hexa.wkt},
             {"name": "overlay_ellipse", "kind": "overlay", "wkt": ell.wkt}]
    write_csv("polygons.csv", rows)
    lo, hi = SPEC["grid_extent"]
    for res in SPEC["resolutions"]:
        n = int(round((hi - lo) / res))
        centres = lo + res / 2 + res * np.arange(n)
        LON, LAT = np.meshgrid(centres, centres)
        ds = xr.Dataset({"tas": (("lat", "lon"), T(LON, LAT)), "pop": (("lat", "lon"), POP(LON, LAT)),
                         "tas_null": (("lat", "lon"), np.full(LON.shape, SPEC["null_value"]))},
                        coords={"lat": centres, "lon": centres}, attrs={"synthetic": "yes", "resolution_deg": res})
        ds.to_netcdf(OUT / f"grid_{res}.nc")
    (OUT / "domain_spec.json").write_text(json.dumps(SPEC, indent=1) + "\n")
    finish("prepare", t0, polygons=len(rows))


def benchmark():
    t0 = time.time()
    res = SPEC["benchmark_resolution"]
    polys = polygons()
    g = gdf(polys)
    ds = grid(res)
    wa, da, ta1, ta2 = run_xagg(ds, "tas", g)
    wp, dp, tp1, tp2 = run_xagg(ds, "tas", g, weights=ds["pop"])
    ca, cp = weight_check(wa, False), weight_check(wp, True)
    rows = []
    for k, (name, kind, poly) in enumerate(polys):
        ex = exact(poly, SPEC["quadrature_step"])
        cen = poly.centroid
        rows.append({"polygon": name, "kind": kind, "area_deg2": f"{poly.area:.6f}",
                     "xagg_area_mean": f"{da['tas'].iloc[k]:.10f}", "xagg_pop_mean": f"{dp['tas'].iloc[k]:.10f}",
                     "exact_centroid_planar": f"{T(cen.x, cen.y):.10f}", "exact_area_sphere": f"{ex['exact_area_sphere']:.10f}",
                     "exact_pop_sphere": f"{ex['exact_pop_sphere']:.10f}",
                     "err_area_vs_centroid": f"{da['tas'].iloc[k] - T(cen.x, cen.y):.3e}",
                     "err_area_vs_sphere": f"{da['tas'].iloc[k] - ex['exact_area_sphere']:.3e}",
                     "err_pop_vs_sphere": f"{dp['tas'].iloc[k] - ex['exact_pop_sphere']:.3e}",
                     "shift_pop_minus_area_xagg": f"{dp['tas'].iloc[k] - da['tas'].iloc[k]:.6f}",
                     "shift_pop_minus_area_exact": f"{ex['exact_pop_sphere'] - ex['exact_area_sphere']:.6f}",
                     "pixels": ca[k]["pixels"], "quadrature_points": ex["quadrature_points"]})
    write_csv("weighted_benchmark.csv", rows)
    wrows = []
    for mode, chk, df in (("area", ca, da), ("population", cp, dp)):
        for k, (name, _kind, _p) in enumerate(polys):
            c = chk[k]
            wrows.append({"resolution_deg": res, "mode": mode, "polygon": name, "pixels": c["pixels"], "rel_area_sum": f"{c['rel_area_sum']:.15f}",
                          "effective_weight_sum": f"{c['eff_sum']:.15f}", "min_weight": f"{c['min_weight']:.3e}",
                          "reconstruction_diff": f"{c['reconstructed'] - df['tas'].iloc[k]:.3e}"})
    write_csv("weight_normalization.csv", wrows)
    finish("benchmark", t0, overlap_s=round(ta1 + tp1, 3), aggregate_s=round(ta2 + tp2, 3))


def sweep():
    t0 = time.time()
    import shapely
    polys = polygons()
    ex = [exact(p, SPEC["quadrature_step"]) for _n, _k, p in polys]
    variants = {"raw": polys, "densified": [(n, k, shapely.segmentize(p, SPEC["densify_max_segment_deg"])) for n, k, p in polys]}
    rows, wrows = [], []
    for variant, ps in variants.items():
        g = gdf(ps)
        for res in SPEC["resolutions"]:
            ds = grid(res)
            wm, df, t1, t2 = run_xagg(ds, "tas", g)
            err = np.array([df["tas"].iloc[k] - ex[k]["exact_area_sphere"] for k in range(len(ps))])
            chk = weight_check(wm, False)
            rows.append({"polygons": variant, "resolution_deg": res, "grid_cells": ds.sizes["lat"] * ds.sizes["lon"], "mae": f"{np.mean(np.abs(err)):.6e}",
                         "max_abs_error": f"{np.max(np.abs(err)):.6e}", "rmse": f"{np.sqrt(np.mean(err ** 2)):.6e}",
                         "pixel_overlaps_s": f"{t1:.4f}", "aggregate_s": f"{t2:.4f}",
                         "max_weight_sum_dev": f"{max(abs(c['rel_area_sum'] - 1) for c in chk):.3e}"})
            for k, (name, _kind, _p) in enumerate(ps):
                wrows.append({"polygons": variant, "resolution_deg": res, "polygon": name, "xagg_area_mean": f"{df['tas'].iloc[k]:.10f}",
                              "exact_area_sphere": f"{ex[k]['exact_area_sphere']:.10f}", "error": f"{err[k]:.6e}", "pixels": chk[k]["pixels"]})
    write_csv("resolution_sweep.csv", rows)
    write_csv("resolution_sweep_polygons.csv", wrows)
    finish("sweep", t0)


def null():
    t0 = time.time()
    polys = polygons()
    g = gdf(polys)
    rows = []
    for res in SPEC["resolutions"]:
        ds = grid(res)
        for mode in ("area", "population"):
            _wm, df, _a, _b = run_xagg(ds, "tas_null", g, weights=ds["pop"] if mode == "population" else None)
            for k, (name, _kind, _p) in enumerate(polys):
                v = float(df["tas_null"].iloc[k])
                rows.append({"resolution_deg": res, "mode": mode, "polygon": name, "value": f"{v:.15f}", "deviation": f"{v - SPEC['null_value']:.3e}"})
    write_csv("uniform_null.csv", rows)
    finish("null", t0)


def aggregate():
    t0 = time.time()
    tol = SPEC["tolerances"]
    b, w, s, n = read_csv("weighted_benchmark.csv"), read_csv("weight_normalization.csv"), read_csv("resolution_sweep.csv"), read_csv("uniform_null.csv")
    f = lambda rows, k: np.array([float(r[k]) for r in rows])
    e_cent, e_sph, e_pop = f(b, "err_area_vs_centroid"), f(b, "err_area_vs_sphere"), f(b, "err_pop_vs_sphere")
    sh_x, sh_e = f(b, "shift_pop_minus_area_xagg"), f(b, "shift_pop_minus_area_exact")
    mae = f([r for r in s if r["polygons"] == "raw"], "mae")
    mae_d = f([r for r in s if r["polygons"] == "densified"], "mae")
    dev = f(n, "deviation")
    sds = []
    for res in SPEC["resolutions"]:
        for mode in ("area", "population"):
            sds.append(float(np.std([float(r["value"]) for r in n if float(r["resolution_deg"]) == res and r["mode"] == mode])))
    c = {
        "C1a_area_mean_within_0.05_of_planar_centroid": {"pass": bool(np.all(np.abs(e_cent) <= tol["benchmark_abs"])), "max_abs": float(np.max(np.abs(e_cent)))},
        "C1a_area_mean_within_0.05_of_spherical_integral": {"pass": bool(np.all(np.abs(e_sph) <= tol["benchmark_abs"])), "max_abs": float(np.max(np.abs(e_sph)))},
        "C1b_population_shift_positive_all_polygons": {"pass": bool(np.all(sh_x > 0)), "min_shift": float(sh_x.min()), "max_shift": float(sh_x.max()),
                                                       "exact_shift_positive_all": bool(np.all(sh_e > 0)), "max_abs_pop_error_vs_sphere": float(np.max(np.abs(e_pop)))},
        "C2_weight_normalization": {"pass": bool(np.all(np.abs(f(w, "effective_weight_sum") - 1) <= tol["weight_sum"]) and np.all(np.abs(f(w, "rel_area_sum") - 1) <= tol["weight_sum"]) and np.all(f(w, "min_weight") >= 0)),
                                    "max_rel_area_sum_dev": float(np.max(np.abs(f(w, "rel_area_sum") - 1))), "max_effective_sum_dev": float(np.max(np.abs(f(w, "effective_weight_sum") - 1))),
                                    "min_weight": float(f(w, "min_weight").min()), "max_reconstruction_diff": float(np.max(np.abs(f(w, "reconstruction_diff"))))},
        "C3_resolution_convergence": {"pass": bool(np.all(np.diff(mae) < 0) and mae[-1] < tol["convergence_ratio"] * mae[0]),
                                      "monotone": bool(np.all(np.diff(mae) < 0)), "mae": dict(zip([str(r) for r in SPEC["resolutions"]], mae.tolist())),
                                      "ratio_0.1_over_1.0": float(mae[-1] / mae[0]),
                                      "note": "pre-declared criterion, evaluated on the original polygons (straight edges between vertices)"},
        "D3_diagnostic_densified_edges": {"pass": bool(np.all(np.diff(mae_d) < 0) and mae_d[-1] < tol["convergence_ratio"] * mae_d[0]),
                                          "monotone": bool(np.all(np.diff(mae_d) < 0)), "mae": dict(zip([str(r) for r in SPEC["resolutions"]], mae_d.tolist())),
                                          "ratio_0.1_over_1.0": float(mae_d[-1] / mae_d[0]),
                                          "note": "diagnostic added after the first local test, not a pre-declared criterion: polygon edges segmentized to 0.05 deg before xagg projects them to EASE-Grid 2.0 (EPSG:6931 for an all-northern domain)"},
        "C4_uniform_null": {"pass": bool(np.all(np.abs(dev) <= tol["null_abs"]) and max(sds) <= tol["null_sd"]), "max_abs_deviation": float(np.max(np.abs(dev))), "max_inter_polygon_sd": max(sds)},
    }
    report = {"synthetic": True, "package": "xagg 0.3.3.1", "criteria": c, "all_pass": all(v["pass"] for k, v in c.items() if k.startswith("C")),
              "C5_operational": "evaluated outside the workflow (artifacts non-empty; 2-slot comparison not measured)"}
    (OUT / "validation_report.json").write_text(json.dumps(report, indent=1) + "\n")
    write_csv("summary_metrics.csv", [{"criterion": k, "pass": v["pass"], "detail": json.dumps({kk: vv for kk, vv in v.items() if kk != "pass"})} for k, v in c.items()])
    finish("aggregate", t0, all_pass=report["all_pass"])


def render():
    t0 = time.time()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import xagg as xa
    polys = polygons()
    b, s, n = read_csv("weighted_benchmark.csv"), read_csv("resolution_sweep.csv"), read_csv("uniform_null.csv")
    sp = read_csv("resolution_sweep_polygons.csv")
    ds = grid(0.1)
    colors = plt.cm.tab20(np.linspace(0, 1, len(polys)))

    def outline(ax, lw=1.2):
        for (name, kind, p), col in zip(polys, colors):
            x, y = p.exterior.xy
            ax.plot(x, y, color="k" if kind == "tessellation" else "m", lw=lw, ls="-" if kind == "tessellation" else "--")
            ax.text(p.centroid.x, p.centroid.y, name.replace("overlay_", "").replace("cell_", ""), fontsize=7, ha="center", va="center")

    fig, axes = plt.subplots(1, 3, figsize=(16, 5))
    m = axes[0].pcolormesh(ds.lon, ds.lat, ds.tas, cmap="RdYlBu_r", shading="nearest")
    fig.colorbar(m, ax=axes[0], label="T (synthetic, °C)")
    outline(axes[0])
    axes[0].set(title="Synthetic linear field on the 0.1° grid\n12 polygons (dashed = overlapping overlays)", xlabel="lon (°)", ylabel="lat (°)", xlim=(-1, 11), ylim=(-1, 11))
    m = axes[1].pcolormesh(ds.lon, ds.lat, ds["pop"], cmap="viridis", shading="nearest")
    fig.colorbar(m, ax=axes[1], label="synthetic population density (relative)")
    outline(axes[1])
    axes[1].set(title="Synthetic population weight raster", xlabel="lon (°)", xlim=(-1, 11), ylim=(-1, 11))
    g1 = grid(1.0)
    wm = xa.pixel_overlaps(g1[["tas"]], gdf(polys), subset_bbox=False)
    k = [p[0] for p in polys].index("overlay_ellipse")
    row = wm.agg.iloc[k]
    rel = np.asarray(row["rel_area"], dtype=float).ravel()
    cc = np.asarray(row["coords"], dtype=float).reshape(-1, 2)
    W = np.full((g1.sizes["lat"], g1.sizes["lon"]), np.nan)
    for (la, lo), r in zip(cc, rel):
        W[np.argmin(np.abs(g1.lat.values - la)), np.argmin(np.abs(g1.lon.values - lo))] = r
    m = axes[2].pcolormesh(g1.lon, g1.lat, W, cmap="magma_r", shading="nearest", edgecolors="0.7", linewidth=0.3)
    fig.colorbar(m, ax=axes[2], label="xagg relative overlap weight")
    x, y = polys[k][2].exterior.xy
    axes[2].plot(x, y, "c-", lw=2)
    axes[2].set(title=f"Partial-pixel overlap weights, 1.0° grid\noverlay_ellipse, {rel.size} pixels, Σw = {rel.sum():.12f}", xlabel="lon (°)", xlim=(-1, 11), ylim=(-1, 11))
    fig.tight_layout()
    fig.savefig(OUT / "domain_and_overlap_weights.png", dpi=130)
    plt.close(fig)

    names = [r["polygon"].replace("overlay_", "ov_") for r in b]
    x = np.arange(len(b))
    col = lambda rows, key: np.array([float(r[key]) for r in rows])
    fig, axes = plt.subplots(1, 2, figsize=(15, 5))
    axes[0].bar(x - 0.2, col(b, "err_area_vs_centroid"), 0.4, label="xagg − planar centroid value")
    axes[0].bar(x + 0.2, col(b, "err_area_vs_sphere"), 0.4, label="xagg − spherical area integral")
    axes[0].axhline(0.05, color="r", ls=":", label="±0.05 tolerance")
    axes[0].axhline(-0.05, color="r", ls=":")
    axes[0].set_xticks(x, names, rotation=45, ha="right")
    axes[0].set(title="Area-weighted polygon means, 0.1° grid", ylabel="error (°C)")
    axes[0].legend(fontsize=8)
    axes[1].bar(x - 0.2, col(b, "shift_pop_minus_area_xagg"), 0.4, label="xagg")
    axes[1].bar(x + 0.2, col(b, "shift_pop_minus_area_exact"), 0.4, label="exact quadrature")
    axes[1].set_xticks(x, names, rotation=45, ha="right")
    axes[1].set(title="Population-weighted minus area-weighted mean\n(density rises toward the warm south-east)", ylabel="shift (°C)")
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "weighted_benchmark.png", dpi=130)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(16, 4.6))
    for variant, c0 in (("raw", "C0"), ("densified", "C1")):
        sv = [q for q in s if q["polygons"] == variant]
        r = col(sv, "resolution_deg")
        axes[0].loglog(r, col(sv, "mae"), "o-", color=c0, label=f"MAE, {variant} polygons")
        axes[0].loglog(r, col(sv, "max_abs_error"), "s--", color=c0, alpha=0.6, label=f"max |error|, {variant}")
    axes[0].loglog(r, col(sv, "mae")[0] * (r / r[0]) ** 2, "k:", label="second-order slope")
    axes[0].invert_xaxis()
    axes[0].set(title="Error vs spherical integral\n(densified = edges split every 0.05° before projection)", xlabel="grid spacing Δ (°)", ylabel="|error| (°C)")
    axes[0].legend(fontsize=8)
    for (name, _k, _p), c in zip(polys, colors):
        rows = [q for q in sp if q["polygon"] == name and q["polygons"] == "raw"]
        axes[1].semilogy(col(rows, "resolution_deg"), np.abs(col(rows, "error")) + 1e-12, "o-", color=c, lw=1, ms=3, label=name)
    axes[1].invert_xaxis()
    axes[1].set(title="Per-polygon |error|, original polygons", xlabel="grid spacing Δ (°)")
    axes[1].legend(fontsize=6, ncol=2)
    sr = [q for q in s if q["polygons"] == "raw"]
    axes[2].loglog(col(sr, "grid_cells"), col(sr, "pixel_overlaps_s"), "o-", label="pixel_overlaps")
    axes[2].loglog(col(sr, "grid_cells"), col(sr, "aggregate_s"), "s-", label="aggregate")
    axes[2].set(title="Wall-clock inside the sweep activity", xlabel="grid cells", ylabel="seconds")
    axes[2].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "resolution_convergence.png", dpi=130)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.6))
    for mode, mk in (("area", "o"), ("population", "x")):
        for res in SPEC["resolutions"]:
            rows = [q for q in n if q["mode"] == mode and float(q["resolution_deg"]) == res]
            ax.plot(np.arange(len(rows)), np.abs(col(rows, "deviation")) + 1e-18, mk, label=f"{mode}, Δ={res}°")
    ax.axhline(1e-9, color="r", ls=":", label="tolerance 1e-9")
    ax.set_yscale("log")
    ax.set_xticks(np.arange(len(polys)), [p[0].replace("overlay_", "ov_") for p in polys], rotation=45, ha="right")
    ax.set(title="Uniform null T₀ = 15: |aggregated − 15| (exact zero plotted at 1e-18)", ylabel="absolute deviation")
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(OUT / "uniform_null.png", dpi=130)
    plt.close(fig)

    names = ["domain_spec.json", "polygons.csv", "weighted_benchmark.csv", "weight_normalization.csv", "resolution_sweep.csv",
             "resolution_sweep_polygons.csv", "uniform_null.csv", "summary_metrics.csv", "validation_report.json"] + \
            [f"stage-{k}.json" for k in ("prepare", "benchmark", "sweep", "null", "aggregate")]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:
        for name in names:
            tar.add(locate(name), arcname=name)
    finish("render", t0)


if __name__ == "__main__":
    {"prepare": prepare, "benchmark": benchmark, "sweep": sweep, "uniform-null": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
