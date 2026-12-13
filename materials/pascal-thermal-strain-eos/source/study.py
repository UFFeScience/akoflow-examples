"""PASCal thermal-strain / equation-of-state study on deterministic SYNTHETIC lattice series (seed 42)."""
import csv
import hashlib
import json
import os
import sys
import tarfile
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 42
T = np.linspace(100.0, 500.0, 21)
P = np.linspace(0.0, 10.0, 21)
ALPHA_TRUE = np.array([30e-6, 8e-6, -12e-6])  # principal linear expansion coefficients, 1/K (one negative axis)
THETA_DEG = 25.0  # rotation of the principal frame about the unique axis b
CELL0 = (10.0, 8.0, 12.0, 90.0, 100.0, 90.0)  # a, b, c (A), alpha, beta, gamma (deg)
V0_TRUE, B0_TRUE, BP_TRUE = 1000.0, 20.0, 5.0  # A^3, GPa, dimensionless
EOS_AXIS_EXPONENTS = (1.2, 1.0, 0.8)
X_ERR_T, X_ERR_P = 0.01, 0.001
NOISE_T = 0.0  # lattice parameters are noise-free: the study measures method bias, not noise
FIT_KW = dict(eulerian_strain=False, finite_strain=False)  # infinitesimal Lagrangian strain


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as handle:
        return list(csv.DictReader(handle))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cell_matrix(a, b, c, al, be, ga):
    al, be, ga = np.radians([al, be, ga])
    v1 = np.array([a, 0.0, 0.0])
    v2 = np.array([b * np.cos(ga), b * np.sin(ga), 0.0])
    cx = c * np.cos(be)
    cy = c * (np.cos(al) - np.cos(be) * np.cos(ga)) / np.sin(ga)
    v3 = np.array([cx, cy, np.sqrt(c * c - cx * cx - cy * cy)])
    return np.array([v1, v2, v3])


def cell_params(m):
    a, b, c = (float(np.linalg.norm(v)) for v in m)

    def ang(u, v):
        return float(np.degrees(np.arccos(u @ v / np.linalg.norm(u) / np.linalg.norm(v))))

    return [a, b, c, ang(m[1], m[2]), ang(m[0], m[2]), ang(m[0], m[1])]


def bm3_pressure(v, v0, b0, bp):
    """Independent third-order Birch-Murnaghan P(V) used to plant the EOS series."""
    x = (v0 / v) ** (2.0 / 3.0)
    return 1.5 * b0 * (x ** 3.5 - x ** 2.5) * (1.0 + 0.75 * (bp - 4.0) * (x - 1.0))


def options(kind):
    from PASCal.options import Options, PASCalDataType

    if kind == "temperature":
        return Options(data_type=PASCalDataType.TEMPERATURE, **FIT_KW)
    return Options(data_type=PASCalDataType.PRESSURE)


