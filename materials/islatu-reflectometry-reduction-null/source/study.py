"""Synthetic X-ray reflectometry scans reduced with islatu: clean film, footprint and noise sweep, background-only null."""
import csv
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
    "synthetic": True, "seed": 20261210, "wavelength_A": 1.5406, "energy_keV": 12.398419843320026 / 1.5406,
    "film": {"thickness_A": 200.0, "film_sld_A-2": 64e-6, "substrate_sld_A-2": 20e-6, "roughness_A": 3.0, "note": "nickel-like film on a silicon-like substrate, no absorption"},
    "segments": [{"q_min": 0.010, "q_max": 0.070, "transmission": 1e-4}, {"q_min": 0.060, "q_max": 0.150, "transmission": 1e-2}, {"q_min": 0.140, "q_max": 0.270, "transmission": 1.0}],
    "q_step_A-1": 0.001, "bin_edges_A-1": {"start": 0.0095, "stop": 0.2715, "width": 0.002},
    "beam_fwhm_m": 100e-6, "sample_m": 0.010,
    "detector": {"rows": 20, "columns": 48, "peak_sigma_px": 1.2, "signal_roi": [18, 30, 4, 16], "background_rois": [[2, 14, 4, 16], [34, 46, 4, 16]]},
    "incident_counts": 1e10, "background_per_pixel": 5.0,
    "sweep": {"sample_m": [0.005, 0.010, 0.020, 0.050, 0.200], "incident_counts": [1e8, 1e9, 1e10], "replicates": 20},
    "null": {"replicates": 400, "background_per_pixel": [0.05, 0.5, 5.0, 50.0], "background_roi_pixels": [72, 144, 288]},
}
C = {"blue": "#4477aa", "red": "#ee6677", "green": "#228833", "yellow": "#ccbb44", "purple": "#aa3377", "grey": "#777777", "cyan": "#66ccee"}


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def spec():
    return json.loads(locate("scan_config.json").read_text())


def arrays(name):
    with np.load(locate(name)) as z:
        return {k: z[k] for k in z.files}


def write_csv(name, rows):
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(name):
    with open(locate(name)) as handle:
        return list(csv.DictReader(handle))


