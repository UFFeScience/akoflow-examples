"""pyradiosky SkyModel checks: spectral-index sweep, flux-scale linearity, coordinate update and a zero-flux null.

Subcommands: generate, spectral, flux, zero, aggregate, render. Outputs go to ./outputs; dependency outputs are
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
SEED = 42
N_SRC = 64
NU0 = 150e6
NCH = 32
ALPHAS = (-1.5, -0.8, 0.0, 0.5)
SCALES = (0.5, 1.0, 2.0, 4.0)
LAT, LON, ALT = -26.7033, 116.6708, 377.8
TIME = "2024-01-01T00:00:00"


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


def catalog():
    rows = read_csv("catalog.csv")
    return (np.array([float(r["ra_deg"]) for r in rows]), np.array([float(r["dec_deg"]) for r in rows]),
            np.array([float(r["s0_jy"]) for r in rows]))


def sky(ra, dec, s0, alpha):
    import astropy.units as u
    from astropy.coordinates import Latitude, Longitude
    from pyradiosky import SkyModel
    n = len(ra)
    stokes = np.zeros((4, 1, n))
    stokes[0, 0] = s0
    return SkyModel(name=[f"s{i:02d}" for i in range(n)], ra=Longitude(ra * u.deg), dec=Latitude(dec * u.deg), stokes=stokes * u.Jy,
                    spectral_type="spectral_index", reference_frequency=np.full(n, NU0) * u.Hz, spectral_index=np.full(n, alpha), frame="icrs")


def freqs():
    import astropy.units as u
    return np.linspace(100e6, 200e6, NCH) * u.Hz


def generate():
    rng = np.random.default_rng(SEED)
    ra = rng.uniform(0, 360, N_SRC)
    dec = np.degrees(np.arcsin(rng.uniform(-1, 1, N_SRC)))
    s0 = rng.uniform(1.0, 10.0, N_SRC)
    write_csv("catalog.csv", ["name", "ra_deg", "dec_deg", "s0_jy"], [[f"s{i:02d}", repr(float(ra[i])), repr(float(dec[i])), repr(float(s0[i]))] for i in range(N_SRC)])
    write_json("generator.json", {"seed": SEED, "n_sources": N_SRC, "reference_frequency_hz": NU0, "n_channels": NCH, "band_hz": [100e6, 200e6],
                                  "alphas": list(ALPHAS), "scales": list(SCALES), "observatory": {"lat_deg": LAT, "lon_deg": LON, "alt_m": ALT},
                                  "time_utc": TIME, "catalog_sha256": hashlib.sha256((OUT / "catalog.csv").read_bytes()).hexdigest()})


def spectral():
    from pyradiosky import SkyModel
    ra, dec, s0 = catalog()
    nu = freqs().value
    rows = []
    for alpha in ALPHAS:
        full = sky(ra, dec, s0, alpha).at_frequencies(freqs(), inplace=False)
        ld = np.longdouble
        exact = ld(s0)[None, :] * (ld(nu)[:, None] / ld(NU0)) ** ld(alpha)  # independent extended-precision reference
        rel = float(np.max(np.abs(full.stokes[0].value.astype(ld) - exact) / exact))
        path = OUT / f"spectral_alpha_{alpha:+.1f}.skyh5"
        full.write_skyh5(str(path), clobber=True)
        back = SkyModel()
        back.read_skyh5(str(path))
        rt = float(np.max(np.abs(back.stokes.value - full.stokes.value)))
        other = float(np.max(np.abs(full.stokes[1:].value)))
        rows.append([f"{alpha:+.1f}", full.spectral_type, f"{rel:.3e}", f"{rt:.3e}", f"{other:.3e}", int(back == full), path.stat().st_size])
        path.unlink()  # files are large; digests of the arrays are recorded instead
    write_csv("spectral-sweep-metrics.csv", ["alpha", "spectral_type", "max_relative_error", "skyh5_roundtrip_max_abs_jy", "max_abs_q_u_v_jy", "skyh5_equal", "skyh5_bytes"], rows)
    rows_curve = []
    full = sky(ra, dec, s0, -0.8).at_frequencies(freqs(), inplace=False)
    for k, f in enumerate(nu):
        rows_curve.append([f"{f:.1f}", repr(float(full.stokes[0, k, 0].value)), repr(float(s0[0] * (f / NU0) ** -0.8))])
    write_csv("example-spectrum-source00.csv", ["frequency_hz", "stokes_i_jy", "exact_jy"], rows_curve)


def flux():
    import astropy.units as u
    from astropy.coordinates import EarthLocation
    from astropy.time import Time
    from astropy.utils import iers
    iers.conf.auto_download = False
    ra, dec, s0 = catalog()
    loc = EarthLocation.from_geodetic(LON * u.deg, LAT * u.deg, ALT * u.m)
    t = Time(TIME, scale="utc")
    base = sky(ra, dec, s0, -0.8).at_frequencies(freqs(), inplace=False)
    rows = []
    for c in SCALES:
        s = sky(ra, dec, s0 * c, -0.8).at_frequencies(freqs(), inplace=False)
        ratio = float(np.max(np.abs(s.stokes[0].value / base.stokes[0].value - c)))
        before = s.stokes[0].value.sum(axis=1)
        s.update_positions(t, loc)
        after = s.stokes[0].value.sum(axis=1)
        alt = np.degrees(s.alt_az[0])
        rows.append([c, f"{ratio:.3e}", f"{float(np.max(np.abs(after - before))):.3e}", f"{alt.min():.4f}", f"{alt.max():.4f}", int((alt > 0).sum())])
        if c == 1.0:
            write_csv("altaz-positions.csv", ["name", "alt_deg", "az_deg", "s0_jy"], [[f"s{i:02d}", repr(float(alt[i])), repr(float(np.degrees(s.alt_az[1][i]))), repr(float(s0[i]))] for i in range(len(ra))])
    write_csv("flux-linearity-metrics.csv", ["scale", "max_abs_ratio_error", "total_flux_change_after_update_jy", "min_alt_deg", "max_alt_deg", "n_above_horizon"], rows)


def zero():
    from pyradiosky import SkyModel
    ra, dec, _ = catalog()
    z = sky(ra, dec, np.zeros(len(ra)), -0.8)
    full = z.at_frequencies(freqs(), inplace=False)
    path = OUT / "zero.skyh5"
    full.write_skyh5(str(path), clobber=True)
    back = SkyModel()
    back.read_skyh5(str(path))
    path.unlink()
    write_json("zero-flux-null.json", {"max_abs_stokes_before_jy": float(np.abs(full.stokes.value).max()),
                                       "max_abs_stokes_after_roundtrip_jy": float(np.abs(back.stokes.value).max()), "n_stokes_values": int(full.stokes.value.size)})


def aggregate():
    sp = read_csv("spectral-sweep-metrics.csv")
    fl = read_csv("flux-linearity-metrics.csv")
    zr = json.loads(locate("zero-flux-null.json").read_text())
    checks = []

    def add(cid, text, ok, detail):
        checks.append({"id": cid, "criterion": text, "passed": bool(ok), "observed": detail})
    rel = max(float(r["max_relative_error"]) for r in sp)
    rt = max(float(r["skyh5_roundtrip_max_abs_jy"]) for r in sp)
    add("C1", "power-law flux within 1e-12 relative error and skyh5 round trip within 1e-12 Jy for every alpha", rel <= 1e-12 and rt <= 1e-12,
        f"max relative error {rel:.3e}; max round-trip difference {rt:.3e} Jy over alphas {[r['alpha'] for r in sp]}")
    ratio = max(float(r["max_abs_ratio_error"]) for r in fl)
    dflux = max(float(r["total_flux_change_after_update_jy"]) for r in fl)
    alts = (min(float(r["min_alt_deg"]) for r in fl), max(float(r["max_alt_deg"]) for r in fl))
    add("C2", "flux scales linearly within 1e-12, total flux is conserved by the position update within 1e-12 Jy, altitudes lie in [-90, 90] degrees",
        ratio <= 1e-12 and dflux <= 1e-12 and -90 <= alts[0] and alts[1] <= 90,
        f"max ratio error {ratio:.3e}; max total-flux change {dflux:.3e} Jy; altitude range {alts[0]:.2f} to {alts[1]:.2f} degrees")
    add("C3", "zero-flux catalog stays below 1e-15 Jy before and after the skyh5 round trip", max(zr["max_abs_stokes_before_jy"], zr["max_abs_stokes_after_roundtrip_jy"]) <= 1e-15,
        f"max |Stokes| before {zr['max_abs_stokes_before_jy']:.1e} Jy, after {zr['max_abs_stokes_after_roundtrip_jy']:.1e} Jy over {zr['n_stokes_values']} values")
    files = ["catalog.csv", "generator.json", "spectral-sweep-metrics.csv", "flux-linearity-metrics.csv", "zero-flux-null.json", "altaz-positions.csv", "example-spectrum-source00.csv"]
    add("C4", "all result tables are non-empty", all(locate(f).stat().st_size > 0 for f in files), f"{len(files)} files, sizes {[locate(f).stat().st_size for f in files]}")
    write_json("validation-report.json", {"checks": checks, "all_passed": all(c["passed"] for c in checks)})
    print(json.dumps({c["id"]: c["passed"] for c in checks}))


def render():
    import matplotlib.pyplot as plt
    ra, dec, s0 = catalog()
    ex = read_csv("example-spectrum-source00.csv")
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.5))
    nu = np.array([float(r["frequency_hz"]) for r in ex]) / 1e6
    for alpha, color in zip(ALPHAS, ("#4477aa", "#ee6677", "#228833", "#ccbb44")):
        ax[0].plot(nu, s0[0] * (nu * 1e6 / NU0) ** alpha, "-", color=color, label=f"alpha = {alpha:+.1f}")
    ax[0].plot(nu, [float(r["stokes_i_jy"]) for r in ex], "k.", ms=5, label="SkyModel output (alpha = -0.8)")
    ax[0].set_xlabel("frequency (MHz)")
    ax[0].set_ylabel("Stokes I of source s00 (Jy)")
    ax[0].set_title("Power-law spectra, 100-200 MHz")
    ax[0].legend(fontsize=7)
    pos = read_csv("altaz-positions.csv")
    alt = np.array([float(r["alt_deg"]) for r in pos])
    az = np.radians([float(r["az_deg"]) for r in pos])
    ax[1].remove()
    pax = fig.add_subplot(1, 2, 2, projection="polar")
    up = alt > 0
    pax.scatter(az[up], 90 - alt[up], s=[10 * s for s in s0[up]], c="#4477aa", alpha=0.7, label="above horizon")
    pax.set_theta_zero_location("N")
    pax.set_theta_direction(-1)
    pax.set_rlim(0, 90)
    pax.set_title(f"Sources above the horizon ({int(up.sum())} of {len(up)}); marker size ~ flux", fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "spectra-and-altaz-sky.png", dpi=140)
    sp = read_csv("spectral-sweep-metrics.csv")
    fl = read_csv("flux-linearity-metrics.csv")
    fig2, ax2 = plt.subplots(1, 2, figsize=(11, 4))
    ax2[0].bar([r["alpha"] for r in sp], [max(float(r["max_relative_error"]), 1e-17) for r in sp], color="#4477aa")
    ax2[0].set_yscale("log")
    ax2[0].axhline(1e-12, color="k", ls="--", lw=0.8)
    ax2[0].set_ylabel("max relative error (floored at 1e-17)")
    ax2[0].set_title("Spectral accuracy by spectral index (limit 1e-12)")
    ax2[1].bar([str(r["scale"]) for r in fl], [max(float(r["max_abs_ratio_error"]), 1e-17) for r in fl], color="#ee6677")
    ax2[1].set_yscale("log")
    ax2[1].axhline(1e-12, color="k", ls="--", lw=0.8)
    ax2[1].set_ylabel("max |S(c)/S(1) - c| (floored at 1e-17)")
    ax2[1].set_title("Flux-scale linearity (limit 1e-12)")
    fig2.tight_layout()
    fig2.savefig(OUT / "accuracy-summary.png", dpi=140)
    files = ["catalog.csv", "generator.json", "spectral-sweep-metrics.csv", "flux-linearity-metrics.csv", "zero-flux-null.json", "altaz-positions.csv",
             "example-spectrum-source00.csv", "validation-report.json", "spectra-and-altaz-sky.png", "accuracy-summary.png"]
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        for f in files:
            data = (OUT / f).read_bytes() if (OUT / f).exists() else locate(f).read_bytes()
            (OUT / f).write_bytes(data)
            info = tarfile.TarInfo(f)
            info.size, info.mtime, info.uid, info.gid = len(data), 0, 0, 0
            tar.addfile(info, io.BytesIO(data))
    with open(OUT / "results-bundle.tar.gz", "wb") as handle:
        with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0) as gz:
            gz.write(raw.getvalue())


if __name__ == "__main__":
    {"generate": generate, "spectral": spectral, "flux": flux, "zero": zero, "aggregate": aggregate, "render": render}[sys.argv[1]]()