# ----------------------------------------------------------------- activities
def generate():
    from scipy.optimize import brentq

    m0 = cell_matrix(*CELL0)
    th = np.radians(THETA_DEG)
    rot = np.array([[np.cos(th), 0, np.sin(th)], [0, 1, 0], [-np.sin(th), 0, np.cos(th)]])
    rows = []
    for t in T:
        f = rot @ np.diag(1.0 + ALPHA_TRUE * (t - T[0])) @ rot.T
        rows.append([f"{t:.6f}", X_ERR_T, *[f"{v:.12f}" for v in cell_params(m0 @ f.T)]])
    hdr = ["T_K", "T_err_K", "a", "b", "c", "alpha", "beta", "gamma"]
    write_csv("thermal_monoclinic.csv", hdr, rows)

    vols = [V0_TRUE if p == 0 else brentq(lambda v: bm3_pressure(v, V0_TRUE, B0_TRUE, BP_TRUE) - p,
                                          0.3 * V0_TRUE, V0_TRUE, xtol=1e-13) for p in P]
    a0, b0 = 10.0, 8.0
    c0 = V0_TRUE / (a0 * b0)
    rows = []
    for p, v in zip(P, vols):
        s = (v / V0_TRUE) ** (1.0 / 3.0)
        rows.append([f"{p:.6f}", X_ERR_P, f"{v:.12f}", *[f"{a0 * s ** EOS_AXIS_EXPONENTS[0]:.12f}",
                     f"{b0 * s ** EOS_AXIS_EXPONENTS[1]:.12f}", f"{c0 * s ** EOS_AXIS_EXPONENTS[2]:.12f}"], 90, 90, 90])
    write_csv("pressure_bm3.csv", ["P_GPa", "P_err_GPa", "V_A3", "a", "b", "c", "alpha", "beta", "gamma"], rows)

    rows = [[f"{t:.6f}", X_ERR_T, *CELL0] for t in T]
    write_csv("null_constant.csv", hdr, rows)
    truth = {"seed": SEED, "data_origin": "synthetic",
             "alpha_true_per_K": ALPHA_TRUE.tolist(), "principal_frame_rotation_deg": THETA_DEG,
             "cell0": list(CELL0), "V0_A3": V0_TRUE, "B0_GPa": B0_TRUE, "Bprime": BP_TRUE,
             "strain_definition": "infinitesimal Lagrangian", "n_points": 21}
    (OUT / "ground_truth.json").write_text(json.dumps(truth, indent=2, sort_keys=True) + "\n")
    write_csv("datasets.csv", ["file", "series", "points", "data_origin", "sha256"],
              [[n, s, 21, "synthetic", sha256(OUT / n)] for n, s in
               (("thermal_monoclinic.csv", "monoclinic thermal expansion with one negative axis"),
                ("pressure_bm3.csv", "third-order Birch-Murnaghan V(P)"),
                ("null_constant.csv", "constant lattice null"))])


def load_series(name):
    rows = read_csv(name)
    x = np.array([float(r[list(r)[0]]) for r in rows])
    err = np.array([float(r[list(r)[1]]) for r in rows])
    cells = np.array([[float(r[k]) for k in ("a", "b", "c", "alpha", "beta", "gamma")] for r in rows])
    return x, err, cells


def thermal():
    from PASCal.core import fit

    x, err, cells = load_series("thermal_monoclinic.csv")
    res = fit(x, err, cells, options("temperature"))
    pc = np.sort(np.asarray(res.principal_components, float)) * 1e-6  # 1/K
    truth = np.sort(ALPHA_TRUE)
    vol = float(res.named_coefficients["VolCoef"]) * 1e-6
    rows = [[i + 1, f"{truth[i]:.9e}", f"{pc[i]:.9e}", f"{abs(pc[i] - truth[i]) / abs(truth[i]):.9e}",
             int(np.sign(pc[i]) == np.sign(truth[i]))] for i in range(3)]
    write_csv("thermal-recovery.csv", ["axis_sorted", "alpha_true_per_K", "alpha_fit_per_K", "rel_error", "sign_ok"], rows)
    trace_rel = abs(vol - pc.sum()) / abs(vol)
    write_csv("thermal-trace.csv", ["alpha_V_fit_per_K", "sum_alpha_principal_per_K", "trace_rel_diff"],
              [[f"{vol:.9e}", f"{pc.sum():.9e}", f"{trace_rel:.9e}"]])
    strains = np.asarray(res.diagonal_strain)
    write_csv("thermal-strains.csv", ["T_K", "eps1", "eps2", "eps3"],
              [[f"{t:.6f}", *[f"{v:.12e}" for v in s]] for t, s in zip(x, strains)])
    ax = np.asarray(res.principal_axis_crys)
    write_csv("thermal-axes.csv", ["T_K", "axis", "a_comp", "b_comp", "c_comp"],
              [[f"{x[k]:.6f}", i + 1, *[f"{v:.9f}" for v in ax[k][i]]] for k in (0, len(x) - 1) for i in range(3)])


