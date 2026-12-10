"""parsnip-cif lattice parsing study. All CIF files are deterministic synthetic crystals written by this workflow."""
import csv
import hashlib
import json
import math
import os
import sys
import tarfile
import time
from pathlib import Path

import numpy as np
from parsnip import CifFile

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
A_BRAVAIS = 4.0
SWEEP = (3.0, 3.5, 4.0, 4.5, 5.0, 5.5)
SYSTEMS = {  # name: (space group H-M, Z, analytic d_min / a, explicit fractional positions for the P1 twin)
    "SC": ("P m -3 m", 1, 1.0, [(0, 0, 0)]),
    "BCC": ("I m -3 m", 2, math.sqrt(3) / 2, [(0, 0, 0), (0.5, 0.5, 0.5)]),
    "FCC": ("F m -3 m", 4, math.sqrt(2) / 2, [(0, 0, 0), (0, 0.5, 0.5), (0.5, 0, 0.5), (0.5, 0.5, 0)]),
}
BUNDLE = ("bravais_benchmark.csv", "lattice_sweep.csv", "null_control.json", "validation_report.json", "cif_manifest.json")
TOL = {"A": 1e-10, "B": 1e-10, "C": 1e-12}


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as handle:
        return list(csv.DictReader(handle))


def cif_text(title, a, group, positions, symmetric):
    lines = [f"data_{title}", "_cell_length_a %.10f" % a, "_cell_length_b %.10f" % a, "_cell_length_c %.10f" % a,
             "_cell_angle_alpha 90.0", "_cell_angle_beta 90.0", "_cell_angle_gamma 90.0"]
    if symmetric:
        lines.append('_symmetry_space_group_name_H-M "%s"' % group)
    lines += ["loop_", "_atom_site_label", "_atom_site_type_symbol", "_atom_site_fract_x", "_atom_site_fract_y", "_atom_site_fract_z"]
    for i, (x, y, z) in enumerate(positions):
        lines.append(f"Xx{i} Xx {x} {y} {z}")
    return "\n".join(lines) + "\n"


def generate():
    files = {}
    for name, (group, _z, _r, pos) in SYSTEMS.items():
        files[f"{name.lower()}.cif"] = cif_text(name, A_BRAVAIS, group, pos[:1], True)
        files[f"{name.lower()}_p1.cif"] = cif_text(name + "_P1", A_BRAVAIS, group, pos, False)
    for a in SWEEP:
        files[f"fcc_a{a:.1f}.cif"] = cif_text(f"FCC_a{a:.1f}", a, "F m -3 m", SYSTEMS["FCC"][3][:1], True)
    files["null_unit_cube.cif"] = cif_text("null_unit_cube", 1.0, "P 1", [(0, 0, 0)], False)
    manifest = {}
    for name, text in sorted(files.items()):
        (OUT / name).write_text(text)
        manifest[name] = sha256(OUT / name)
    (OUT / "cif_manifest.json").write_text(json.dumps({"synthetic": True, "license": "CC0-1.0", "files": manifest}, indent=2, sort_keys=True) + "\n")


def parse(name):
    t0 = time.perf_counter()
    cif = CifFile(str(locate(name)))
    cell = cif.read_cell_params()
    lat = np.asarray(cif.lattice_vectors, dtype=float)
    volume = abs(float(np.linalg.det(lat)))
    if cif.symops is not None and len(cif.symops) > 1:
        frac = np.asarray(cif.build_unit_cell(), dtype=float).reshape(-1, 3)
    else:
        frac = np.array([[float(v) for v in row] for row in zip(*[cif.get_from_loops([k]).ravel() for k in
                        ("_atom_site_fract_x", "_atom_site_fract_y", "_atom_site_fract_z")])])
    frac = np.unique(np.round(frac % 1.0, 9) % 1.0, axis=0)
    cart = frac @ lat
    best = float("inf")
    shifts = [np.array([i, j, k]) @ lat for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)]
    for i in range(len(cart)):
        for j in range(len(cart)):
            for s in shifts:
                d = float(np.linalg.norm(cart[j] + s - cart[i]))
                if d > 1e-9:
                    best = min(best, d)
    return {"cell": [float(v) for v in cell], "Z": int(len(frac)), "volume": volume, "dmin": best,
            "frac": frac, "seconds": time.perf_counter() - t0}


def rel(x, ref):
    return abs(x - ref) / abs(ref)


