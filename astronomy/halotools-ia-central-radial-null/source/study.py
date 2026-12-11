"""halotools intrinsic-alignment checks on a synthetic halo/satellite catalog.

Subcommands: generate, central, radial, randnull, aggregate, render. Outputs go to ./outputs; dependency outputs are
read from ./inputs (or ./outputs when produced by the same activity).
"""
import csv
import gzip
import io
import json
import os
import sys
import tarfile
import time
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 202507421
L = 100.0
NC, NS = 5000, 10000
MUS = (0.0, 0.25, 0.5, 0.75, 0.95)
CEN_STRENGTH = 0.8
RNG_SEED = 42


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def write_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def read_json(name):
    return json.loads(locate(name).read_text())


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        w = csv.writer(handle, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as handle:
        return list(csv.DictReader(handle))


def fmt(x):
    return repr(float(x))


def unit_vectors(rng, n):
    v = rng.normal(size=(n, 3))
    return v / np.linalg.norm(v, axis=1)[:, None]


def load_catalog():
    d = np.load(locate("halocat.npz"))
    return {k: d[k] for k in d.files}


def tables(cat):
    from astropy.table import Table

    nc = len(cat["halo_pos"])
    ns = len(cat["sat_pos"])
    hp, ha, sp, host = cat["halo_pos"], cat["halo_axis"], cat["sat_pos"], cat["sat_host"]
    cen = Table({"halo_axisA_x": ha[:, 0], "halo_axisA_y": ha[:, 1], "halo_axisA_z": ha[:, 2], "gal_type": ["centrals"] * nc})
    sat = Table({"x": sp[:, 0], "y": sp[:, 1], "z": sp[:, 2], "halo_x": hp[host, 0], "halo_y": hp[host, 1], "halo_z": hp[host, 2],
                 "halo_rvir": np.ones(ns), "gal_type": ["satellites"] * ns})
    return cen, sat


def axes(t):
    return [np.vstack([np.asarray(t[f"galaxy_axis{a}_{c}"], dtype=float) for c in "xyz"]).T for a in "ABC"]


def norm_dev(t):
    return max(float(np.abs(np.linalg.norm(a, axis=1) - 1.0).max()) for a in axes(t))


def radial_unit(sat):
    r = np.vstack([sat["x"] - sat["halo_x"], sat["y"] - sat["halo_y"], sat["z"] - sat["halo_z"]]).T
    r = (r + L / 2) % L - L / 2
    return r / np.linalg.norm(r, axis=1)[:, None]


def moments(a, v):
    d = np.abs((a * v).sum(axis=1))
    s2 = d**2
    return float(np.mean(s2)), float(np.std(s2, ddof=1) / np.sqrt(len(s2))), float(np.mean(d))


# ---------------------------------------------------------------- activities
def generate():
    import astropy
    import halotools
    import scipy

    rng = np.random.default_rng(SEED)
    hp = rng.uniform(0, L, (NC, 3))
    ha = unit_vectors(rng, NC)
    host = rng.integers(0, NC, NS)
    off = unit_vectors(rng, NS) * rng.uniform(0.1, 1.0, NS)[:, None]
    sp = (hp[host] + off) % L
    np.savez_compressed(OUT / "halocat.npz", halo_pos=hp, halo_axis=ha, sat_pos=sp, sat_host=host)
    write_json("generator.json", {
        "seed": SEED, "n_centrals": NC, "n_satellites": NS, "box_size_Mpc_over_h": L, "satellite_offset_range": [0.1, 1.0],
        "halotools_rng_context_seed": RNG_SEED,
        "versions": {"halotools": halotools.__version__, "numpy": np.__version__, "scipy": scipy.__version__, "astropy": astropy.__version__},
        "note": "Synthetic catalog: uniform halo positions, isotropic halo axes, satellites within 0.1 to 1.0 of a random host. No N-body data.",
    })


def central():
    from astropy.utils.misc import NumpyRNGContext
    from halotools.empirical_models import CentralAlignment

    cat = load_catalog()
    cen, _sat = tables(cat)
    ha = cat["halo_axis"]
    runs = []
    for _ in range(2):
        with NumpyRNGContext(RNG_SEED):
            t = CentralAlignment(central_alignment_strength=CEN_STRENGTH).assign_central_orientation(table=cen.copy())
        runs.append(t)
    a = axes(runs[0])[0]
    m2, se2, m1 = moments(a, ha)
    write_csv("central-alignment.csv", ["strength", "mean_cos2", "stderr_cos2", "mean_abs_cos", "isotropic_cos2", "sigma_above_isotropic", "max_norm_deviation"],
              [[CEN_STRENGTH, fmt(m2), fmt(se2), fmt(m1), fmt(1 / 3), fmt((m2 - 1 / 3) / se2), fmt(norm_dev(runs[0]))]])
    write_json("central-determinism.json", {"repeat_identical_with_NumpyRNGContext": bool(np.array_equal(axes(runs[0])[0], axes(runs[1])[0])),
                                            "max_abs_difference": float(np.abs(axes(runs[0])[0] - axes(runs[1])[0]).max())})
    d = np.abs((a * ha).sum(axis=1))
    h, edges = np.histogram(d, bins=20, range=(0, 1), density=True)
    write_csv("central-alignment-hist.csv", ["bin_low", "bin_high", "density"], [[fmt(edges[i]), fmt(edges[i + 1]), fmt(h[i])] for i in range(20)])


def radial():
    from astropy.utils.misc import NumpyRNGContext
    from halotools.empirical_models import RadialSatelliteAlignment

    cat = load_catalog()
    _cen, sat = tables(cat)
    rv = radial_unit(sat)
    rows = []
    for mu in MUS:
        with NumpyRNGContext(RNG_SEED):
            model = RadialSatelliteAlignment(satellite_alignment_strength=mu, Lbox=np.array([L, L, L]))
            t = model.assign_satellite_orientation(table=sat.copy())
        m2, se2, m1 = moments(axes(t)[0], rv)
        rows.append([mu, fmt(m2), fmt(se2), fmt(m1), fmt(norm_dev(t))])
    write_csv("radial-alignment-sweep.csv", ["mu", "mean_cos2", "stderr_cos2", "mean_abs_cos", "max_norm_deviation"], rows)


def randnull():
    from astropy.utils.misc import NumpyRNGContext
    from halotools.empirical_models import RandomAlignment

    cat = load_catalog()
    cen, sat = tables(cat)
    rng = np.random.default_rng(SEED + 1)
    rows = []
    for name, table, gtype in (("centrals", cen, "centrals"), ("satellites", sat, "satellites")):
        with NumpyRNGContext(RNG_SEED):
            t = RandomAlignment(gal_type=gtype).assign_orientation(table=table.copy())
        v = unit_vectors(rng, len(table))
        m2, se2, m1 = moments(axes(t)[0], v)
        rows.append([name, len(table), fmt(m2), fmt(se2), fmt(m1), fmt(abs(m2 - 1 / 3)), fmt(abs(m1 - 0.5)), fmt(norm_dev(t))])
    write_csv("random-null.csv", ["population", "n", "mean_cos2", "stderr_cos2", "mean_abs_cos", "abs_dev_cos2_from_1_3", "abs_dev_abscos_from_1_2", "max_norm_deviation"], rows)


def aggregate():
    c = read_csv("central-alignment.csv")[0]
    r = read_csv("radial-alignment-sweep.csv")
    n = read_csv("random-null.csv")
    det = read_json("central-determinism.json")
    norms = [float(c["max_norm_deviation"])] + [float(x["max_norm_deviation"]) for x in r] + [float(x["max_norm_deviation"]) for x in n]
    checks = {}
    checks["C1_unit_norm"] = {"passed": max(norms) <= 1e-10, "criterion": "| ||e||-1 | <= 1e-10 for all axes in all branches", "observed": {"max_deviation": max(norms)}}
    m2, sig = float(c["mean_cos2"]), float(c["sigma_above_isotropic"])
    checks["C2_central_alignment"] = {"passed": m2 > 0.55 and sig > 10, "criterion": "mean cos^2 > 0.55 and more than 10 sigma above 1/3 (strength 0.8)", "observed": {"mean_cos2": m2, "sigma_above_isotropic": sig}}
    v = [float(x["mean_cos2"]) for x in r]
    mono = all(v[i + 1] > v[i] for i in range(len(v) - 1))
    checks["C3_radial_sweep"] = {"passed": bool(mono and abs(v[0] - 1 / 3) <= 0.02 and v[-1] > 0.75),
        "criterion": "strictly increasing in mu; mu=0 within 0.02 of 1/3; mu=0.95 above 0.75", "observed": {"mean_cos2_by_mu": v, "monotone": mono}}
    ok = all(float(x["abs_dev_cos2_from_1_3"]) <= 0.015 and float(x["abs_dev_abscos_from_1_2"]) <= 0.015 for x in n)
    checks["C4_isotropic_null"] = {"passed": ok, "criterion": "|<cos^2>-1/3| <= 0.015 and |<|cos|>-1/2| <= 0.015", "observed": {x["population"]: {"cos2": float(x["mean_cos2"]), "abscos": float(x["mean_abs_cos"])} for x in n}}
    files_ok = all(locate(f).stat().st_size > 0 for f in ["halocat.npz", "central-alignment.csv", "radial-alignment-sweep.csv", "random-null.csv", "generator.json"])
    checks["C5_determinism_and_files"] = {"passed": bool(det["repeat_identical_with_NumpyRNGContext"]) and files_ok,
        "criterion": "repeat of the central assignment under the same RNG context is identical; files non-empty", "observed": {**det, "files_non_empty": files_ok}}
    write_json("validation-report.json", {"checks": checks, "all_passed": all(x["passed"] for x in checks.values())})


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    h = read_csv("central-alignment-hist.csv")
    r = read_csv("radial-alignment-sweep.csv")
    n = read_csv("random-null.csv")
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    ax[0].bar([float(x["bin_low"]) for x in h], [float(x["density"]) for x in h], width=0.05, align="edge", color="#4477aa", label="CentralAlignment, strength 0.8")
    ax[0].axhline(1.0, color="k", ls="--", lw=0.8, label="isotropic (uniform |cos|)")
    ax[0].set_xlabel("|cos| between galaxy major axis and halo axis")
    ax[0].set_ylabel("density")
    ax[0].legend(fontsize=7)
    ax[0].set_title("Central galaxy alignment")
    mu = [float(x["mu"]) for x in r]
    ax[1].errorbar(mu, [float(x["mean_cos2"]) for x in r], yerr=[float(x["stderr_cos2"]) for x in r], fmt="o-", color="#ee6677")
    ax[1].axhline(1 / 3, color="k", ls="--", lw=0.8, label="isotropic 1/3")
    ax[1].axhline(0.75, color="gray", ls=":", lw=0.8, label="criterion at mu=0.95")
    ax[1].set_xlabel("satellite_alignment_strength mu")
    ax[1].set_ylabel("mean |cos|^2 with radial direction")
    ax[1].legend(fontsize=7)
    ax[1].set_title("Radial satellite alignment sweep")
    fig.tight_layout()
    fig.savefig(OUT / "central-and-radial-alignment.png", dpi=140)
    fig2, ax2 = plt.subplots(figsize=(6, 4))
    x = np.arange(len(n))
    ax2.bar(x - 0.2, [float(q["abs_dev_cos2_from_1_3"]) for q in n], 0.4, label="|<cos^2> - 1/3|", color="#4477aa")
    ax2.bar(x + 0.2, [float(q["abs_dev_abscos_from_1_2"]) for q in n], 0.4, label="|<|cos|> - 1/2|", color="#228833")
    ax2.axhline(0.015, color="k", ls="--", lw=0.8)
    ax2.set_xticks(x)
    ax2.set_xticklabels([q["population"] for q in n])
    ax2.set_ylabel("deviation from isotropic value (limit 0.015)")
    ax2.legend(fontsize=7)
    ax2.set_title("RandomAlignment null")
    fig2.tight_layout()
    fig2.savefig(OUT / "random-null.png", dpi=140)
    files = ["generator.json", "central-alignment.csv", "central-alignment-hist.csv", "central-determinism.json", "radial-alignment-sweep.csv", "random-null.csv",
             "validation-report.json", "central-and-radial-alignment.png", "random-null.png"]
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
    {"generate": generate, "central": central, "radial": radial, "randnull": randnull, "aggregate": aggregate, "render": render}[sys.argv[1]]()
