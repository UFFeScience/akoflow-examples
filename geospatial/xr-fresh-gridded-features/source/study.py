"""xr_fresh (Mann, JOSS 2025): gridded time-series features, temporal interpolation and Kernel PCA on CPU.

Inputs: rasters bundled in mmann1123/xr_fresh@b260853 tests/data (MIT) and a SYNTHETIC 12x64x64 stack
generated here with numpy.random.default_rng(42) (CC0, labelled synthetic everywhere).
Stages: prepare | branch-features | branch-interpolation | branch-kpca | branch-tests | validate | render
"""
import hashlib, json, os, resource, shutil, subprocess, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
DATA = OUT / "data"
UP = Path("/opt/xr_fresh/tests/data")
T, H, W = 12, 64, 64
NODATA = -9999.0
MASK_T = (3, 6, 7)
FEATURES = {"minimum": [{}], "abs_energy": [{}], "mean_abs_change": [{}],
            "ratio_beyond_r_sigma": [{"r": 1}, {"r": 2}], "symmetry_looking": [{}],
            "sum": [{}], "quantile": [{"q": 0.05}, {"q": 0.95}]}
TOL = 1e-5


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def peak_mib():
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=1, default=float))


def write_stack(stack, prefix, nodata=None):
    import rasterio
    from rasterio.transform import from_origin
    tr = from_origin(500000.0, 7470000.0, 30.0, 30.0)  # synthetic grid, UTM 23S coordinates (EPSG:31983)
    paths = []
    for t in range(stack.shape[0]):
        p = DATA / f"{prefix}_{t + 1:02d}.tif"
        with rasterio.open(p, "w", driver="GTiff", height=H, width=W, count=1, dtype="float32",
                           crs="EPSG:31983", transform=tr, nodata=nodata) as dst:
            dst.write(stack[t].astype("float32"), 1)
        paths.append(p)
    return paths


