#!/usr/bin/env python3
"""Kepler-10b transit recovery across independent observing windows (Issue #801).

Reproduces a bounded observational slice of Batalha et al. (2011), ApJ 729(1), 27,
using real NASA Kepler long-cadence PDCSAP FITS data from MAST (KIC 11904151,
quarters Q2-Q5) and Lightkurve v2.5.1 Box Least Squares (BLS) periodograms.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

import astropy
import lightkurve as lk
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.io import fits
from PIL import Image

MAST_BASE_URL = (
    "https://archive.stsci.edu/missions/kepler/lightcurves/0119/011904151"
)
TARGET_KIC = 11904151

FITS_SPECS = [
    {
        "quarter": 2,
        "stamp": "2009259160929",
        "filename": "kplr011904151-2009259160929_llc.fits",
        "sha256": "1c944c1735a13739a7e3098bbd02ce021e6c3a529257f6c0c79252208a865ea1",
        "branch": "q2q3",
    },
    {
        "quarter": 3,
        "stamp": "2009350155506",
        "filename": "kplr011904151-2009350155506_llc.fits",
        "sha256": "445b4e6b14416019f69948993900c67860227828482ddf8a68b14f6f420154e6",
        "branch": "q2q3",
    },
    {
        "quarter": 4,
        "stamp": "2010009091648",
        "filename": "kplr011904151-2010009091648_llc.fits",
        "sha256": "c7fd79673b6159e3c8fb1d6a6426ca36fd21e638356dc85282232bd99812a773",
        "branch": "q4q5",
    },
    {
        "quarter": 5,
        "stamp": "2010174085026",
        "filename": "kplr011904151-2010174085026_llc.fits",
        "sha256": "c9c5ab283f94c08942ee80f685337c99879ed7f0933da3bb449539dcfc30d8e5",
        "branch": "q4q5",
    },
]

# Fixed search grid from Issue #801 (no literature period/epoch passed to search).
BLS_PERIOD_MIN = 0.55
BLS_PERIOD_MAX = 1.45
BLS_PERIOD_STEP = 0.0001
BLS_DURATIONS = [0.045, 0.060, 0.075, 0.090]
FLATTEN_WINDOW = 101
FLATTEN_POLYORDER = 2

# Reference values from Batalha et al. (2011) used ONLY during cross-predict validation.
PAPER_PERIOD_DAYS = 0.837495
PAPER_DEPTH_PPM = 152.0
PAPER_DURATION_HOURS = 1.81

# Acceptance criteria fixed before implementation.
PERIOD_TOLERANCE_DAYS = 0.001
DEPTH_MIN_PPM = 50.0
DEPTH_MAX_PPM = 300.0
MIN_IN_TRANSIT_CADENCES = 30
MIN_BASELINE_CADENCES = 30


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_fits_file(path: Path, spec: dict[str, Any]) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing FITS file: {path}")
    actual_sha = sha256_file(path)
    if actual_sha != spec["sha256"]:
        raise ValueError(
            f"SHA-256 mismatch for {path.name}: expected {spec['sha256']}, got {actual_sha}"
        )
    with fits.open(path) as hdul:
        hdr0 = hdul[0].header
        hdr1 = hdul[1].header
        keplerid = int(hdr0.get("KEPLERID", -1))
        quarter = int(hdr0.get("QUARTER", -1))
        bjdrefi = float(hdr1.get("BJDREFI", 0.0))
        bjdreff = float(hdr1.get("BJDREFF", 0.0))
        nrows = len(hdul[1].data)
    if keplerid != TARGET_KIC:
        raise ValueError(
            f"Target mismatch for {path.name}: expected KIC {TARGET_KIC}, got {keplerid}"
        )
    if quarter != spec["quarter"]:
        raise ValueError(
            f"Quarter mismatch for {path.name}: expected Q{spec['quarter']}, got Q{quarter}"
        )
    return {
        "quarter": quarter,
        "branch": spec["branch"],
        "filename": spec["filename"],
        "url": f"{MAST_BASE_URL}/{spec['filename']}",
        "sha256": actual_sha,
        "sizeBytes": path.stat().st_size,
        "keplerid": keplerid,
        "bjdrefi": bjdrefi,
        "bjdreff": bjdreff,
        "rawCadences": nrows,
    }


def cmd_prepare_image_inputs(args: argparse.Namespace) -> None:
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for spec in FITS_SPECS:
        dest = out_dir / spec["filename"]
        url = f"{MAST_BASE_URL}/{spec['filename']}"
        if not dest.exists():
            req = urllib.request.Request(
                url, headers={"User-Agent": "Akoflow-Kepler10b-Workflow/1.0"}
            )
            with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as f:
                f.write(resp.read())
        records.append(verify_fits_file(dest, spec))
    provenance = {
        "target": f"KIC {TARGET_KIC} (Kepler-10)",
        "source": MAST_BASE_URL,
        "license": "NASA/MAST public-data policy (CC0 for NASA mission data; cite Kepler and MAST)",
        "files": records,
    }
    (out_dir / "input-provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Prepared and verified {len(records)} MAST FITS files in {out_dir}")


def cmd_stage(args: argparse.Namespace) -> None:
    in_dir = Path(args.input)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for spec in FITS_SPECS:
        records.append(verify_fits_file(in_dir / spec["filename"], spec))
    manifest = {
        "workflow": "kepler-10b-transit-recovery",
        "target": f"KIC {TARGET_KIC}",
        "quarters": [r["quarter"] for r in records],
        "files": records,
    }
    (out_dir / "staged-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Staged and verified {len(records)} MAST FITS files.")


def load_clean_quarter(path: Path, quarter: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    with fits.open(path) as hdul:
        hdr1 = hdul[1].header
        bjdref = float(hdr1["BJDREFI"]) + float(hdr1["BJDREFF"])
        data = hdul[1].data
        time_bkjd = np.asarray(data["TIME"], dtype=np.float64)
        flux = np.asarray(data["PDCSAP_FLUX"], dtype=np.float64)
        flux_err = np.asarray(data["PDCSAP_FLUX_ERR"], dtype=np.float64)
        quality = np.asarray(data["SAP_QUALITY"], dtype=np.int64)

    mask = (
        np.isfinite(time_bkjd)
        & np.isfinite(flux)
        & np.isfinite(flux_err)
        & (flux_err > 0.0)
        & (quality == 0)
    )
    time_bjd = time_bkjd[mask] + bjdref
    flux = flux[mask]
    flux_err = flux_err[mask]

    # Sort chronologically and normalize per quarter.
    order = np.argsort(time_bjd)
    time_bjd = time_bjd[order]
    flux = flux[order]
    flux_err = flux_err[order]

    med = float(np.median(flux))
    if not np.isfinite(med) or med <= 0.0:
        raise ValueError(f"Invalid median PDCSAP_FLUX for Q{quarter}: {med}")
    flux_norm = flux / med
    flux_err_norm = flux_err / med

    lc = lk.LightCurve(time=time_bjd, flux=flux_norm, flux_err=flux_err_norm)
    flat = lc.flatten(window_length=FLATTEN_WINDOW, polyorder=FLATTEN_POLYORDER)
    flat_time = np.asarray(flat.time.value, dtype=np.float64)
    flat_flux = np.asarray(flat.flux.value, dtype=np.float64)
    flat_err = np.asarray(flat.flux_err.value, dtype=np.float64)

    finite = np.isfinite(flat_time) & np.isfinite(flat_flux) & np.isfinite(flat_err) & (flat_err > 0.0)
    q_arr = np.full(int(np.sum(finite)), quarter, dtype=np.int64)
    return flat_time[finite], flat_flux[finite], flat_err[finite], q_arr


def cmd_search(args: argparse.Namespace) -> None:
    branch = args.branch
    if branch not in ("q2q3", "q4q5"):
        raise ValueError(f"Unsupported branch: {branch}")
    in_dir = Path(args.input)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Confirm stage manifest exists in workspace if present, and verify assigned FITS only.
    branch_specs = [s for s in FITS_SPECS if s["branch"] == branch]
    times, fluxes, errs, quarters = [], [], [], []
    per_quarter_counts = {}
    for spec in branch_specs:
        fpath = in_dir / spec["filename"]
        verify_fits_file(fpath, spec)
        t, fl, fe, q = load_clean_quarter(fpath, spec["quarter"])
        times.append(t)
        fluxes.append(fl)
        errs.append(fe)
        quarters.append(q)
        per_quarter_counts[f"Q{spec['quarter']}"] = int(len(t))

    time_bjd = np.concatenate(times)
    flux = np.concatenate(fluxes)
    flux_err = np.concatenate(errs)
    quarter_col = np.concatenate(quarters)

    order = np.argsort(time_bjd)
    time_bjd = time_bjd[order]
    flux = flux[order]
    flux_err = flux_err[order]
    quarter_col = quarter_col[order]

    lc = lk.LightCurve(time=time_bjd, flux=flux, flux_err=flux_err)
    period_grid = np.round(
        np.arange(BLS_PERIOD_MIN, BLS_PERIOD_MAX + 1e-9, BLS_PERIOD_STEP), 6
    )
    pg = lc.to_periodogram(
        method="bls",
        period=period_grid,
        duration=BLS_DURATIONS,
    )

    p_days = float(pg.period_at_max_power.value)
    t0_bjd = float(pg.transit_time_at_max_power.value)
    dur_days = float(pg.duration_at_max_power.value)
    depth_ppm = float(pg.depth_at_max_power.value) * 1e6
    max_power = float(pg.max_power.value)

    # Write clean time series CSV.
    clean_path = out_dir / f"search_{branch}_clean.csv"
    with clean_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time_bjd_tdb", "flux", "flux_err", "quarter"])
        for t, fl, fe, q in zip(time_bjd, flux, flux_err, quarter_col):
            w.writerow([f"{t:.9f}", f"{fl:.10f}", f"{fe:.10f}", int(q)])

    # Write periodogram CSV.
    pg_path = out_dir / f"search_{branch}_periodogram.csv"
    pg_periods = np.asarray(pg.period.value, dtype=np.float64)
    pg_powers = np.asarray(pg.power.value, dtype=np.float64)
    with pg_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["period_days", "bls_power"])
        for p, pw in zip(pg_periods, pg_powers):
            w.writerow([f"{p:.6f}", f"{pw:.10f}"])

    summary = {
        "branch": branch,
        "quarters": [s["quarter"] for s in branch_specs],
        "filenames": [s["filename"] for s in branch_specs],
        "perQuarterCadences": per_quarter_counts,
        "totalCadences": int(len(time_bjd)),
        "timeStartBjdTdb": float(time_bjd[0]),
        "timeEndBjdTdb": float(time_bjd[-1]),
        "timeSpanDays": float(time_bjd[-1] - time_bjd[0]),
        "flattenWindowCadences": FLATTEN_WINDOW,
        "flattenPolyorder": FLATTEN_POLYORDER,
        "blsGrid": {
            "periodMinDays": BLS_PERIOD_MIN,
            "periodMaxDays": BLS_PERIOD_MAX,
            "periodStepDays": BLS_PERIOD_STEP,
            "durationsDays": BLS_DURATIONS,
            "gridPoints": int(len(period_grid)),
        },
        "best": {
            "periodDays": p_days,
            "transitTimeBjdTdb": t0_bjd,
            "durationDays": dur_days,
            "durationHours": dur_days * 24.0,
            "blsDepthPpm": depth_ppm,
            "maxPower": max_power,
        },
    }
    (out_dir / f"search_{branch}_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"[{branch}] Best BLS period={p_days:.6f} d, t0={t0_bjd:.6f} BJD_TDB, "
        f"dur={dur_days*24:.2f} h, depth={depth_ppm:.1f} ppm, N={len(time_bjd)}"
    )


def load_clean_csv(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    times, fluxes, errs, quarters = [], [], [], []
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            times.append(float(row["time_bjd_tdb"]))
            fluxes.append(float(row["flux"]))
            errs.append(float(row["flux_err"]))
            quarters.append(int(row["quarter"]))
    return (
        np.asarray(times, dtype=np.float64),
        np.asarray(fluxes, dtype=np.float64),
        np.asarray(errs, dtype=np.float64),
        np.asarray(quarters, dtype=np.int64),
    )


def evaluate_heldout_fold(
    time_bjd: np.ndarray,
    flux: np.ndarray,
    period_days: float,
    t0_bjd: float,
    duration_days: float,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    dt = ((time_bjd - t0_bjd + 0.5 * period_days) % period_days) - 0.5 * period_days
    in_mask = np.abs(dt) <= 0.5 * duration_days
    base_mask = (np.abs(dt) >= 1.5 * duration_days) & (np.abs(dt) <= 3.0 * duration_days)

    n_in = int(np.sum(in_mask))
    n_base = int(np.sum(base_mask))
    if n_in == 0 or n_base == 0:
        raise ValueError(f"Empty transit/baseline bin: n_in={n_in}, n_base={n_base}")

    med_in = float(np.median(flux[in_mask]))
    med_base = float(np.median(flux[base_mask]))
    depth_ppm = (med_base - med_in) * 1e6

    # Phase-binned profile around transit center (-3.5*dur to +3.5*dur).
    half_win = 3.5 * duration_days
    edges = np.linspace(-half_win, half_win, 29)
    bins = []
    for i in range(len(edges) - 1):
        lo, hi = float(edges[i]), float(edges[i + 1])
        m = (dt >= lo) & (dt < hi)
        cnt = int(np.sum(m))
        if cnt > 0:
            med_bin = float(np.median(flux[m]))
            rel_ppm = (med_bin - med_base) * 1e6
            mad = float(np.median(np.abs(flux[m] - med_bin)))
            se_ppm = (1.4826 * mad / np.sqrt(cnt)) * 1e6
        else:
            rel_ppm = float("nan")
            se_ppm = float("nan")
        bins.append(
            {
                "phase_hours_center": 0.5 * (lo + hi) * 24.0,
                "phase_days_center": 0.5 * (lo + hi),
                "flux_rel_ppm": rel_ppm,
                "stderr_ppm": se_ppm,
                "cadence_count": cnt,
            }
        )

    metrics = {
        "nInTransit": n_in,
        "nLocalBaseline": n_base,
        "nTotalHeldout": int(len(time_bjd)),
        "medianInTransitFlux": med_in,
        "medianBaselineFlux": med_base,
        "heldoutDepthPpm": depth_ppm,
    }
    return metrics, bins


def cmd_cross_predict(args: argparse.Namespace) -> None:
    in_dir = Path(args.input)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    s_a = json.loads((in_dir / "search_q2q3_summary.json").read_text(encoding="utf-8"))
    s_b = json.loads((in_dir / "search_q4q5_summary.json").read_text(encoding="utf-8"))

    t_a, f_a, _, q_a = load_clean_csv(in_dir / "search_q2q3_clean.csv")
    t_b, f_b, _, q_b = load_clean_csv(in_dir / "search_q4q5_clean.csv")

    disjoint_quarters = set(int(x) for x in np.unique(q_a)).isdisjoint(
        set(int(x) for x in np.unique(q_b))
    )
    disjoint_time = float(np.max(t_a)) < float(np.min(t_b))

    # Cross-predict without refitting.
    fold_b_from_a, bins_b_from_a = evaluate_heldout_fold(
        t_b,
        f_b,
        s_a["best"]["periodDays"],
        s_a["best"]["transitTimeBjdTdb"],
        s_a["best"]["durationDays"],
    )
    fold_a_from_b, bins_a_from_b = evaluate_heldout_fold(
        t_a,
        f_a,
        s_b["best"]["periodDays"],
        s_b["best"]["transitTimeBjdTdb"],
        s_b["best"]["durationDays"],
    )

    for fname, bins in [
        ("heldout_phase_bins_q4q5_from_q2q3.csv", bins_b_from_a),
        ("heldout_phase_bins_q2q3_from_q4q5.csv", bins_a_from_b),
    ]:
        with (out_dir / fname).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(
                f,
                fieldnames=[
                    "phase_hours_center",
                    "phase_days_center",
                    "flux_rel_ppm",
                    "stderr_ppm",
                    "cadence_count",
                ],
            )
            w.writeheader()
            w.writerows(bins)

    err_a = abs(s_a["best"]["periodDays"] - PAPER_PERIOD_DAYS)
    err_b = abs(s_b["best"]["periodDays"] - PAPER_PERIOD_DAYS)

    checks = {
        "disjointQuarters": bool(disjoint_quarters),
        "disjointTimeWindows": bool(disjoint_time),
        "q2q3PeriodWithinTolerance": bool(err_a <= PERIOD_TOLERANCE_DAYS),
        "q4q5PeriodWithinTolerance": bool(err_b <= PERIOD_TOLERANCE_DAYS),
        "q4q5HeldoutDepthInRange": bool(
            DEPTH_MIN_PPM <= fold_b_from_a["heldoutDepthPpm"] <= DEPTH_MAX_PPM
        ),
        "q2q3HeldoutDepthInRange": bool(
            DEPTH_MIN_PPM <= fold_a_from_b["heldoutDepthPpm"] <= DEPTH_MAX_PPM
        ),
        "q4q5HeldoutCountsSufficient": bool(
            fold_b_from_a["nInTransit"] >= MIN_IN_TRANSIT_CADENCES
            and fold_b_from_a["nLocalBaseline"] >= MIN_BASELINE_CADENCES
        ),
        "q2q3HeldoutCountsSufficient": bool(
            fold_a_from_b["nInTransit"] >= MIN_IN_TRANSIT_CADENCES
            and fold_a_from_b["nLocalBaseline"] >= MIN_BASELINE_CADENCES
        ),
    }
    passed = all(checks.values())

    metrics = {
        "paperReference": {
            "citation": "Batalha et al. (2011), ApJ 729(1), 27",
            "periodDays": PAPER_PERIOD_DAYS,
            "depthPpm": PAPER_DEPTH_PPM,
            "durationHours": PAPER_DURATION_HOURS,
        },
        "branches": {
            "q2q3": {
                **s_a["best"],
                "periodErrorVsPaperDays": err_a,
                "cadences": s_a["totalCadences"],
                "quarters": s_a["quarters"],
            },
            "q4q5": {
                **s_b["best"],
                "periodErrorVsPaperDays": err_b,
                "cadences": s_b["totalCadences"],
                "quarters": s_b["quarters"],
            },
        },
        "crossPrediction": {
            "q4q5_folded_at_q2q3_ephemeris": fold_b_from_a,
            "q2q3_folded_at_q4q5_ephemeris": fold_a_from_b,
        },
        "disjointness": {
            "disjointQuarters": disjoint_quarters,
            "disjointTimeWindows": disjoint_time,
            "q2q3EndBjdTdb": float(np.max(t_a)),
            "q4q5StartBjdTdb": float(np.min(t_b)),
            "gapDays": float(np.min(t_b) - np.max(t_a)),
        },
        "checks": checks,
        "status": "passed" if passed else "failed",
    }

    (out_dir / "cross_prediction_metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf-8"
    )
    validation = {
        "workflow": "kepler-10b-transit-recovery",
        "status": "passed" if passed else "failed",
        "checks": checks,
        "tolerances": {
            "periodToleranceDays": PERIOD_TOLERANCE_DAYS,
            "depthRangePpm": [DEPTH_MIN_PPM, DEPTH_MAX_PPM],
            "minInTransitCadences": MIN_IN_TRANSIT_CADENCES,
            "minBaselineCadences": MIN_BASELINE_CADENCES,
        },
    }
    (out_dir / "validation.json").write_text(
        json.dumps(validation, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(metrics, indent=2))
    if not passed:
        raise SystemExit("Cross-prediction validation failed! See validation.json.")


def load_periodogram_csv(path: Path) -> tuple[np.ndarray, np.ndarray]:
    periods, powers = [], []
    with path.open("r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            periods.append(float(row["period_days"]))
            powers.append(float(row["bls_power"]))
    return np.asarray(periods, dtype=np.float64), np.asarray(powers, dtype=np.float64)


def load_bins_csv(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    ph, fl, se, cnt = [], [], [], []
    with path.open("r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            ph.append(float(row["phase_hours_center"]))
            fl.append(float(row["flux_rel_ppm"]))
            se.append(float(row["stderr_ppm"]))
            cnt.append(int(row["cadence_count"]))
    return (
        np.asarray(ph, dtype=np.float64),
        np.asarray(fl, dtype=np.float64),
        np.asarray(se, dtype=np.float64),
        np.asarray(cnt, dtype=np.int64),
    )


def cmd_gallery(args: argparse.Namespace) -> None:
    in_dir = Path(args.input)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    metrics = json.loads(
        (in_dir / "cross_prediction_metrics.json").read_text(encoding="utf-8")
    )
    p_a, pw_a = load_periodogram_csv(in_dir / "search_q2q3_periodogram.csv")
    p_b, pw_b = load_periodogram_csv(in_dir / "search_q4q5_periodogram.csv")
    ph_ba, fl_ba, se_ba, _ = load_bins_csv(
        in_dir / "heldout_phase_bins_q4q5_from_q2q3.csv"
    )
    ph_ab, fl_ab, se_ab, _ = load_bins_csv(
        in_dir / "heldout_phase_bins_q2q3_from_q4q5.csv"
    )

    # 1. Scientific 2x2 result figure PNG.
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.2), dpi=150)
    fig.patch.set_facecolor("#ffffff")

    for ax, periods, powers, label, bkey, color in [
        (axes[0, 0], p_a, pw_a, "Branch A: Q2–Q3 BLS Periodogram", "q2q3", "#1d4ed8"),
        (axes[0, 1], p_b, pw_b, "Branch B: Q4–Q5 BLS Periodogram", "q4q5", "#047857"),
    ]:
        b = metrics["branches"][bkey]
        ax.plot(periods, powers, color=color, lw=0.8, alpha=0.9)
        ax.axvline(
            b["periodDays"],
            color="#dc2626",
            ls="--",
            lw=1.3,
            label=f"Recovered P = {b['periodDays']:.6f} d",
        )
        ax.axvline(
            PAPER_PERIOD_DAYS,
            color="#111827",
            ls=":",
            lw=1.1,
            label=f"Batalha+2011 = {PAPER_PERIOD_DAYS:.6f} d",
        )
        ax.set_title(label, fontsize=11, fontweight="bold")
        ax.set_xlabel("Trial period (days)")
        ax.set_ylabel("BLS power")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8.5, loc="upper right")

    for ax, ph, fl, se, title, ckey, dur_key, color in [
        (
            axes[1, 0],
            ph_ba,
            fl_ba,
            se_ba,
            "Held-out Q4–Q5 folded at Q2–Q3 ephemeris (no refit)",
            "q4q5_folded_at_q2q3_ephemeris",
            "q2q3",
            "#1d4ed8",
        ),
        (
            axes[1, 1],
            ph_ab,
            fl_ab,
            se_ab,
            "Held-out Q2–Q3 folded at Q4–Q5 ephemeris (no refit)",
            "q2q3_folded_at_q4q5_ephemeris",
            "q4q5",
            "#047857",
        ),
    ]:
        cp = metrics["crossPrediction"][ckey]
        dur_h = metrics["branches"][dur_key]["durationHours"]
        ax.axvspan(-0.5 * dur_h, 0.5 * dur_h, color="#fee2e2", alpha=0.55, label="In-transit (±0.5 dur)")
        ax.axvspan(-3.0 * dur_h, -1.5 * dur_h, color="#e5e7eb", alpha=0.45, label="Local baseline (1.5–3 dur)")
        ax.axvspan(1.5 * dur_h, 3.0 * dur_h, color="#e5e7eb", alpha=0.45)
        ax.axhline(0.0, color="#6b7280", ls="--", lw=0.9)
        ax.errorbar(
            ph,
            fl,
            yerr=se,
            fmt="o-",
            color=color,
            ms=4.5,
            lw=1.2,
            capsize=2.5,
            label=f"Depth = {cp['heldoutDepthPpm']:.1f} ppm (N_in={cp['nInTransit']}, N_base={cp['nLocalBaseline']})",
        )
        ax.set_title(title, fontsize=10.5, fontweight="bold")
        ax.set_xlabel("Phase time from mid-transit (hours)")
        ax.set_ylabel("Relative flux (ppm)")
        ax.set_ylim(-320, 140)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8.0, loc="lower left")

    fig.suptitle(
        "Kepler-10b (KIC 11904151) — Independent Q2–Q3 vs Q4–Q5 BLS Recovery & Cross-Prediction",
        fontsize=13,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    png_path = out_dir / "kepler10b-result.png"
    fig.savefig(png_path, dpi=150)
    plt.close(fig)

    # 2. Cumulative held-out transit animation GIF (12 consecutive windows).
    t_a, f_a, _, _ = load_clean_csv(in_dir / "search_q2q3_clean.csv")
    t_b, f_b, _, _ = load_clean_csv(in_dir / "search_q4q5_clean.csv")
    b_a = metrics["branches"]["q2q3"]
    b_b = metrics["branches"]["q4q5"]

    # 1b. Light-curve and full phase-fold figures built from the cleaned series.
    def _fold_hours(t, period, t0):
        return (((t - t0 + 0.5 * period) % period) - 0.5 * period) * 24.0

    def _bin_median(x, y, edges):
        idx = np.digitize(x, edges)
        cx, cy = [], []
        for k in range(1, len(edges)):
            m = idx == k
            if m.sum() >= 5:
                cx.append(0.5 * (edges[k - 1] + edges[k]))
                cy.append(float(np.median(y[m])))
        return np.asarray(cx), np.asarray(cy)

    fig_lc, axs = plt.subplots(2, 1, figsize=(12.5, 7.0), dpi=150)
    for ax, t, f, b, label, color in [
        (axs[0], t_a, f_a, b_a, "Q2–Q3 (branch A)", "#1d4ed8"),
        (axs[1], t_b, f_b, b_b, "Q4–Q5 (branch B)", "#047857"),
    ]:
        ppm = (f - 1.0) * 1e6
        ax.plot(t, ppm, ".", ms=1.4, color="#9ca3af", alpha=0.6, label="Flattened PDCSAP cadences (30 min)")
        edges = np.arange(t.min(), t.max() + 0.5, 0.5)
        bx, by = _bin_median(t, ppm, edges)
        gaps = np.where(np.diff(bx) > 1.0)[0] + 1
        bx = np.insert(bx, gaps, np.nan)
        by = np.insert(by, gaps, np.nan)
        ax.plot(bx, by, "-", lw=0.9, color=color, label="12 h binned median")
        n0 = int(np.ceil((t.min() - b["transitTimeBjdTdb"]) / b["periodDays"]))
        n1 = int(np.floor((t.max() - b["transitTimeBjdTdb"]) / b["periodDays"]))
        marks = b["transitTimeBjdTdb"] + b["periodDays"] * np.arange(n0, n1 + 1)
        ax.vlines(marks, -450, -380, color="#dc2626", lw=0.6, label=f"Predicted transits (P = {b['periodDays']:.6f} d)")
        ax.set_ylim(-480, 480)
        ax.set_title(f"Kepler-10 (KIC 11904151) light curve, {label}", fontsize=11, fontweight="bold")
        ax.set_xlabel("Time (BJD_TDB, days)")
        ax.set_ylabel("Relative flux (ppm)")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8, loc="upper right", markerscale=4)
    fig_lc.suptitle("Cleaned Kepler photometry used by each independent search", fontsize=13, fontweight="bold")
    fig_lc.tight_layout(rect=(0, 0, 1, 0.96))
    fig_lc.savefig(out_dir / "kepler10b-light-curve.png", dpi=150)
    plt.close(fig_lc)

    fig_pf, axs = plt.subplots(1, 2, figsize=(12.5, 5.2), dpi=150)
    for t, f, b, label, color in [
        (t_a, f_a, b_a, "Q2–Q3 data at its own ephemeris", "#1d4ed8"),
        (t_b, f_b, b_b, "Q4–Q5 data at its own ephemeris", "#047857"),
    ]:
        ppm = (f - 1.0) * 1e6
        ph = _fold_hours(t, b["periodDays"], b["transitTimeBjdTdb"])
        half = 0.5 * b["periodDays"] * 24.0
        for ax, lim, step in [(axs[0], half, 0.5), (axs[1], 6.0, 0.25)]:
            m = np.abs(ph) <= lim
            if ax is axs[1]:
                ax.plot(ph[m], ppm[m], ".", ms=1.6, color=color, alpha=0.12)
            bx, by = _bin_median(ph[m], ppm[m], np.arange(-lim, lim + step, step))
            ax.plot(bx, by, "o-", ms=3.2, lw=1.0, color=color, label=label)
    axs[0].set_title("Full orbital phase (all cadences, 30-min bins)", fontsize=11, fontweight="bold")
    axs[1].set_title("Zoom on transit (±6 h)", fontsize=11, fontweight="bold")
    axs[1].set_ylim(-400, 250)
    axs[0].set_ylim(-300, 150)
    for ax in axs:
        ax.axhline(0.0, color="#6b7280", ls="--", lw=0.9)
        ax.set_xlabel("Phase time from mid-transit (hours)")
        ax.set_ylabel("Relative flux (ppm)")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8.5, loc="lower right")
    fig_pf.suptitle("Kepler-10b phase-folded transit from each independent search", fontsize=13, fontweight="bold")
    fig_pf.tight_layout(rect=(0, 0, 1, 0.95))
    fig_pf.savefig(out_dir / "kepler10b-phase-fold.png", dpi=150)
    plt.close(fig_pf)

    n_frames = 12
    frames: list[Image.Image] = []
    for k in range(1, n_frames + 1):
        frac = k / n_frames
        end_b = t_b[0] + frac * (t_b[-1] - t_b[0])
        end_a = t_a[0] + frac * (t_a[-1] - t_a[0])
        mb = t_b <= end_b
        ma = t_a <= end_a

        m_ba, bins_ba = evaluate_heldout_fold(
            t_b[mb], f_b[mb], b_a["periodDays"], b_a["transitTimeBjdTdb"], b_a["durationDays"]
        )
        m_ab, bins_ab = evaluate_heldout_fold(
            t_a[ma], f_a[ma], b_b["periodDays"], b_b["transitTimeBjdTdb"], b_b["durationDays"]
        )

        f2, ax2 = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=110)
        f2.patch.set_facecolor("#ffffff")
        for ax, bins, met, elapsed, dur_h, title, col in [
            (
                ax2[0],
                bins_ba,
                m_ba,
                float(t_b[mb][-1] - t_b[0]),
                b_a["durationHours"],
                "Held-out Q4–Q5 @ fixed Q2–Q3 ephemeris",
                "#1d4ed8",
            ),
            (
                ax2[1],
                bins_ab,
                m_ab,
                float(t_a[ma][-1] - t_a[0]),
                b_b["durationHours"],
                "Held-out Q2–Q3 @ fixed Q4–Q5 ephemeris",
                "#047857",
            ),
        ]:
            xs = [r["phase_hours_center"] for r in bins]
            ys = [r["flux_rel_ppm"] for r in bins]
            es = [r["stderr_ppm"] for r in bins]
            ax.axvspan(-0.5 * dur_h, 0.5 * dur_h, color="#fee2e2", alpha=0.55)
            ax.axhline(0.0, color="#6b7280", ls="--", lw=0.9)
            ax.axhline(-PAPER_DEPTH_PPM, color="#dc2626", ls=":", lw=1.0, label=f"Paper ~{PAPER_DEPTH_PPM:.0f} ppm")
            ax.errorbar(xs, ys, yerr=es, fmt="o-", color=col, ms=4, lw=1.2, capsize=2)
            ax.set_title(title, fontsize=10, fontweight="bold")
            ax.set_xlabel("Phase time from mid-transit (hours)")
            ax.set_ylabel("Relative flux (ppm)")
            ax.set_ylim(-340, 160)
            ax.grid(alpha=0.25)
            ax.text(
                0.03,
                0.06,
                f"Window {k}/{n_frames} | Elapsed: {elapsed:.1f} d\n"
                f"Cadences: {met['nTotalHeldout']} (in={met['nInTransit']}, base={met['nLocalBaseline']})\n"
                f"Measured depth: {met['heldoutDepthPpm']:.1f} ppm",
                transform=ax.transAxes,
                fontsize=8.5,
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#f9fafb", edgecolor="#d1d5db"),
            )
            ax.legend(fontsize=8, loc="upper right")

        f2.suptitle(
            f"Kepler-10b Cumulative Held-Out Transit Emergence (Fixed Ephemeris) — Step {k}/{n_frames}",
            fontsize=11.5,
            fontweight="bold",
        )
        f2.tight_layout(rect=[0, 0, 1, 0.93])
        buf = io.BytesIO()
        f2.savefig(buf, format="png", dpi=110)
        plt.close(f2)
        buf.seek(0)
        frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE))

    gif_path = out_dir / "kepler10b-cumulative-transit.gif"
    durations_ms = [650] * (n_frames - 1) + [1800]
    frames[0].save(
        gif_path,
        save_all=True,
        append_images=frames[1:],
        duration=durations_ms,
        loop=0,
        optimize=True,
    )

    # 3. Provenance & artifact checksums JSON.
    artifact_hashes = {}
    for p in sorted(out_dir.iterdir()):
        if p.is_file() and p.name != "provenance.json":
            artifact_hashes[p.name] = {
                "sha256": sha256_file(p),
                "sizeBytes": p.stat().st_size,
            }

    provenance = {
        "workflow": "kepler-10b-transit-recovery",
        "issue": "UFFeScience/akoflow-community-explorer#801",
        "software": {
            "python": sys.version.split()[0],
            "lightkurve": lk.__version__,
            "astropy": astropy.__version__,
            "numpy": np.__version__,
            "matplotlib": matplotlib.__version__,
        },
        "units": {
            "time": "BJD_TDB (days, including FITS BJDREFI + BJDREFF)",
            "period": "days",
            "duration": "days (and hours in plots)",
            "depth": "ppm (parts per million)",
        },
        "inputs": FITS_SPECS,
        "outputs": artifact_hashes,
    }
    (out_dir / "provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Generated {png_path.name}, kepler10b-light-curve.png, kepler10b-phase-fold.png, {gif_path.name} ({n_frames} frames), and provenance.json")


def main() -> None:
    parser = argparse.ArgumentParser(description="Kepler-10b transit recovery workflow")
    sub = parser.add_subparsers(dest="command", required=True)

    p_prep = sub.add_parser("prepare-image-inputs")
    p_prep.add_argument("--output", required=True)
    p_prep.set_defaults(func=cmd_prepare_image_inputs)

    p_stage = sub.add_parser("stage")
    p_stage.add_argument("--input", default="/opt/frozen-input")
    p_stage.add_argument("--output", required=True)
    p_stage.set_defaults(func=cmd_stage)

    p_search = sub.add_parser("search")
    p_search.add_argument("--input", default="/opt/frozen-input")
    p_search.add_argument("--output", required=True)
    p_search.add_argument("--branch", required=True, choices=["q2q3", "q4q5"])
    p_search.set_defaults(func=cmd_search)

    p_cp = sub.add_parser("cross-predict")
    p_cp.add_argument("--input", required=True)
    p_cp.add_argument("--output", required=True)
    p_cp.set_defaults(func=cmd_cross_predict)

    p_gal = sub.add_parser("gallery")
    p_gal.add_argument("--input", required=True)
    p_gal.add_argument("--output", required=True)
    p_gal.set_defaults(func=cmd_gallery)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