def eos():
    from PASCal.core import fit

    x, err, cells = load_series("pressure_bm3.csv")
    vols = np.array([float(r["V_A3"]) for r in read_csv("pressure_bm3.csv")])
    res = fit(x, err, cells, options("pressure"))
    v0 = np.asarray(res.named_coefficients["V0"], float)
    b0 = np.asarray(res.named_coefficients["B0"], float)
    bp = np.asarray(res.named_coefficients["BPrime"], float)
    names = ["birch_murnaghan_2nd", "birch_murnaghan_3rd"]
    rows = []
    for i, n in enumerate(names):
        pred = bm3_pressure(vols[1:], v0[i], b0[i], bp[i])
        ss_res = float(np.sum((x[1:] - pred) ** 2))
        ss_tot = float(np.sum((x[1:] - x[1:].mean()) ** 2))
        rows.append([n, f"{v0[i]:.9f}", f"{abs(v0[i] - V0_TRUE) / V0_TRUE:.9e}", f"{b0[i]:.9f}",
                     f"{abs(b0[i] - B0_TRUE) / B0_TRUE:.9e}", f"{bp[i]:.9f}", f"{1 - ss_res / ss_tot:.12f}"])
    write_csv("eos-recovery.csv", ["model", "V0_A3", "V0_rel_error", "B0_GPa", "B0_rel_error", "Bprime", "R2_P_of_V"], rows)
    comp = np.asarray(res.compressibility)
    write_csv("eos-compressibility.csv", ["P_GPa", "K1_TPa-1", "K2_TPa-1", "K3_TPa-1"],
              [[f"{p:.6f}", *[f"{v:.9e}" for v in comp[:, k]]] for k, p in enumerate(x)])
    write_csv("eos-curve.csv", ["P_GPa", "V_A3"], [[f"{p:.6f}", f"{v:.12f}"] for p, v in zip(x, vols)])


def null():
    from PASCal.core import fit

    x, err, cells = load_series("null_constant.csv")
    res = fit(x, err, cells, options("temperature"))
    strains = np.asarray(res.diagonal_strain)
    pc = np.asarray(res.principal_components, float) * 1e-6
    vol = float(res.named_coefficients["VolCoef"]) * 1e-6
    write_csv("null-summary.csv", ["max_abs_strain", "max_abs_alpha_per_K", "abs_alpha_V_per_K"],
              [[f"{np.abs(strains).max():.9e}", f"{np.abs(pc).max():.9e}", f"{abs(vol):.9e}"]])
    write_csv("null-strains.csv", ["T_K", "eps1", "eps2", "eps3"],
              [[f"{t:.6f}", *[f"{v:.12e}" for v in s]] for t, s in zip(x, strains)])