def bravais():
    rows, timing = [], []
    for name, (_g, z, ratio, _p) in SYSTEMS.items():
        for variant, fname in (("symmetry", f"{name.lower()}.cif"), ("p1", f"{name.lower()}_p1.cif")):
            r = parse(fname)
            a = A_BRAVAIS
            cell_err = max(abs(r["cell"][i] - (a if i < 3 else 90.0)) for i in range(6))
            rows.append([name, variant, z, r["Z"], f"{r['volume']:.12e}", f"{a**3:.12e}", f"{rel(r['volume'], a**3):.3e}",
                         f"{r['dmin']:.12e}", f"{ratio * a:.12e}", f"{rel(r['dmin'], ratio * a):.3e}", f"{cell_err:.3e}"])
            timing.append([name, variant, f"{r['seconds']:.6f}"])
    write_csv("bravais_benchmark.csv", ["structure", "variant", "Z_expected", "Z_parsed", "volume", "volume_expected",
              "volume_rel_error", "dmin", "dmin_expected", "dmin_rel_error", "max_cell_abs_error"], rows)
    write_csv("timings-bravais.csv", ["structure", "variant", "seconds"], timing)


def sweep():
    rows, timing = [], []
    for a in SWEEP:
        r = parse(f"fcc_a{a:.1f}.cif")
        rows.append([f"{a:.1f}", r["Z"], f"{r['volume']:.12e}", f"{r['volume'] / a**3:.12f}", f"{rel(r['volume'] / a**3, 1.0):.3e}",
                     f"{r['dmin']:.12e}", f"{r['dmin'] / a:.12f}", f"{rel(r['dmin'] / a, 1 / math.sqrt(2)):.3e}"])
        timing.append([f"{a:.1f}", f"{r['seconds']:.6f}"])
    write_csv("lattice_sweep.csv", ["a_angstrom", "Z", "volume", "volume_over_a3", "volume_ratio_rel_error", "dmin",
              "dmin_over_a", "dmin_ratio_rel_error"], rows)
    write_csv("timings-sweep.csv", ["a_angstrom", "seconds"], timing)


