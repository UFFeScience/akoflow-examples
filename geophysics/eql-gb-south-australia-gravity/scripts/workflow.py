"""Gradient-boosted equivalent sources, South Australia ground gravity (issue #802).

Subcommands: prepare-image-inputs, stage, cv-shard, fit-grid, gallery.
Scientific activities run offline; the NetCDF is downloaded and hash-checked at image build.
"""
import argparse
import csv
import hashlib
import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")

DATA_URL = "https://github.com/compgeolab/australia-gravity-data/releases/download/v1.0/australia-ground-gravity.nc"
DATA_NAME = "australia-ground-gravity.nc"
DATA_SHA256 = "50f2fa53c5dc2c66dd3358b8e50024d21074fcc77c96191c549a10a37075bc7e"
FROZEN = Path("/opt/frozen-input")
REGION_DEG = (112, 154, -44, -8)
SMALL = (14053825.0, 14053825.0 + 300e3, -3451038.0, -3451038.0 + 300e3)
SPACING = 1800.0
WINDOW = 225e3
DAMPINGS = [10.0 ** k for k in range(-2, 5)]          # 7 shards, 1e-2 .. 1e4
DEPTHS_M = [1000.0, 2000.0, 3000.0, 5000.0, 8000.0, 15000.0]  # reduced from the paper's 1..15 km
PAPER = {"depthM": 3000.0, "damping": 100.0, "rms": 1.334394}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cmd_prepare_image_inputs(args):
    import urllib.request
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    target = out / DATA_NAME
    urllib.request.urlretrieve(DATA_URL, target)
    got = sha256(target)
    if got != DATA_SHA256:
        raise SystemExit(f"SHA-256 mismatch: {got}")
    print("Verified", DATA_NAME, target.stat().st_size, "bytes")


def make_estimator(damping, depth, **kw):
    import harmonica as hm
    return hm.EquivalentSourcesGB(damping=damping, depth=depth, block_size=SPACING,
                                  window_size=WINDOW, random_state=0, parallel=False, **kw)


def load_subset(path):
    import xarray as xr
    d = xr.load_dataset(path)
    co = (d.easting.values, d.northing.values, d.height.values)
    return d, co, d.disturbance.values


def cmd_stage(args):
    import boule as bl
    import pyproj
    import verde as vd
    import xarray as xr
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    src = Path(args.input) / DATA_NAME
    got = sha256(src)
    if got != DATA_SHA256:
        raise SystemExit("SHA-256 mismatch for input NetCDF")
    d = xr.load_dataset(src).gravity.to_dataset()
    n_raw = int(d.sizes["point"])
    dist = d.gravity - bl.WGS84.normal_gravity((d.longitude.values, d.latitude.values, d.height.values))
    d["disturbance"] = ("point", np.asarray(dist))
    inside = vd.inside((d.longitude.values, d.latitude.values, d.height.values), region=REGION_DEG)
    d = d.isel(point=inside)
    n_cont = int(d.sizes["point"])
    proj = pyproj.Proj(proj="merc", lat_ts=float(d.latitude.values.mean()))
    e, n = proj(d.longitude.values, d.latitude.values)
    d.coords["easting"] = ("point", e)
    d.coords["northing"] = ("point", n)
    small = d.isel(point=vd.inside((d.easting.values, d.northing.values), region=SMALL))
    n_small = int(small.sizes["point"])
    if n_small != 14934:
        raise SystemExit(f"Expected 14934 stations, got {n_small}")
    small.to_netcdf(out / "south_australia_subset.nc")
    manifest = {"inputSha256": got, "rawPoints": n_raw, "continentPoints": n_cont, "smallAreaPoints": n_small,
                "regionDeg": REGION_DEG, "smallRegionMercator": SMALL,
                "mercatorLatTs": float(d.latitude.values.mean()),
                "disturbanceMeanMGal": float(small.disturbance.mean()),
                "heightMaxM": float(small.height.max())}
    (out / "staged-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Staged", n_small, "stations")