def aggregate():
    th = read_csv("thermal-recovery.csv")
    tr = read_csv("thermal-trace.csv")[0]
    eo = {r["model"]: r for r in read_csv("eos-recovery.csv")}
    nu = read_csv("null-summary.csv")[0]
    e3 = eo["birch_murnaghan_3rd"]
    errs = [float(r["rel_error"]) for r in th]
    checks = [
        ("A1_alpha_within_2pct_and_sign", max(errs) <= 0.02 and all(r["sign_ok"] == "1" for r in th),
         "relative errors " + ", ".join(f"{e:.4%}" for e in errs) + "; max-limit 2%"),
        ("A2_trace_invariant_1e-3", float(tr["trace_rel_diff"]) <= 1e-3,
         f"|alpha_V - sum alpha_i|/|alpha_V| = {float(tr['trace_rel_diff']):.3e} (limit 1e-3)"),
        ("B1_V0_within_0.1pct", float(e3["V0_rel_error"]) <= 1e-3, f"V0 rel error {float(e3['V0_rel_error']):.3e}"),
        ("B2_B0_within_2pct", float(e3["B0_rel_error"]) <= 0.02, f"B0 rel error {float(e3['B0_rel_error']):.3e}"),
        ("B3_R2_ge_0.999", float(e3["R2_P_of_V"]) >= 0.999, f"R2 {float(e3['R2_P_of_V']):.12f}"),
        ("C1_null_strain_1e-12", float(nu["max_abs_strain"]) <= 1e-12, f"max |strain| {float(nu['max_abs_strain']):.3e}"),
        ("C2_null_alpha_1e-10", float(nu["max_abs_alpha_per_K"]) <= 1e-10, f"max |alpha| {float(nu['max_abs_alpha_per_K']):.3e} 1/K"),
    ]
    write_csv("validation.csv", ["criterion", "passed", "detail"], [[n, int(ok), d] for n, ok, d in checks])
    report = {"seed": SEED, "all_criteria_passed": all(ok for _, ok, _ in checks),
              "criteria": [{"name": n, "passed": bool(ok), "detail": d} for n, ok, d in checks]}
    (OUT / "validation-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("criteria passed:", report["all_criteria_passed"])


BUNDLE = ("datasets.csv", "ground_truth.json", "thermal_monoclinic.csv", "pressure_bm3.csv", "null_constant.csv",
          "thermal-recovery.csv", "thermal-trace.csv", "thermal-strains.csv", "thermal-axes.csv",
          "eos-recovery.csv", "eos-compressibility.csv", "eos-curve.csv", "null-summary.csv", "null-strains.csv",
          "validation.csv", "validation-report.json")


def render():
    import matplotlib.pyplot as plt

    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name)
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with open(locate(name), "rb") as handle:
                bundle.addfile(info, handle)

    st = read_csv("thermal-strains.csv")
    t = np.array([float(r["T_K"]) for r in st])
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    for k, color in zip(("eps1", "eps2", "eps3"), ("#4477aa", "#228833", "#ee6677")):
        y = np.array([float(r[k]) for r in st]) * 100
        ax.plot(t, y, "o", ms=4, color=color, label=k + " (PASCal)")
    truth = np.sort(ALPHA_TRUE)
    for a, color in zip(truth, ("#ee6677", "#228833", "#4477aa")):
        ax.plot(t, a * (t - t[0]) * 100, "-", color=color, alpha=0.6, lw=1)
    ax.set_xlabel("T (K)")
    ax.set_ylabel("principal strain (%)")
    ax.set_title("Principal strains vs T, synthetic monoclinic series\n(lines: planted alpha_i * dT)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "principal_strains_vs_T.png", dpi=150)
    plt.close(fig)

    curve = read_csv("eos-curve.csv")
    p = np.array([float(r["P_GPa"]) for r in curve])
    v = np.array([float(r["V_A3"]) for r in curve])
    rec = {r["model"]: r for r in read_csv("eos-recovery.csv")}
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.4))
    axes[0].plot(p, v, "ko", ms=4, label="synthetic V(P)")
    vv = np.linspace(v.min(), v.max(), 300)
    for name, color in (("birch_murnaghan_2nd", "#ee6677"), ("birch_murnaghan_3rd", "#4477aa")):
        r = rec[name]
        axes[0].plot(bm3_pressure(vv, float(r["V0_A3"]), float(r["B0_GPa"]), float(r["Bprime"])), vv, "-",
                     color=color, label=name.replace("birch_murnaghan_", "BM") + f" B0={float(r['B0_GPa']):.2f}")
    axes[0].set_xlabel("P (GPa)")
    axes[0].set_ylabel("V (A^3)")
    axes[0].legend(fontsize=8)
    axes[0].set_title("Birch-Murnaghan fits (synthetic)")
    for name, color in (("birch_murnaghan_2nd", "#ee6677"), ("birch_murnaghan_3rd", "#4477aa")):
        r = rec[name]
        axes[1].plot(p[1:], bm3_pressure(v[1:], float(r["V0_A3"]), float(r["B0_GPa"]), float(r["Bprime"])) - p[1:],
                     "o-", ms=3, color=color, label=name.replace("birch_murnaghan_", "BM"))
    axes[1].set_xlabel("P (GPa)")
    axes[1].set_ylabel("P_fit(V) - P (GPa)")
    axes[1].set_title("Residuals")
    axes[1].legend(fontsize=8)
    axes[1].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "eos_birch_murnaghan_fit.png", dpi=150)
    plt.close(fig)

    ns = read_csv("null-strains.csv")
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    for k in ("eps1", "eps2", "eps3"):
        ax.plot([float(r["T_K"]) for r in ns], [float(r[k]) for r in ns], "o-", ms=3, label=k)
    ax.set_ylim(-1e-12, 1e-12)
    ax.axhline(1e-12, color="gray", ls="--", lw=0.8)
    ax.axhline(-1e-12, color="gray", ls="--", lw=0.8)
    ax.set_xlabel("T (K)")
    ax.set_ylabel("principal strain")
    ax.set_title("Constant-lattice null control (synthetic); dashed = 1e-12 limit")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "null_invariance_check.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    {"generate": generate, "thermal": thermal, "eos": eos, "null-control": null,
     "aggregate": aggregate, "render": render}[sys.argv[1]]()