def null():
    r = parse("null_unit_cube.cif")
    norm = float(np.linalg.norm(r["frac"][0]))
    result = {"Z": r["Z"], "volume": r["volume"], "volume_abs_error": abs(r["volume"] - 1.0), "fractional_norm": norm,
              "cell": r["cell"], "dmin_self_image": r["dmin"]}
    (OUT / "null_control.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    write_csv("timings-null.csv", ["file", "seconds"], [["null_unit_cube.cif", f"{r['seconds']:.6f}"]])


def aggregate():
    brav, sw = read_csv("bravais_benchmark.csv"), read_csv("lattice_sweep.csv")
    nul = json.load(open(locate("null_control.json")))
    checks = {
        "A_atom_count_exact": all(int(r["Z_expected"]) == int(r["Z_parsed"]) for r in brav),
        "A_volume_rel_error_le_1e-10": max(float(r["volume_rel_error"]) for r in brav) <= TOL["A"],
        "A_dmin_rel_error_le_1e-10": max(float(r["dmin_rel_error"]) for r in brav) <= TOL["A"],
        "B_volume_over_a3_within_1e-10": max(float(r["volume_ratio_rel_error"]) for r in sw) <= TOL["B"],
        "B_dmin_over_a_within_1e-10": max(float(r["dmin_ratio_rel_error"]) for r in sw) <= TOL["B"],
        "C_Z_equals_1": nul["Z"] == 1,
        "C_volume_within_1e-12": nul["volume_abs_error"] <= TOL["C"],
        "C_fractional_norm_le_1e-12": nul["fractional_norm"] <= TOL["C"],
    }
    manifest = json.load(open(locate("cif_manifest.json")))
    ok = all(sha256(locate(n)) == h for n, h in manifest["files"].items())
    checks["cif_inputs_match_manifest_sha256"] = ok
    report = {"synthetic_data": True, "parsnip_cif": "1.0.0", "checks": checks, "all_passed": all(checks.values()),
              "max_errors": {"A_volume": max(float(r["volume_rel_error"]) for r in brav), "A_dmin": max(float(r["dmin_rel_error"]) for r in brav),
                             "B_volume_ratio": max(float(r["volume_ratio_rel_error"]) for r in sw), "B_dmin_ratio": max(float(r["dmin_ratio_rel_error"]) for r in sw),
                             "C_volume_abs": nul["volume_abs_error"], "C_fractional_norm": nul["fractional_norm"]},
              "note": "Bit-identical determinism across independent runs is checked outside the workflow by comparing SHA-256 of metric files."}
    (OUT / "validation_report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


def render():
    import matplotlib.pyplot as plt

    brav, sw = read_csv("bravais_benchmark.csv"), read_csv("lattice_sweep.csv")
    names = list(SYSTEMS)
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.4))
    x = np.arange(3)
    for k, (variant, color) in enumerate((("symmetry", "#4477aa"), ("p1", "#ee6677"))):
        sel = {r["structure"]: r for r in brav if r["variant"] == variant}
        axes[0].bar(x + (k - 0.5) * 0.35, [float(sel[n]["dmin"]) for n in names], 0.35, color=color, label=f"parsed ({variant} CIF)")
    axes[0].plot(x, [SYSTEMS[n][2] * A_BRAVAIS for n in names], "k_", ms=28, mew=2, label="analytical")
    axes[0].set_xticks(x, [f"{n} (Z={SYSTEMS[n][1]})" for n in names])
    axes[0].set_ylabel("nearest-neighbour distance (Å), a = 4 Å")
    axes[0].set_title("Parsed vs analytical d_min (synthetic CIFs)")
    axes[0].legend(fontsize=7)
    axes[1].bar(names, [max(float(r["volume_rel_error"]) for r in brav if r["structure"] == n) + 1e-18 for n in names], color="#228833")
    axes[1].set_yscale("log")
    axes[1].axhline(1e-10, color="k", ls="--", label="tolerance 1e-10")
    axes[1].set_ylabel("cell volume relative error")
    axes[1].set_title("Cell volume error by lattice")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(OUT / "bravais_geometry_validation.png", dpi=150)
    plt.close(fig)

    a = np.array([float(r["a_angstrom"]) for r in sw])
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.4))
    axes[0].plot(a, [float(r["volume"]) for r in sw], "o", color="#4477aa", label="parsed")
    axes[0].plot(a, a**3, "k-", lw=1, label="a³")
    axes[0].set_xlabel("lattice parameter a (Å)")
    axes[0].set_ylabel("cell volume (Å³)")
    axes[0].legend()
    axes[0].set_title("FCC volume scaling (synthetic CIFs)")
    axes[1].plot(a, [float(r["dmin"]) for r in sw], "o", color="#ee6677", label="parsed")
    axes[1].plot(a, a / math.sqrt(2), "k-", lw=1, label="a/√2")
    axes[1].set_xlabel("lattice parameter a (Å)")
    axes[1].set_ylabel("nearest-neighbour distance (Å)")
    axes[1].legend()
    axes[1].set_title("FCC nearest-neighbour scaling")
    fig.tight_layout()
    fig.savefig(OUT / "fcc_lattice_scaling.png", dpi=150)
    plt.close(fig)

    # Domain illustration: parsed unit cells (atoms re-read from the CIFs by parsnip-cif).
    fig = plt.figure(figsize=(10.4, 3.8))
    for k, name in enumerate(names):
        ax = fig.add_subplot(1, 3, k + 1, projection="3d")
        r = parse(f"{name.lower()}.cif")
        corners = [(i, j, l) for i in (0, 1) for j in (0, 1) for l in (0, 1)]
        for p in corners:
            for q in corners:
                if sum(abs(p[i] - q[i]) for i in range(3)) == 1 and p < q:
                    ax.plot(*zip(p, q), color="#999999", lw=0.8)
        pts = np.array(r["frac"])
        # replicate atoms on the unit-cell boundary to show the periodic cell
        shown = {tuple(np.round(((p + np.array(s)) % 1.0 if False else p + np.array(s)), 6)) for p in pts for s in
                 [(i, j, l) for i in (0, 1) for j in (0, 1) for l in (0, 1)] if (np.all((p + np.array(s)) <= 1.0 + 1e-9))}
        shown = np.array(sorted(shown))
        ax.scatter(shown[:, 0], shown[:, 1], shown[:, 2], s=70, color=["#4477aa", "#ee6677", "#228833"][k], depthshade=True)
        ax.set_title(f"{name}: Z = {r['Z']}, {len(shown)} atoms drawn")
        ax.set_xticks([0, 1]); ax.set_yticks([0, 1]); ax.set_zticks([0, 1])
        ax.set_box_aspect((1, 1, 1))
    fig.suptitle("Unit cells recovered by parsnip-cif from synthetic CIFs (a = 4 Å)")
    fig.tight_layout()
    fig.savefig(OUT / "crystal-unit-cells.png", dpi=150)
    plt.close(fig)

    cifs = sorted(p for p in ["sc.cif", "bcc.cif", "fcc.cif", "sc_p1.cif", "bcc_p1.cif", "fcc_p1.cif", "null_unit_cube.cif"] + [f"fcc_a{v:.1f}.cif" for v in SWEEP])
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE + tuple(cifs) + ("timings-bravais.csv", "timings-sweep.csv", "timings-null.csv")):
            info = bundle.gettarinfo(str(locate(name)), arcname=name)
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with open(locate(name), "rb") as handle:
                bundle.addfile(info, handle)


if __name__ == "__main__":
    {"generate": generate, "bravais": bravais, "sweep": sweep, "null-control": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