def synthetic_truth():
    rng = np.random.default_rng(42)
    t = np.arange(T, dtype="float64")[:, None, None]
    yy, xx = np.mgrid[0:H, 0:W].astype("float64")
    region = (xx // 16).astype(int)  # 0 constant | 1 linear ramp | 2 sinusoid | 3 noise
    const = np.broadcast_to(0.5 + yy / 128.0, (T, H, W))
    ramp = (xx / 64.0) + 0.05 * t + 0 * yy
    sinus = 1.0 + 0.5 * np.sin(2 * np.pi * t / 12.0 + yy / 16.0)
    noise = rng.normal(1.0, 0.2, size=(T, H, W))
    stack = np.choose(np.broadcast_to(region, (T, H, W)), [const, ramp, sinus, noise])
    stack = stack.astype("float32")
    mask2d = ((xx + yy) % 3 == 0)
    return stack, region, mask2d


def prepare():
    DATA.mkdir(parents=True, exist_ok=True)
    stack, region, mask2d = synthetic_truth()
    masked = stack.copy()
    for k in MASK_T:
        masked[k][mask2d] = NODATA
    full = write_stack(stack, "synthetic")
    mpaths = write_stack(masked, "synthetic_masked", nodata=NODATA)
    np.savez(DATA / "synthetic_truth.npz", stack=stack, region=region, mask2d=mask2d, mask_t=np.array(MASK_T))
    bundled = sorted(UP.glob("RadT_tavg_2023*.tif")) + sorted(UP.glob("small_missing_*.tif"))
    for p in bundled:
        shutil.copy(p, DATA / p.name)
    import rasterio
    info = {}
    for p in sorted(DATA.glob("*.tif")):
        with rasterio.open(p) as r:
            a = r.read(1, masked=False).astype("float64")
            info[p.name] = dict(shape=[r.height, r.width], count=r.count, dtype=r.dtypes[0], crs=str(r.crs),
                                nodata=r.nodata, nan=int(np.isnan(a).sum()), sha256=sha(p))
    dump("manifest.json", {"synthetic": {"files": [p.name for p in full + mpaths], "generator": "numpy.random.default_rng(42)",
                                         "regions": "x//16: 0 constant 0.5+y/128, 1 ramp x/64+0.05t, 2 sinusoid 1+0.5 sin(2 pi t/12 + y/16), 3 N(1,0.2)",
                                         "mask": f"(x+y)%3==0 at t={list(MASK_T)} set to {NODATA}", "license": "CC0-1.0 (generated in workflow)"},
                           "bundled_source": "mmann1123/xr_fresh@b260853d46981ceb2ceb1562cb2117cbcd33dd49 tests/data (MIT)",
                           "files": info, "peak_rss_mib": peak_mib()})
    print(f"prepared {len(info)} rasters")


def ref_features(x):
    """Independent numpy references (float64) over axis 0."""
    m, s = x.mean(0), x.std(0)
    out = {"minimum": x.min(0), "abs_energy": (x ** 2).sum(0), "mean_abs_change": np.abs(np.diff(x, axis=0)).mean(0),
           "ratio_beyond_r_sigma_r_1": (np.abs(x - m) > 1 * s).sum(0) / len(x),
           "ratio_beyond_r_sigma_r_2": (np.abs(x - m) > 2 * s).sum(0) / len(x),
           "symmetry_looking": (np.abs(m - np.median(x, 0)) < 0.1 * (x.max(0) - x.min(0))).astype("float64"),
           "sum": x.sum(0), "quantile_q_0.05": np.quantile(x, 0.05, axis=0), "quantile_q_0.95": np.quantile(x, 0.95, axis=0)}
    return out


def run_features(files, band, outdir):
    import geowombat as gw
    from xr_fresh.extractors_series import extract_features_series
    t0 = time.perf_counter()
    extract_features_series([str(f) for f in files], FEATURES, band, str(outdir), num_workers=1, nodata=np.nan)
    return time.perf_counter() - t0


def read(p):
    import rasterio
    with rasterio.open(p) as r:
        return r.read().astype("float64"), r


def branch_features():
    import rasterio
    fo = OUT / "features"; fo.mkdir(exist_ok=True)
    syn = sorted(DATA.glob("synthetic_[0-9]*.tif")); rad = sorted(DATA.glob("RadT_tavg_2023*.tif"))
    rows, meta = [], {}
    dt_syn = run_features(syn, "synthetic", fo / "synthetic")
    dt_rad = run_features(rad, "radt", fo / "radt")
    truth = np.load(DATA / "synthetic_truth.npz")["stack"].astype("float64")
    ref = ref_features(truth)
    for name, r in ref.items():
        p = fo / "synthetic" / f"synthetic_{name}.tif"
        if not p.exists():
            rows.append(dict(dataset="synthetic", feature=name, produced=False)); continue
        a, src = read(p); a = a[0]
        err = np.abs(a - r); valid = np.isfinite(a)
        scale = np.maximum(np.abs(r), 1e-12)
        rows.append(dict(dataset="synthetic", feature=name, produced=True, max_abs_error=float(np.nanmax(err)),
                         max_rel_error=float(np.nanmax(err / scale)), nonfinite=int((~valid).sum()),
                         pixels=int(a.size), passes_abs_tol=bool(np.nanmax(err) <= TOL and valid.all())))
    with rasterio.open(rad[0]) as r0:
        shp, crs, tr = (r0.height, r0.width), r0.crs, r0.transform
        stack = np.stack([rasterio.open(f).read(1).astype("float64") for f in rad])
    inval = ~np.isfinite(stack).all(0)
    ref_rad = ref_features(np.where(np.isfinite(stack), stack, np.nan))
    for name in ref.keys():
        p = fo / "radt" / f"radt_{name}.tif"
        if not p.exists():
            rows.append(dict(dataset="radt", feature=name, produced=False)); continue
        with rasterio.open(p) as r:
            a = r.read(1).astype("float64"); same = (r.height, r.width) == shp and r.crs == crs and r.transform.almost_equals(tr)
        valid_px = ~inval
        err = np.abs(a - ref_rad[name])[valid_px]
        rows.append(dict(dataset="radt", feature=name, produced=True, grid_matches=bool(same),
                         finite_fraction_valid=float(np.isfinite(a[valid_px]).mean()) if valid_px.any() else None,
                         max_abs_error=float(np.nanmax(err)) if err.size else None,
                         max_rel_error=float(np.nanmax(err / np.maximum(np.abs(ref_rad[name][valid_px]), 1e-12))) if err.size else None,
                         mismatch_fraction_gt_1e_3=float((err > 1e-3).mean()) if err.size else None,
                         pixels=int(a.size), input_invalid_pixels=int(inval.sum())))
    dump("features.json", {"rows": rows, "seconds_synthetic": dt_syn, "seconds_radt": dt_rad, "radt_shape": list(shp),
                           "radt_crs": str(crs), "peak_rss_mib": peak_mib()})
    print(json.dumps(rows, indent=1, default=float)[:3000])


def run_interp(files, kind, outfile, missing):
    import geowombat as gw
    from xr_fresh.interpolate_series import interpolate_nan
    t0 = time.perf_counter()
    with gw.series([str(f) for f in files], transfer_lib="numpy", window_size=[256, 256]) as src:
        src.apply(func=interpolate_nan(interp_type=kind, missing_value=missing, count=len(src.filenames)),
                  outfile=str(outfile), num_workers=1, bands=1)
    return time.perf_counter() - t0


def branch_interpolation():
    io = OUT / "interp"; io.mkdir(exist_ok=True)
    tr = np.load(DATA / "synthetic_truth.npz"); truth, region, mask2d = tr["stack"].astype("float64"), tr["region"], tr["mask2d"]
    syn = sorted(DATA.glob("synthetic_masked_*.tif")); small = sorted(DATA.glob("small_missing_*.tif"))
    rows = []
    for kind in ("linear", "nearest", "cubic"):
        p = io / f"synthetic_{kind}.tif"; dt = run_interp(syn, kind, p, NODATA)
        a, _ = read(p)
        inp = np.stack([read(f)[0][0] for f in syn]); miss = inp == NODATA
        obs_err = float(np.abs(a - truth)[~miss].max())
        row = dict(dataset="synthetic_masked", method=kind, seconds=dt, bands=int(a.shape[0]),
                   missing_before=int(miss.sum()), missing_after=int((~np.isfinite(a) | (a == NODATA)).sum()),
                   observed_max_abs_error=obs_err)
        for rid, rname in enumerate(["constant", "ramp", "sinusoid", "noise"]):
            m3 = miss & (region[None] == rid)
            e = np.abs(a - truth)[m3]
            row[f"mae_{rname}"] = float(e.mean()); row[f"rmse_{rname}"] = float(np.sqrt((e ** 2).mean()))
        rows.append(row)
        p2 = io / f"small_missing_{kind}.tif"; dt2 = run_interp(small, kind, p2, np.nan)
        b, _ = read(p2)
        sin = np.stack([read(f)[0][0] for f in small]); smiss = ~np.isfinite(sin)
        allnan = smiss.all(0)
        interior = smiss & ~allnan[None]
        rows.append(dict(dataset="small_missing", method=kind, seconds=dt2, bands=int(b.shape[0]),
                         missing_before=int(smiss.sum()), missing_after=int((~np.isfinite(b)).sum()),
                         missing_fillable_before=int(interior.sum()), missing_fillable_after=int((~np.isfinite(b) & interior).sum()),
                         all_missing_pixels=int(allnan.sum()),
                         observed_max_abs_error=float(np.abs(b - sin)[~smiss].max())))
    dump("interpolation.json", {"rows": rows, "peak_rss_mib": peak_mib()})
    print(json.dumps(rows, indent=1, default=float))


KPCA_WIN = 64  # k_pca fits on min(10000, valid) pixels: a 10000^2 kernel (~800 MB) exceeds the 960 MiB slot


def crop_radt(ko):
    """First fully valid 64x64 window (stride 64) of the bundled RadT stack, written as GeoTIFFs."""
    import rasterio
    from rasterio.windows import Window
    rad = sorted(DATA.glob("RadT_tavg_2023*.tif"))
    stack = np.stack([rasterio.open(f).read(1) for f in rad]).astype("float64")
    ok = np.isfinite(stack).all(0)
    win = None
    for r0 in range(0, ok.shape[0] - KPCA_WIN + 1, KPCA_WIN):
        for c0 in range(0, ok.shape[1] - KPCA_WIN + 1, KPCA_WIN):
            if ok[r0:r0 + KPCA_WIN, c0:c0 + KPCA_WIN].all() and win is None:
                win = (r0, c0)
    out = []
    for f in rad:
        with rasterio.open(f) as src:
            w = Window(win[1], win[0], KPCA_WIN, KPCA_WIN); prof = src.profile.copy()
            prof.update(height=KPCA_WIN, width=KPCA_WIN, transform=src.window_transform(w))
            p = ko / f"crop_{f.name}"
            with rasterio.open(p, "w", **prof) as dst: dst.write(src.read(window=w))
        out.append(str(p))
    (ko / "radt_window.json").write_text(json.dumps({"row_off": win[0], "col_off": win[1], "size": KPCA_WIN}))
    return out


def branch_kpca():
    import ray, geowombat as gw
    import xr_fresh.dimension_reduction  # registers gw_ext
    ko = OUT / "kpca"; ko.mkdir(exist_ok=True)
    rad = crop_radt(ko)
    ray.init(num_cpus=1, object_store_memory=96 * 1024 ** 2, include_dashboard=False, log_to_driver=False)
    res = {}
    try:
        for label, files, bn in (("radt", rad, list(range(len(rad)))),
                                 ("synthetic", sorted(str(p) for p in DATA.glob("synthetic_[0-9]*.tif")), list(range(T)))):
            t0 = time.perf_counter()
            with gw.open(files, stack_dim="band", band_names=bn) as src:
                da = src.gw_ext.k_pca(gamma=15, n_components=3, n_workers=1, chunk_size=256)
                arr = np.asarray(da.values)
                valid = np.isfinite(src.values).all(0)
                hw = (int(src.y.size), int(src.x.size))
            np.save(ko / f"{label}_kpca.npy", arr.astype("float32"))
            res[label] = dict(seconds=time.perf_counter() - t0, shape=list(arr.shape), input_hw=list(hw),
                              components=int(arr.shape[-1]), valid_pixels=int(valid.sum()),
                              finite_fraction_valid=float(np.isfinite(arr[valid]).mean()) if valid.any() else None,
                              band_std=[float(np.nanstd(arr[..., i])) for i in range(arr.shape[-1])],
                              fit_sample=int(min(10000, valid.sum())))
    finally:
        ray.shutdown()
    res["radt_window"] = json.loads((ko / "radt_window.json").read_text())
    res["peak_rss_mib"] = peak_mib()
    dump("kpca.json", res); print(json.dumps(res, indent=1))


def branch_tests():
    to = OUT / "tests"; to.mkdir(exist_ok=True)
    work = Path("/tmp/xr_fresh_tests"); shutil.rmtree(work, ignore_errors=True)
    shutil.copytree("/opt/xr_fresh/tests", work / "tests")
    t0 = time.perf_counter()
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={(to / 'pytest.xml').resolve()}",
           "tests/test_feature_calculator_series.py", "tests/test_interpolation.py"]
    pr = subprocess.run(cmd, cwd=work, capture_output=True, text=True)
    (to / "pytest.log").write_text(pr.stdout + pr.stderr)
    import xml.etree.ElementTree as ET
    root = ET.parse(to / "pytest.xml").getroot(); s = root if root.tag == "testsuite" else root.find("testsuite")
    tests = {k: int(s.get(k, 0)) for k in ("tests", "failures", "errors", "skipped")}
    t_py = time.perf_counter() - t0
    syn = sorted(DATA.glob("synthetic_[0-9]*.tif")); msyn = sorted(DATA.glob("synthetic_masked_*.tif"))
    reps = []
    for i in (1, 2):
        d = to / f"repeat{i}"; d.mkdir(exist_ok=True)
        run_features(syn, "synthetic", d)
        run_interp(msyn, "linear", d / "interp_linear.tif", NODATA)
        reps.append(d)
    diffs = {}
    for p in sorted(reps[0].glob("*.tif")):
        a, _ = read(p); b, _ = read(reps[1] / p.name)
        diffs[p.name] = float(np.nanmax(np.abs(a - b))) if a.shape == b.shape else None
    hashes_equal = {p.name: sha(p) == sha(reps[1] / p.name) for p in sorted(reps[0].glob("*.tif"))}
    dump("tests.json", {"pytest": tests, "pytest_returncode": pr.returncode, "pytest_seconds": t_py,
                        "pytest_files": cmd[-2:], "determinism_max_abs_diff": diffs, "byte_identical": hashes_equal,
                        "peak_rss_mib": peak_mib()})
    shutil.rmtree(work, ignore_errors=True)
    print(json.dumps(tests), max([v for v in diffs.values() if v is not None] or [None]))