def cmd_cv_shard(args):
    import verde as vd
    from sklearn.model_selection import KFold
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    damping = DAMPINGS[args.damping_index]
    _, co, y = load_subset(Path(args.input) / "south_australia_subset.nc")
    import shutil
    shutil.copy(Path(args.input) / "south_australia_subset.nc", out / "south_australia_subset.nc")
    cv = KFold(n_splits=6, shuffle=True, random_state=0)
    rows = []
    for depth in DEPTHS_M:
        t0 = time.time()
        scores = -vd.cross_val_score(make_estimator(damping, depth), co, y, cv=cv,
                                     scoring="neg_root_mean_squared_error")
        rows.append({"damping": damping, "depth_m": depth, "rms_mean": float(np.mean(scores)),
                     "rms_std": float(np.std(scores)), "fold_rms": [float(s) for s in scores],
                     "seconds": round(time.time() - t0, 2)})
        print(f"damping={damping:g} depth={depth:g} rms={rows[-1]['rms_mean']:.6f} ({rows[-1]['seconds']}s)")
    with open(out / f"cv_scores_damping_{args.damping_index}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["damping", "depth_m", "rms_mean_mgal", "rms_std_mgal", "fold_rms_mgal"])
        for r in rows:
            w.writerow([f"{r['damping']:g}", f"{r['depth_m']:g}", f"{r['rms_mean']:.10f}",
                        f"{r['rms_std']:.10f}", ";".join(f"{s:.10f}" for s in r["fold_rms"])])
    # runtime timings stay out of the deterministic score file
    (out / f"cv_timing_damping_{args.damping_index}.json").write_text(
        json.dumps({"damping": damping, "secondsPerDepth": {str(r["depth_m"]): r["seconds"] for r in rows}}, indent=2) + "\n")


def load_scores(directory):
    rows = []
    for i in range(len(DAMPINGS)):
        with open(Path(directory) / f"cv_scores_damping_{i}.csv") as f:
            for r in csv.DictReader(f):
                rows.append((float(r["damping"]), float(r["depth_m"]), float(r["rms_mean_mgal"]), float(r["rms_std_mgal"])))
    return rows


def cmd_fit_grid(args):
    import harmonica as hm
    import xarray as xr
    from harmonica._equivalent_sources.utils import predict_numba_parallel  # noqa: F401
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    indir = Path(args.input)
    scores = load_scores(indir)
    best = min(scores, key=lambda r: r[2])
    damping, depth, best_rms = best[0], best[1], best[2]
    d, co, y = load_subset(indir / "south_australia_subset.nc")

    class Recording(hm.EquivalentSourcesGB):
        """Gradient-boosted sources that also keep the data residue after each window."""
        def _gradient_boosting(self, coordinates, data, weights):
            super()._gradient_boosting(coordinates, data, weights)
            # Re-run the same windows in the same order, recording residues (cheap replay of the fit).
            point_windows, data_windows = self._create_windows(coordinates)
            res = data.copy()
            snaps = [res.copy()]
            coefs = np.zeros_like(self.coefs_)
            for pw, dw in zip(point_windows, data_windows):
                pts = tuple(p[pw] for p in self.points_)
                cc = tuple(c[dw] for c in coordinates)
                jac = self.jacobian(cc, pts)
                import verde.base as vdb
                chunk = vdb.least_squares(jac, res[dw], None, self.damping)
                pred = np.zeros_like(data)
                predict_numba_parallel(coordinates, pts, chunk, pred, self.greens_function)
                res = res - pred
                snaps.append(res.copy())
                coefs[pw] += chunk
            self.residue_snapshots_ = np.array(snaps)
            self.replay_coefs_max_abs_diff_ = float(np.max(np.abs(coefs - self.coefs_)))

    eql = Recording(damping=damping, depth=depth, block_size=SPACING, window_size=WINDOW,
                    random_state=0, parallel=False)
    t0 = time.time()
    eql.fit(co, y)
    fit_seconds = time.time() - t0
    errors = np.asarray(eql.rmse_per_iteration_)
    pred = eql.predict(co)
    resid = y - pred
    import verde as vd
    gcoords = vd.grid_coordinates(vd.get_region(co), spacing=SPACING, extra_coords=float(d.height.values.max()))
    grid = eql.grid(gcoords, data_names=["disturbance"])
    grid_vals = np.asarray(grid.disturbance.values)
    grid["disturbance"] = (grid.disturbance.dims, grid_vals.astype("float32"))
    grid.to_netcdf(out / "south_australia_grid.nc")
    np.savez_compressed(out / "boosting_residues.npz", snapshots=eql.residue_snapshots_.astype("float32"),
                        easting=co[0], northing=co[1], observed=y, predicted=pred)
    with open(out / "fitting_errors.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["window", "rms_mgal"])
        for i, e in enumerate(errors):
            w.writerow([i, f"{e:.10f}"])
    with open(out / "cv_scores_matrix.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["damping", "depth_m", "rms_mean_mgal", "rms_std_mgal"])
        for r in sorted(scores):
            w.writerow([f"{r[0]:g}", f"{r[1]:g}", f"{r[2]:.10f}", f"{r[3]:.10f}"])
    resid_rms = float(np.sqrt(np.mean(resid ** 2)))
    checks = {
        "stationsExactly14934": len(y) == 14934,
        "optimumDepthIn_2000_5000m": 2000.0 <= depth <= 5000.0,
        "optimumDampingIn_10_1000": 10.0 <= damping <= 1000.0,
        "bestCvRmsWithin_1.334_pm_0.15": abs(best_rms - PAPER["rms"]) <= 0.15,
        "windowRmsDecreasesFirstToLast": bool(errors[-1] < errors[1]),
        "finalStationResidualRmsBelow2": resid_rms < 2.0,
        "noNaNInfInGrid": bool(np.isfinite(grid_vals).all()),
        "noNaNInfInResiduals": bool(np.isfinite(resid).all()),
    }
    monotone = bool(np.all(np.diff(errors[1:]) <= 1e-9))
    report = {
        "checks": checks, "allPassed": all(checks.values()),
        "optimum": {"depthM": depth, "damping": damping, "cvRmsMGal": best_rms},
        "paperReference": PAPER,
        "cvRmsDifferenceFromPaperMGal": best_rms - PAPER["rms"],
        "gridPointsEvaluated": len(scores), "gridPointsInPaper": 105,
        "windows": int(len(errors) - 1), "windowRmsMonotoneDecreasing": monotone,
        "windowRms": [float(e) for e in errors],
        "stationResidualRmsMGal": resid_rms,
        "stationResidualMeanMGal": float(np.mean(resid)),
        "nSources": int(eql.points_[0].size),
        "gridShape": [int(s) for s in grid_vals.shape],
        "replayConsistency": eql.replay_coefs_max_abs_diff_,
    }
    (out / "validation_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("optimum", "stationResidualRmsMGal", "allPassed", "windows")}, indent=2))
    # fit time is runtime-dependent: keep it outside the deterministic files
    (out / "fit_timing.json").write_text(json.dumps({"fitSeconds": round(fit_seconds, 2)}) + "\n")


def cmd_gallery(args):
    import io
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import xarray as xr
    from PIL import Image
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    indir = Path(args.input)
    rep = json.loads((indir / "validation_report.json").read_text())
    with open(indir / "cv_scores_matrix.csv") as f:
        rows = [(float(r["damping"]), float(r["depth_m"]), float(r["rms_mean_mgal"]), float(r["rms_std_mgal"]))
                for r in csv.DictReader(f)]
    dampings = sorted({r[0] for r in rows})
    depths = sorted({r[1] for r in rows})
    mat = np.full((len(dampings), len(depths)), np.nan)
    for dmp, dep, m, _ in rows:
        mat[dampings.index(dmp), depths.index(dep)] = m
    z = np.load(indir / "boosting_residues.npz")
    grid = xr.load_dataset(indir / "south_australia_grid.nc")
    E, N, obs, pred = z["easting"] / 1e3, z["northing"] / 1e3, z["observed"], z["predicted"]
    resid = obs - pred
    # 1. CV heatmap
    fig, ax = plt.subplots(figsize=(8.5, 5.5), dpi=150)
    im = ax.imshow(np.minimum(mat, 6.0), origin="lower", aspect="auto", cmap="viridis_r")
    ax.set_xticks(range(len(depths)))
    ax.set_xticklabels([f"{d/1e3:g}" for d in depths])
    ax.set_yticks(range(len(dampings)))
    ax.set_yticklabels([f"1e{int(round(np.log10(d)))}" for d in dampings])
    for i in range(len(dampings)):
        for j in range(len(depths)):
            ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=7, color="white" if mat[i, j] > 3 else "black")
    o = rep["optimum"]
    ax.plot(depths.index(o["depthM"]), dampings.index(o["damping"]), "r*", ms=18, mfc="none", mew=2,
            label=f"Optimum: {o['depthM']/1e3:g} km, damping {o['damping']:g}, RMS {o['cvRmsMGal']:.3f} mGal")
    ax.set_xlabel("Relative source depth (km)")
    ax.set_ylabel("Damping")
    ax.set_title("6-fold spatial CV RMS (mGal; colour clipped at 6)", fontweight="bold")
    ax.legend(loc="upper center", fontsize=8, bbox_to_anchor=(0.5, -0.14))
    fig.colorbar(im, ax=ax, label="RMS (mGal)")
    fig.tight_layout()
    fig.savefig(out / "cv_rms_heatmap.png")
    plt.close(fig)
    # 2. Maps
    lim = float(np.quantile(np.abs(obs), 0.99))
    fig, axs = plt.subplots(1, 3, figsize=(18, 5.8), dpi=130)
    sc = axs[0].scatter(E, N, c=obs, s=3, cmap="RdBu_r", vmin=-lim, vmax=lim)
    axs[0].set_title("Observed gravity disturbance (14,934 stations)", fontweight="bold")
    g = grid.disturbance
    xs, ys = grid.easting.values / 1e3, grid.northing.values / 1e3
    im2 = axs[1].pcolormesh(xs, ys, g.values, cmap="RdBu_r", vmin=-lim, vmax=lim, shading="auto")
    axs[1].set_title("Upward-continued grid (1.8 km)", fontweight="bold")
    rl = float(np.quantile(np.abs(resid), 0.99))
    im3 = axs[2].scatter(E, N, c=resid, s=3, cmap="RdBu_r", vmin=-rl, vmax=rl)
    axs[2].set_title(f"Station residuals (RMS {rep['stationResidualRmsMGal']:.3f} mGal)", fontweight="bold")
    for a, im_ in zip(axs, (sc, im2, im3)):
        a.set_aspect("equal")
        a.set_xlabel("Easting (km)")
        fig.colorbar(im_, ax=a, shrink=0.8, label="mGal")
    axs[0].set_ylabel("Northing (km)")
    fig.tight_layout()
    fig.savefig(out / "gravity_maps.png")
    plt.close(fig)
    # 3. Convergence + residual histogram
    errs = np.array(rep["windowRms"])
    fig, axs = plt.subplots(1, 2, figsize=(12.5, 4.8), dpi=150)
    axs[0].plot(range(len(errs)), errs, "o-", color="#1d4ed8")
    axs[0].set_xlabel("Boosting window")
    axs[0].set_ylabel("Residual RMS (mGal)")
    axs[0].set_title("Gradient-boosting convergence", fontweight="bold")
    axs[0].grid(alpha=0.3)
    axs[1].hist(resid, bins=60, range=(-6, 6), color="#6b7280")
    axs[1].set_xlabel("Station residual (mGal)")
    axs[1].set_ylabel("Count")
    axs[1].set_title("Residual histogram", fontweight="bold")
    fig.tight_layout()
    fig.savefig(out / "boosting_convergence.png")
    plt.close(fig)
    # 4. GIF: residual map after each boosting window
    snaps = z["snapshots"]
    frames = []
    for k in range(snaps.shape[0]):
        f2, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 5), dpi=80, gridspec_kw={"width_ratios": [1.2, 1]})
        sc2 = a1.scatter(E, N, c=snaps[k], s=3, cmap="RdBu_r", vmin=-lim, vmax=lim)
        a1.set_aspect("equal")
        a1.set_title(f"Residue after {k} of {snaps.shape[0]-1} windows", fontweight="bold")
        a1.set_xlabel("Easting (km)")
        a1.set_ylabel("Northing (km)")
        f2.colorbar(sc2, ax=a1, shrink=0.8, label="mGal")
        a2.plot(range(k + 1), errs[:k + 1], "o-", color="#1d4ed8")
        a2.set_xlim(-0.3, len(errs) - 0.7)
        a2.set_ylim(0, float(errs.max()) * 1.05)
        a2.set_xlabel("Boosting window")
        a2.set_ylabel("Residual RMS (mGal)")
        a2.grid(alpha=0.3)
        a2.set_title(f"RMS = {errs[k]:.3f} mGal", fontweight="bold")
        f2.tight_layout()
        buf = io.BytesIO()
        f2.savefig(buf, format="png")
        plt.close(f2)
        buf.seek(0)
        frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE))
    frames[0].save(out / "boosting_convergence.gif", save_all=True, append_images=frames[1:],
                   duration=[900] * (len(frames) - 1) + [2500], loop=0, optimize=True)
    outputs = {p.name: {"sha256": sha256(p), "sizeBytes": p.stat().st_size}
               for p in sorted(indir.iterdir()) if p.is_file() and p.suffix in (".csv", ".json", ".nc", ".npz")}
    outputs.update({p.name: {"sha256": sha256(p), "sizeBytes": p.stat().st_size}
                    for p in sorted(out.iterdir()) if p.is_file() and p.name != "provenance.json"})
    import boule, harmonica, matplotlib as mpl, pandas, pyproj, scipy, sklearn, verde
    prov = {"workflow": "eql-gradient-boosted-south-australia",
            "issue": "UFFeScience/akoflow-community-explorer#802",
            "software": {"python": sys.version.split()[0], "harmonica": harmonica.__version__,
                         "verde": verde.__version__, "boule": boule.__version__, "xarray": xr.__version__,
                         "pyproj": pyproj.__version__, "scikit-learn": sklearn.__version__,
                         "numpy": np.__version__, "scipy": scipy.__version__, "matplotlib": mpl.__version__},
            "data": {"file": DATA_NAME, "sha256": DATA_SHA256, "url": DATA_URL},
            "outputs": outputs}
    (out / "provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    print("Gallery done")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("prepare-image-inputs"); a.add_argument("--output", required=True)
    for name in ("stage", "fit-grid", "gallery"):
        s = sub.add_parser(name); s.add_argument("--input", required=True); s.add_argument("--output", required=True)
    s = sub.add_parser("cv-shard"); s.add_argument("--input", required=True); s.add_argument("--output", required=True)
    s.add_argument("--damping-index", type=int, required=True, choices=range(7))
    args = p.parse_args()
    {"prepare-image-inputs": cmd_prepare_image_inputs, "stage": cmd_stage, "cv-shard": cmd_cv_shard,
     "fit-grid": cmd_fit_grid, "gallery": cmd_gallery}[args.command](args)


if __name__ == "__main__":
    main()