def write_json(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def finish(stage, t0):
    # Timing and memory go to the log only, so that scientific files stay identical between runs.
    print(f"{stage}: {time.perf_counter() - t0:.2f} s, peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MiB", flush=True)
    write_json(f"stage-{stage}.json", {"stage": stage, "status": "ok"})


# ---------------------------------------------------------------- ground truth, independent of islatu
def reflectivity(q, film):
    """Exact two-interface reflectivity (Parratt recursion) with Nevot-Croce roughness."""
    k0 = np.asarray(q, float) / 2 + 0j
    k1 = np.sqrt(k0**2 - 4 * np.pi * film["film_sld_A-2"])
    k2 = np.sqrt(k0**2 - 4 * np.pi * film["substrate_sld_A-2"])
    s2 = film["roughness_A"] ** 2
    r01 = (k0 - k1) / (k0 + k1) * np.exp(-2 * k0 * k1 * s2)
    r12 = (k1 - k2) / (k1 + k2) * np.exp(-2 * k1 * k2 * s2)
    phase = np.exp(2j * k1 * film["thickness_A"])
    return np.abs((r01 + r12 * phase) / (1 + r01 * r12 * phase)) ** 2


def illuminated_fraction(q, wavelength, width, sample, shape="gaussian", offset=0.0):
    """Share of the beam that hits the sample, by direct numerical integration of the beam profile."""
    sin_theta = np.asarray(q) * wavelength / (4 * np.pi)
    sd = width / 2.3548200450309493
    u = np.linspace(-1, 1, 4001)
    out = np.empty_like(sin_theta)
    for i, s in enumerate(sin_theta):
        half = sample * s / 2
        x = np.clip(half, 0, 12 * sd) * u + offset * sample * s
        y = np.exp(-x**2 / (2 * sd**2)) / (sd * np.sqrt(2 * np.pi)) if shape == "gaussian" else (np.abs(x) <= width / 2) / width
        out[i] = np.trapezoid(y, x)
    return np.minimum(out, 1.0)


def segments(sp):
    return [np.arange(round((g["q_max"] - g["q_min"]) / sp["q_step_A-1"]) + 1) * sp["q_step_A-1"] + g["q_min"] for g in sp["segments"]]


def peak_image(det):
    y, x = np.mgrid[0:det["rows"], 0:det["columns"]]
    p = np.exp(-((x - 23.5) ** 2 + (y - 9.5) ** 2) / (2 * det["peak_sigma_px"] ** 2))
    return p / p.sum()


def simulate(sp, sample, i0, background, rng=None, specular=True, shape="gaussian", offset=0.0):
    """Expected (rng=None) or Poisson detector images for the three scans."""
    peak, scans = peak_image(sp["detector"]), []
    for q, g in zip(segments(sp), sp["segments"]):
        signal = i0 * g["transmission"] * reflectivity(q, sp["film"]) * illuminated_fraction(q, sp["wavelength_A"], sp["beam_fwhm_m"], sample, shape, offset) * specular
        lam = signal[:, None, None] * peak + background
        scans.append(lam if rng is None else rng.poisson(lam).astype(float))
    return scans


# ---------------------------------------------------------------- reduction with islatu
def edges(sp, width=None):
    e = sp["bin_edges_A-1"]
    w = width or e["width"]
    return e["start"] + w * np.arange(int(np.ceil((e["stop"] - e["start"]) / w - 1e-9)) + 1)


def reduce_scans(sp, images, i0, beam=None, sample=None, bkg=True, footprint=True, rois=None, full_error=False, width=None, binned=True):
    """Crop, subtract background, correct footprint, undo attenuation and rebin with islatu objects."""
    from islatu.background import roi_subtraction
    from islatu.cropping import crop_to_region
    from islatu.data import Data
    from islatu.image import Image
    from islatu.metadata import Metadata
    from islatu.refl_profile import Profile
    from islatu.region import Region
    from islatu.scan import Scan2D

    class Synthetic(Metadata):
        detector_name = "synthetic"
        entry = {"synthetic": {}}
        probe_energy = sp["energy_keV"]
        transmission = 1.0

    det, scans = sp["detector"], []
    for q, g, stack in zip(segments(sp), sp["segments"], images):
        theta = np.degrees(np.arcsin(q * sp["wavelength_A"] / (4 * np.pi)))
        meta = Synthetic("synthetic")
        meta.transmission = g["transmission"]
        scans.append(Scan2D(Data(np.zeros(len(q)), np.ones(len(q)), sp["energy_keV"], theta=theta), meta, [Image(a) for a in stack]))
    first = scans[0]
    profile = Profile(Data(first.intensity, first.intensity_e, sp["energy_keV"], theta=first.theta), scans)
    roi = Region(*det["signal_roi"])
    profile.crop(crop_to_region, region=roi)
    if bkg:
        regions = [Region(*r) for r in (rois or det["background_rois"])]
        info = profile.bkg_sub(roi_subtraction, list_of_regions=regions)
        if full_error:  # raw Poisson variance plus the fully correlated background error
            for scan, rows in zip(profile.scans, info):
                raw = np.array([im.array_original[roi.y_start:roi.y_end, roi.x_start:roi.x_end].sum() for im in scan.images])
                scan.intensity_e = np.sqrt(np.maximum(raw, 1) + (roi.num_pixels * np.array([b.bkg_e for b in rows])) ** 2)
    if footprint:
        profile.footprint_correction(beam or sp["beam_fwhm_m"], sample or sp["sample_m"])
    profile.transmission_normalisation()
    if binned:
        profile.rebin(new_q=edges(sp, width))
    return np.asarray(profile.q_vectors), np.asarray(profile.intensity) / i0, np.asarray(profile.intensity_e) / i0


def rmse_log(q, r, film, lo=0.02, hi=0.25):
    m = (q >= lo) & (q <= hi)
    t = reflectivity(q[m], film)
    good = r[m] > 0
    return float(np.sqrt(np.mean(np.log10(r[m][good] / t[good]) ** 2))), int((~good).sum())


def fringe_spacing(q, r, film):
    """Slope of fringe-minimum positions against order, with and without the film refraction correction."""
    from scipy.interpolate import CubicSpline
    from scipy.signal import argrelmin
    m = (q > 0.075) & (q < 0.262) & (r > 0)
    fine = np.linspace(q[m][0], q[m][-1], 20001)
    y = CubicSpline(q[m], np.log10(r[m] * q[m] ** 4))(fine)
    pos = fine[argrelmin(y, order=1200)[0]]
    if len(pos) < 3:
        return pos, float("nan"), float("nan")
    order = np.arange(len(pos))
    inside = np.sqrt(pos**2 - 16 * np.pi * film["film_sld_A-2"])
    return pos, float(np.polyfit(order, inside, 1)[0]), float(np.polyfit(order, pos, 1)[0])


# ---------------------------------------------------------------- activities
def generate():
    t0 = time.perf_counter()
    write_json("scan_config.json", SPEC)
    sp = spec()
    rng = np.random.default_rng(sp["seed"])
    data = {}
    for kind, r, spec_on in (("clean", None, True), ("noisy", rng, True), ("null", rng, False)):
        for i, stack in enumerate(simulate(sp, sp["sample_m"], sp["incident_counts"], sp["background_per_pixel"], r, spec_on)):
            data[f"{kind}_{i}"] = stack.astype(np.float64 if r is None else np.uint32)
    q = np.arange(0.005, 0.28, 0.00025)
    data["q_true"], data["r_true"] = q, reflectivity(q, sp["film"])
    np.savez_compressed(OUT / "detector_scans.npz", **data)
    finish("generate", t0)


def clean():
    t0, sp, d = time.perf_counter(), spec(), arrays("detector_scans.npz")
    i0, film, out, prof = sp["incident_counts"], sp["film"], {}, {}
    expected = 2 * np.pi / film["thickness_A"]
    for kind in ("clean", "noisy"):
        img = [d[f"{kind}_{i}"].astype(float) for i in range(3)]
        q, r, e = reduce_scans(sp, img, i0)
        rm, dropped = rmse_log(q, r, film)
        pos, corrected, plain = fringe_spacing(q, r, film)
        out[kind] = {"rmse_log10": rm, "non_positive_bins": dropped, "bins": len(q), "fringe_minima_A-1": pos.tolist(), "fringe_spacing_A-1": corrected,
                     "fringe_spacing_error": abs(corrected / expected - 1), "fringe_spacing_without_refraction_A-1": plain, "fringe_spacing_without_refraction_error": abs(plain / expected - 1),
                     "q_increasing": bool((np.diff(q) > 0).all() and q[0] > 0), "sigma_positive": bool((e > 0).all()), "finite": bool(np.isfinite([q, r, e]).all())}
        prof.update({f"{kind}_q": q, f"{kind}_r": r, f"{kind}_e": e})
    out["expected_spacing_A-1"] = expected
    img = [d[f"clean_{i}"] for i in range(3)]
    steps = []
    for name, kw in (("no correction", dict(bkg=False, footprint=False)), ("background only", dict(footprint=False)), ("footprint only", dict(bkg=False)), ("both", {})):
        q, r, _ = reduce_scans(sp, img, i0, **kw)
        steps.append({"correction": name, "rmse_log10": f"{rmse_log(q, r, film)[0]:.6g}"})
        prof["step_" + name.replace(" ", "_")] = r
    write_csv("correction_steps.csv", steps)
    widths = []
    for w in (0.001, 0.002, 0.004, 0.008, 0.016):
        q, r, _ = reduce_scans(sp, img, i0, width=w)
        pos, corrected, _ = fringe_spacing(q, r, film) if w <= 0.008 else ([], float("nan"), None)
        widths.append({"bin_width_A-1": w, "bins": len(q), "rmse_log10": f"{rmse_log(q, r, film)[0]:.6g}", "minima_found": len(pos), "fringe_spacing_error": f"{abs(corrected / expected - 1):.6g}" if corrected == corrected else "not measured"})
    write_csv("bin_width.csv", widths)
    np.savez_compressed(OUT / "clean_profiles.npz", **prof)
    write_json("clean_reduction.json", out)
    write_csv("reduced_profile_noisy.csv", [{"q_A-1": f"{a:.8g}", "reflectivity": f"{b:.8g}", "sigma": f"{c:.8g}", "true_reflectivity": f"{t:.8g}"} for a, b, c, t in zip(prof["noisy_q"], prof["noisy_r"], prof["noisy_e"], reflectivity(prof["noisy_q"], film))])
    finish("clean", t0)


def sweep():
    t0, sp = time.perf_counter(), spec()
    film, wl, rows, misuse = sp["film"], sp["wavelength_A"], [], []
    rng = np.random.default_rng(sp["seed"] + 1)
    low = lambda q: q < 0.05
    ok = True
    for L in sp["sweep"]["sample_m"]:
        for i0 in sp["sweep"]["incident_counts"]:
            acc = {k: [] for k in ("unc", "cor", "rmse", "bad", "pull", "point", "pull2")}
            for _ in range(sp["sweep"]["replicates"]):
                img = simulate(sp, L, i0, sp["background_per_pixel"], rng)
                q, r, e = reduce_scans(sp, img, i0, sample=L)
                qu, ru, _ = reduce_scans(sp, img, i0, sample=L, footprint=False)
                qp, rp, ep = reduce_scans(sp, img, i0, sample=L, binned=False)
                qf, rf, ef = reduce_scans(sp, img, i0, sample=L, full_error=True, binned=False)
                ok &= bool((np.diff(q) > 0).all() and q[0] > 0 and (e > 0).all() and np.isfinite([q, r, e]).all())
                acc["cor"].append(np.abs(r - reflectivity(q, film))[low(q)].mean())
                acc["unc"].append(np.abs(ru - reflectivity(qu, film))[low(qu)].mean())
                a, b = rmse_log(q, r, film)
                acc["rmse"].append(a)
                acc["bad"].append(b)
                acc["pull"].append((r - reflectivity(q, film)) / e)
                acc["point"].append((rp - reflectivity(qp, film)) / ep)
                acc["pull2"].append((rf - reflectivity(qf, film)) / ef)
            pull, point, pull2 = (np.concatenate(acc[k]) for k in ("pull", "point", "pull2"))
            f = illuminated_fraction(np.array([0.05]), wl, sp["beam_fwhm_m"], L)[0]
            rows.append({"sample_mm": f"{L * 1e3:g}", "incident_counts": f"{i0:.0e}", "illuminated_fraction_at_Q0.05": f"{f:.4f}", "overilluminated": f < 0.9,
                         "abs_error_uncorrected": f"{np.mean(acc['unc']):.6g}", "abs_error_corrected": f"{np.mean(acc['cor']):.6g}", "error_reduction": f"{1 - np.mean(acc['cor']) / np.mean(acc['unc']):.6g}",
                         "rmse_log10": f"{np.mean(acc['rmse']):.6g}", "non_positive_bins_per_scan": f"{np.mean(acc['bad']):.4g}", "binned_error_over_sigma": f"{np.sqrt(np.mean(pull**2)):.5g}", "binned_coverage_2sigma": f"{np.mean(np.abs(pull) <= 2):.5g}",
                         "point_error_over_sigma": f"{np.sqrt(np.mean(point**2)):.5g}", "point_coverage_2sigma": f"{np.mean(np.abs(point) <= 2):.5g}",
                         "point_error_over_full_sigma": f"{np.sqrt(np.mean(pull2**2)):.5g}", "point_coverage_2sigma_full_error": f"{np.mean(np.abs(pull2) <= 2):.5g}"})
    write_csv("footprint_noise_sweep.csv", rows)
    # Noise-free tests of wrong footprint settings and of a beam that is not Gaussian.
    L, i0 = sp["sample_m"], sp["incident_counts"]
    for name, sim, red in (("exact settings", {}, {}), ("beam width 10% too small", {}, {"beam": 0.9 * sp["beam_fwhm_m"]}), ("beam width 10% too large", {}, {"beam": 1.1 * sp["beam_fwhm_m"]}),
                           ("beam width 20% too large", {}, {"beam": 1.2 * sp["beam_fwhm_m"]}), ("sample length 10% too long", {}, {"sample": 1.1 * L}),
                           ("sample off centre by 25% of its length", {"offset": 0.25}, {}), ("flat-top beam, same width", {"shape": "flat"}, {})):
        img = simulate(sp, L, i0, sp["background_per_pixel"], None, **sim)
        q, r, _ = reduce_scans(sp, img, i0, **red)
        qu, ru, _ = reduce_scans(sp, img, i0, footprint=False)
        t, m = reflectivity(q, film), low(q)
        misuse.append({"case": name, "mean_bias_below_Q0.05": f"{np.mean(r[m] / t[m] - 1):.6g}", "largest_bias_any_Q": f"{np.max(np.abs(illuminated_bias(sp, sim, red))):.6g}",
                       "error_reduction": f"{1 - np.abs(r - t)[m].mean() / np.abs(ru - t)[m].mean():.6g}"})
    write_csv("footprint_settings.csv", misuse)
    write_json("sweep_checks.json", {"all_tables_valid": ok, "reductions_checked": len(rows) * sp["sweep"]["replicates"]})
    finish("sweep", t0)


def illuminated_bias(sp, sim, red):
    """Ratio of the simulated illuminated share to islatu's factor, minus one, on a fine Q grid."""
    from islatu.corrections import footprint_correction
    q = np.linspace(0.01, 0.27, 261)
    theta = np.degrees(np.arcsin(q * sp["wavelength_A"] / (4 * np.pi)))
    real = illuminated_fraction(q, sp["wavelength_A"], sp["beam_fwhm_m"], sp["sample_m"], **sim)
    return real / footprint_correction(red.get("beam", sp["beam_fwhm_m"]), red.get("sample", sp["sample_m"]), theta) - 1


def null_stats(r, e):
    n = len(r)
    return abs(r.mean()) / (3 * e.mean() / np.sqrt(n)), float(np.mean(np.abs(r) <= 2 * e))


def mean_z(r, e):
    """Mean over its own standard error, valid when the bins have different error bars."""
    return float(r.sum() / np.sqrt((e**2).sum()))


def null():
    t0, sp, d = time.perf_counter(), spec(), arrays("detector_scans.npz")
    i0 = sp["incident_counts"]
    img = [d[f"null_{i}"].astype(float) for i in range(3)]
    q, r, e = reduce_scans(sp, img, i0)
    _, rf, ef = reduce_scans(sp, img, i0, full_error=True)
    _, rn, en = reduce_scans(sp, img, i0, bkg=False)
    a, c = null_stats(r, e)
    af, cf = null_stats(rf, ef)
    out = {"bins": len(q), "mean_reflectivity": float(r.mean()), "mean_sigma": float(e.mean()), "mean_over_limit": a, "coverage_2sigma": c, "mean_over_limit_full_error": af, "coverage_2sigma_full_error": cf,
           "mean_over_own_standard_error": mean_z(r, e), "mean_over_own_standard_error_full_error": mean_z(rf, ef),
           "mean_without_background_subtraction": float(rn.mean()), "coverage_without_background_subtraction": float(np.mean(np.abs(rn) <= 2 * en)),
           "q_increasing": bool((np.diff(q) > 0).all() and q[0] > 0), "sigma_positive": bool((e > 0).all()), "finite": bool(np.isfinite([q, r, e]).all())}
    write_csv("null_profile.csv", [{"q_A-1": f"{x:.8g}", "reflectivity": f"{y:.8g}", "sigma": f"{z:.8g}", "sigma_full_error": f"{w:.8g}"} for x, y, z, w in zip(q, r, e, ef)])
    # Repeat the same null many times: how often would the two limits be met?
    rng = np.random.default_rng(sp["seed"] + 2)
    reps = []
    for k in range(sp["null"]["replicates"]):
        img = simulate(sp, sp["sample_m"], i0, sp["background_per_pixel"], rng, False)
        _, r1, e1 = reduce_scans(sp, img, i0)
        _, r2, e2 = reduce_scans(sp, img, i0, full_error=True)
        m1, c1 = null_stats(r1, e1)
        m2, c2 = null_stats(r2, e2)
        reps.append({"replicate": k, "mean_over_limit": f"{m1:.6g}", "coverage_2sigma": f"{c1:.6g}", "mean_over_limit_full_error": f"{m2:.6g}", "coverage_2sigma_full_error": f"{c2:.6g}", "mean_z": f"{mean_z(r1, e1):.6g}", "mean_z_full_error": f"{mean_z(r2, e2):.6g}"})
    write_csv("null_replicates.csv", reps)
    g = lambda key: np.array([float(x[key]) for x in reps])
    for tag, suffix in (("islatu", ""), ("full_error", "_full_error")):
        out[f"replicates_{tag}"] = {"mean_coverage": float(g("coverage_2sigma" + suffix).mean()), "share_meeting_coverage_limit": float((g("coverage_2sigma" + suffix) >= 0.9).mean()), "share_meeting_mean_limit": float((g("mean_over_limit" + suffix) <= 1).mean()),
                                    "share_with_mean_within_3_standard_errors": float((np.abs(g("mean_z" + suffix)) <= 3).mean()), "mean_z_std": float(g("mean_z" + suffix).std())}
    # Error-bar ratio on single points, for several background levels and background areas.
    rows, full = [], sp["detector"]["background_rois"]
    for b in sp["null"]["background_per_pixel"]:
        for npx in sp["null"]["background_roi_pixels"]:
            h = npx // 24
            rois = [[full[0][0], full[0][1], 4, 4 + h], [full[1][0], full[1][1], 4, 4 + h]]
            z1, z2, s = [], [], []
            for _ in range(40):
                img = simulate(sp, sp["sample_m"], i0, b, rng, False)
                _, r1, e1 = reduce_scans(sp, img, i0, rois=rois, binned=False)
                _, r2, e2 = reduce_scans(sp, img, i0, rois=rois, full_error=True, binned=False)
                z1.append(r1 / e1)
                z2.append(r2 / e2)
            z1, z2 = np.concatenate(z1), np.concatenate(z2)
            rows.append({"background_per_pixel": b, "background_pixels": npx, "signal_pixels": 144, "points": len(z1), "true_over_reported_sigma": f"{z1.std():.5g}", "coverage_2sigma": f"{np.mean(np.abs(z1) <= 2):.5g}",
                         "true_over_reported_sigma_full_error": f"{z2.std():.5g}", "coverage_2sigma_full_error": f"{np.mean(np.abs(z2) <= 2):.5g}"})
    write_csv("null_error_bars.csv", rows)
    write_json("background_null.json", out)
    finish("null", t0)


def aggregate():
    t0 = time.perf_counter()
    c, n, s, chk = json.loads(locate("clean_reduction.json").read_text()), json.loads(locate("background_null.json").read_text()), read_csv("footprint_noise_sweep.csv"), json.loads(locate("sweep_checks.json").read_text())
    over = [float(r["error_reduction"]) for r in s if r["overilluminated"] == "True"]
    valid = all(c[k][x] for k in ("clean", "noisy") for x in ("q_increasing", "sigma_positive", "finite")) and all(n[x] for x in ("q_increasing", "sigma_positive", "finite")) and chk["all_tables_valid"]
    rows = [("clean_rmse_log10", "<= 0.05", c["clean"]["rmse_log10"], c["clean"]["rmse_log10"] <= 0.05), ("fringe_spacing_error", "<= 0.03", c["clean"]["fringe_spacing_error"], c["clean"]["fringe_spacing_error"] <= 0.03),
            ("smallest_footprint_error_reduction", ">= 0.80", min(over), min(over) >= 0.8), ("tables_valid", "true", valid, valid),
            ("null_mean_over_limit", "<= 1", n["mean_over_limit"], n["mean_over_limit"] <= 1), ("null_coverage_2sigma", ">= 0.90", n["coverage_2sigma"], n["coverage_2sigma"] >= 0.9)]
    write_csv("summary_metrics.csv", [{"criterion": a, "limit": b, "observed": v if isinstance(v, bool) else f"{v:.6g}", "passed": p} for a, b, v, p in rows] + [{"criterion": "one_vs_two_slots", "limit": "<= 1e-12", "observed": "not measured", "passed": "not measured"}])
    write_json("validation_report.json", {"issue": 1352, "synthetic": True, "criteria": {a: bool(p) for a, _, _, p in rows}, "one_vs_two_slots": "not measured", "all_measured_criteria_met": all(bool(p) for *_, p in rows)})
    finish("aggregate", t0)


def render():
    t0 = time.perf_counter()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    def save(fig, name):
        fig.savefig(OUT / name, dpi=140, metadata={"Software": None})
        plt.close(fig)
    f = lambda rows, key: np.array([float(r[key]) for r in rows])
    sp, d, p, c = spec(), arrays("detector_scans.npz"), arrays("clean_profiles.npz"), json.loads(locate("clean_reduction.json").read_text())
    film = sp["film"]
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6), constrained_layout=True)
    ax[0].semilogy(d["q_true"], d["r_true"], color="black", lw=1, label="true curve")
    ax[0].semilogy(p["clean_q"], p["step_no_correction"], color=C["yellow"], lw=1.2, label="no corrections")
    ax[0].errorbar(p["noisy_q"], p["noisy_r"], p["noisy_e"], fmt="o", ms=3, lw=0.8, color=C["blue"], label="islatu, Poisson counts")
    ax[0].set(title="Reduced reflectivity", xlabel="Q (Å⁻¹)", ylabel="reflectivity R", xlim=(0.005, 0.275))
    ax[1].plot(p["clean_q"], np.log10(p["clean_r"] / reflectivity(p["clean_q"], film)), color=C["green"], label="noise-free")
    ax[1].plot(p["noisy_q"], np.log10(np.maximum(p["noisy_r"], 1e-30) / reflectivity(p["noisy_q"], film)), "o", ms=3, color=C["blue"], label="Poisson counts")
    ax[1].axvspan(0.02, 0.25, color="#dddddd", alpha=0.4, lw=0)
    ax[1].set(title="Error (criterion range shaded)", xlabel="Q (Å⁻¹)", ylabel="log₁₀(R reduced / R true)")
    pos, o = np.array(c["clean"]["fringe_minima_A-1"]), np.arange(len(c["clean"]["fringe_minima_A-1"]))
    ins = np.sqrt(pos**2 - 16 * np.pi * film["film_sld_A-2"])
    ax[2].plot(o, pos, "s", color=C["yellow"], label=f"as measured: {c['clean']['fringe_spacing_without_refraction_A-1']:.5f} Å⁻¹")
    ax[2].plot(o, ins, "o", color=C["blue"], label=f"refraction-corrected: {c['clean']['fringe_spacing_A-1']:.5f} Å⁻¹")
    for y, col in ((pos, C["yellow"]), (ins, C["blue"])):
        ax[2].plot(o, np.polyval(np.polyfit(o, y, 1), o), color=col, lw=0.8)
    ax[2].set(title=f"Fringe minima (2π/d = {c['expected_spacing_A-1']:.5f} Å⁻¹)", xlabel="fringe number", ylabel="Q of minimum (Å⁻¹)", xticks=o)
    for a in ax:
        a.legend(fontsize=8)
    save(fig, "reflectivity_reduction.png")

    s, ms = read_csv("footprint_noise_sweep.csv"), read_csv("footprint_settings.csv")
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6), constrained_layout=True)
    q = np.linspace(0.01, 0.12, 111)
    for L, col in zip(sp["sweep"]["sample_m"], (C["red"], C["blue"], C["green"], C["yellow"], C["purple"])):
        ax[0].plot(q, illuminated_fraction(q, sp["wavelength_A"], sp["beam_fwhm_m"], L), color=col, label=f"{L * 1e3:g} mm sample")
    ax[0].axvline(0.05, color=C["grey"], ls=":", lw=0.8)
    ax[0].set(title="Share of the beam that hits the sample", xlabel="Q (Å⁻¹)", ylabel="illuminated share")
    ax[0].legend(fontsize=8)
    L = f([r for r in s if r["incident_counts"] == "1e+10"], "sample_mm")
    ax[1].loglog(L, f([r for r in s if r["incident_counts"] == "1e+10"], "abs_error_uncorrected"), "s--", color=C["grey"], label="uncorrected")
    for i0, col in zip(("1e+08", "1e+09", "1e+10"), (C["red"], C["yellow"], C["blue"])):
        ax[1].loglog(L, f([r for r in s if r["incident_counts"] == i0], "abs_error_corrected"), "o-", color=col, label=f"corrected, 10^{int(i0[-2:])} incident counts")
    ax[1].set_xticks(L, [f"{x:g}" for x in L])
    ax[1].minorticks_off()
    ax[1].set(title="Mean absolute error, Q < 0.05 Å⁻¹", xlabel="sample length (mm)", ylabel="mean |R − R true|")
    ax[1].set_ylim(1e-5, 2)
    ax[1].legend(fontsize=8, loc="lower left")
    v = 100 * f(ms, "mean_bias_below_Q0.05")
    ax[2].barh(range(len(ms)), v, color=C["blue"])
    ax[2].set_yticks(range(len(ms)), [r["case"] for r in ms], fontsize=8)
    ax[2].invert_yaxis()
    ax[2].axvline(0, color="black", lw=0.8)
    for i, x in enumerate(v):
        ax[2].text(x + (0.4 if x >= 0 else -0.4), i, "0.0%" if abs(x) < 0.05 else f"{x:+.1f}%", va="center", ha="left" if x >= 0 else "right", fontsize=8)
    ax[2].set(title="Bias from wrong footprint settings", xlabel="mean bias in R, Q < 0.05 Å⁻¹ (%)", xlim=(v.min() - 6, v.max() + 6))
    save(fig, "footprint_sweep.png")

    n, reps, eb = read_csv("null_profile.csv"), read_csv("null_replicates.csv"), read_csv("null_error_bars.csv")
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6), constrained_layout=True)
    z = f(n, "reflectivity") / f(n, "sigma")
    ax[0].axhspan(-2, 2, color="#dddddd", alpha=0.5, lw=0)
    ax[0].plot(f(n, "q_A-1"), z, "o", ms=3.5, color=C["blue"])
    ax[0].plot(f(n, "q_A-1")[np.abs(z) > 2], z[np.abs(z) > 2], "o", ms=5, color=C["red"], label="outside ±2σ")
    ax[0].set(title=f"Background-only scan: {np.mean(np.abs(z) <= 2):.1%} of bins within ±2σ", xlabel="Q (Å⁻¹)", ylabel="R / reported σ")
    ax[0].legend(fontsize=8)
    b = (np.arange(100, 134, 2) - 0.5) / 131
    ax[1].hist(f(reps, "coverage_2sigma"), b, color=C["blue"], alpha=0.7, label="islatu error bars")
    ax[1].hist(f(reps, "coverage_2sigma_full_error"), b, color=C["green"], alpha=0.6, label="full background error")
    ax[1].axvline(0.9, color="black", ls="--", lw=1, label="limit, 90%")
    ax[1].set(title=f"Same null repeated {len(reps)} times", xlabel="share of bins within ±2σ", ylabel="repetitions", xlim=(0.8, 1.01))
    ax[1].legend(fontsize=8)
    for npx, col in zip(sp["null"]["background_roi_pixels"], (C["red"], C["yellow"], C["blue"])):
        g = [r for r in eb if int(r["background_pixels"]) == npx]
        ax[2].semilogx(f(g, "background_per_pixel"), f(g, "true_over_reported_sigma"), "o-", color=col, label=f"islatu, {npx} background pixels")
    g = [r for r in eb if int(r["background_pixels"]) == 288]
    ax[2].semilogx(f(g, "background_per_pixel"), f(g, "true_over_reported_sigma_full_error"), "s--", color=C["green"], label="full error, 288 pixels")
    ax[2].axhline(1, color="black", lw=0.8)
    ax[2].set(title="Real scatter / reported error bar (144-pixel signal)", xlabel="background counts per pixel", ylabel="ratio (1 is correct)")
    ax[2].legend(fontsize=8)
    save(fig, "background_null.png")

    names = ["scan_config.json", "detector_scans.npz", "clean_reduction.json", "clean_profiles.npz", "correction_steps.csv", "bin_width.csv", "reduced_profile_noisy.csv", "footprint_noise_sweep.csv", "footprint_settings.csv", "sweep_checks.json",
             "background_null.json", "null_profile.csv", "null_replicates.csv", "null_error_bars.csv", "summary_metrics.csv", "validation_report.json"] + [f"stage-{k}.json" for k in ("generate", "clean", "sweep", "null", "aggregate")]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:
        for name in names:
            tar.add(locate(name), arcname=name)
    finish("render", t0)


if __name__ == "__main__":
    {"generate": generate, "clean": clean, "sweep": sweep, "background-null": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