def validate():
    import csv
    f = json.loads((OUT / "features.json").read_text()); it = json.loads((OUT / "interpolation.json").read_text())
    k = json.loads((OUT / "kpca.json").read_text()); ts = json.loads((OUT / "tests.json").read_text())
    syn = [r for r in f["rows"] if r["dataset"] == "synthetic"]; rad = [r for r in f["rows"] if r["dataset"] == "radt"]
    c1 = all(r.get("passes_abs_tol") for r in syn)
    c2 = all(r.get("produced") and r.get("grid_matches") and r.get("finite_fraction_valid") == 1.0 for r in rad)
    si = [r for r in it["rows"] if r["dataset"] == "synthetic_masked"]; sm = [r for r in it["rows"] if r["dataset"] == "small_missing"]
    c3a = all(r["observed_max_abs_error"] <= TOL for r in it["rows"])
    c3b = all(r["missing_after"] < r["missing_before"] for r in it["rows"])
    lin = [r for r in si if r["method"] == "linear"][0]
    c3c = lin["mae_ramp"] <= 1e-4
    c4 = all(k[d]["components"] == 3 and k[d]["shape"][:2] == k[d]["input_hw"] and k[d]["finite_fraction_valid"] == 1.0
             for d in ("radt", "synthetic"))
    dd = [v for v in ts["determinism_max_abs_diff"].values()]
    c5 = all(v is not None and v <= 1e-6 for v in dd)
    crit = {
        "C1_synthetic_features_abs_err_le_1e-5": dict(passed=c1, observed={r["feature"]: r.get("max_abs_error") for r in syn}),
        "C2_radt_features_grid_and_finite": dict(passed=c2, observed={r["feature"]: [r.get("grid_matches"), r.get("finite_fraction_valid")] for r in rad}),
        "C3a_observed_preserved_le_1e-5": dict(passed=c3a, observed={f"{r['dataset']}/{r['method']}": r["observed_max_abs_error"] for r in it["rows"]}),
        "C3b_missing_reduced": dict(passed=c3b, observed={f"{r['dataset']}/{r['method']}": [r["missing_before"], r["missing_after"]] for r in it["rows"]}),
        "C3c_linear_ramp_mae_le_1e-4": dict(passed=c3c, observed=lin["mae_ramp"]),
        "C4_kpca_3_bands_hw_finite": dict(passed=c4, observed={d: [k[d]["shape"], k[d]["finite_fraction_valid"]] for d in ("radt", "synthetic")}),
        "C5_determinism_le_1e-6": dict(passed=c5, observed=ts["determinism_max_abs_diff"]),
        "C6_two_slot_speedup": dict(passed=None, observed="not measured (reference run on 1 slot only)"),
        "upstream_pytest": dict(passed=ts["pytest"]["failures"] == 0 and ts["pytest"]["errors"] == 0, observed=ts["pytest"]),
    }
    dump("validation_report.json", crit)
    with (OUT / "feature_errors.csv").open("w", newline="") as fh:
        keys = sorted({k for r in f["rows"] for k in r}); w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(f["rows"])
    with (OUT / "interpolation_metrics.csv").open("w", newline="") as fh:
        keys = sorted({k for r in it["rows"] for k in r}); w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(it["rows"])
    with (OUT / "metrics_summary.csv").open("w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["criterion", "passed"])
        for name, v in crit.items(): w.writerow([name, v["passed"]])
    print(json.dumps({n: v["passed"] for n, v in crit.items()}, indent=1))


def render():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fo = OUT / "features"
    feats = ["minimum", "abs_energy", "mean_abs_change", "quantile_q_0.95"]
    fig, axes = plt.subplots(2, 4, figsize=(16, 7.5))
    for i, ds in enumerate(("radt", "synthetic")):
        for j, n in enumerate(feats):
            a, _ = read(fo / ds / f"{ds}_{n}.tif"); ax = axes[i, j]
            im = ax.imshow(a[0], cmap="viridis"); fig.colorbar(im, ax=ax, shrink=0.8); ax.set_xticks([]); ax.set_yticks([])
            ax.set_title(f"{'RadT tavg 2023 (bundled)' if ds == 'radt' else 'synthetic stack'}\n{n}", fontsize=10)
    fig.suptitle("xr_fresh extract_features_series: pixel-wise temporal features (top: bundled rasters, bottom: SYNTHETIC)")
    fig.tight_layout(); fig.savefig(OUT / "fig_feature_maps.png", dpi=120); plt.close(fig)

    tr = np.load(DATA / "synthetic_truth.npz"); truth = tr["stack"].astype("float64"); mk = tr["mask2d"]
    syn = sorted(DATA.glob("synthetic_masked_*.tif")); inp = np.stack([read(f)[0][0] for f in syn])
    t = MASK_T[1]
    fig, axes = plt.subplots(2, 4, figsize=(16, 7.5))
    shown = np.where(inp[t] == NODATA, np.nan, inp[t])
    axes[0, 0].imshow(shown, cmap="viridis", vmin=0, vmax=1.6); axes[0, 0].set_title(f"SYNTHETIC input t={t + 1} (gaps white)")
    for j, kind in enumerate(("linear", "nearest", "cubic")):
        a, _ = read(OUT / "interp" / f"synthetic_{kind}.tif")
        axes[0, j + 1].imshow(a[t], cmap="viridis", vmin=0, vmax=1.6); axes[0, j + 1].set_title(f"{kind} interpolated")
        im = axes[1, j + 1].imshow(np.where(mk, np.abs(a[t] - truth[t]), np.nan), cmap="magma", vmin=0, vmax=0.3)
        axes[1, j + 1].set_title(f"|{kind} - truth| on gaps"); fig.colorbar(im, ax=axes[1, j + 1], shrink=0.8)
    sm = sorted(DATA.glob("small_missing_*.tif")); s0 = read(sm[1])[0][0]
    axes[1, 0].imshow(s0, cmap="viridis", aspect="auto"); axes[1, 0].set_title("bundled small_missing_2 (NaN = white)")
    for ax in axes.flat: ax.set_xticks([]); ax.set_yticks([])
    fig.suptitle("xr_fresh interpolate_nan: gap filling on synthetic regions (constant | ramp | sinusoid | noise)")
    fig.tight_layout(); fig.savefig(OUT / "fig_interpolation_comparison.png", dpi=120); plt.close(fig)

    fig, axes = plt.subplots(2, 3, figsize=(13, 8))
    for i, ds in enumerate(("radt", "synthetic")):
        a = np.load(OUT / "kpca" / f"{ds}_kpca.npy")
        for c in range(3):
            im = axes[i, c].imshow(a[..., c], cmap="RdBu_r"); fig.colorbar(im, ax=axes[i, c], shrink=0.8)
            axes[i, c].set_title(f"{'RadT 2023 64x64 window' if ds == 'radt' else 'SYNTHETIC'} KPCA component {c + 1}"); axes[i, c].set_xticks([]); axes[i, c].set_yticks([])
    fig.suptitle("xr_fresh k_pca (RBF, gamma=15, 3 components) on temporal stacks")
    fig.tight_layout(); fig.savefig(OUT / "fig_kpca_components.png", dpi=120); plt.close(fig)

    it = json.loads((OUT / "interpolation.json").read_text())["rows"]
    si = [r for r in it if r["dataset"] == "synthetic_masked"]
    fig, ax = plt.subplots(figsize=(9, 5)); regs = ["constant", "ramp", "sinusoid", "noise"]; x = np.arange(4)
    for j, r in enumerate(si):
        ax.bar(x + (j - 1) * 0.27, [max(r[f"mae_{g}"], 1e-9) for g in regs], 0.27, label=r["method"])
    ax.set_yscale("log"); ax.set_xticks(x, regs); ax.set_ylabel("MAE on masked cells (log)"); ax.axhline(1e-4, ls=":", c="k", label="C3c tolerance 1e-4")
    ax.set_title("Gap-filling error by synthetic signal type"); ax.legend(); fig.tight_layout(); fig.savefig(OUT / "fig_interpolation_mae.png", dpi=120); plt.close(fig)

    keep = ["manifest.json", "features.json", "interpolation.json", "kpca.json", "tests.json", "validation_report.json",
            "feature_errors.csv", "interpolation_metrics.csv", "metrics_summary.csv",
            "fig_feature_maps.png", "fig_interpolation_comparison.png", "fig_kpca_components.png", "fig_interpolation_mae.png",
            "tests/pytest.log", "tests/pytest.xml"]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for k in keep: tf.add(OUT / k, arcname=k)
        extra = sorted((OUT / "features" / "synthetic").glob("*.tif")) + sorted((OUT / "interp").glob("synthetic_*.tif")) \
            + sorted((OUT / "kpca").glob("*.npy")) + [OUT / "kpca" / "radt_window.json"]
        for p in extra: tf.add(p, arcname=str(p.relative_to(OUT)))  # full-size RadT feature rasters stay in the run workspace
    print(json.dumps({k: sha(OUT / k) for k in keep}, indent=1))


if __name__ == "__main__":
    warnings.filterwarnings("ignore")
    stage = sys.argv[1]
    {"prepare": prepare, "branch-features": branch_features, "branch-interpolation": branch_interpolation,
     "branch-kpca": branch_kpca, "branch-tests": branch_tests, "validate": validate, "render": render}[stage]()
