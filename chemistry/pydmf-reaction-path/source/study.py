"""PyDMF reaction-path study on analytical potentials (Mueller-Brown and a symmetric double well).

Energies passed to PyDMF are the analytical values divided by ENERGY_SCALE (treated as eV) so that
beta in 1/eV is of order one; reported energies are converted back to the standard analytical units.
"""
import csv
import hashlib
import json
import os
import sys
import tarfile
import time
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 2026
ENERGY_SCALE = 100.0
BETAS = (2.0, 5.0, 10.0)
NMOVES = (5, 9, 13)
MB_A = np.array([-200.0, -100.0, -170.0, 15.0])
MB_a = np.array([-1.0, -1.0, -6.5, 0.7])
MB_b = np.array([0.0, 0.0, 11.0, 0.6])
MB_c = np.array([-10.0, -10.0, -6.5, 0.7])
MB_x0 = np.array([1.0, 0.0, -0.5, -1.0])
MB_y0 = np.array([0.0, 0.5, 1.5, 1.0])
MB_START = (-0.558223, 1.441726)
MB_END = (0.623499, 0.028038)


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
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


def write_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def read_json(name):
    return json.loads(locate(name).read_text())


# ---------------------------------------------------------------- potentials
def mb_energy(x, y):
    dx, dy = x - MB_x0, y - MB_y0
    return float(np.sum(MB_A * np.exp(MB_a * dx * dx + MB_b * dx * dy + MB_c * dy * dy)))


def mb_grad(x, y):
    dx, dy = x - MB_x0, y - MB_y0
    e = MB_A * np.exp(MB_a * dx * dx + MB_b * dx * dy + MB_c * dy * dy)
    return np.array([np.sum(e * (2 * MB_a * dx + MB_b * dy)), np.sum(e * (MB_b * dx + 2 * MB_c * dy))])


def dw_energy(x, y):
    return float((x * x - 1.0) ** 2 + 2.0 * y * y)


def dw_grad(x, y):
    return np.array([4.0 * x * (x * x - 1.0), 4.0 * y])


def numeric_hessian(grad, p, h=1e-5):
    p = np.asarray(p, dtype=float)
    hess = np.zeros((2, 2))
    for i in range(2):
        step = np.zeros(2)
        step[i] = h
        hess[:, i] = (grad(*(p + step)) - grad(*(p - step))) / (2 * h)
    return 0.5 * (hess + hess.T)


def newton_stationary(grad, p0, iterations=60):
    p = np.asarray(p0, dtype=float)
    for _ in range(iterations):
        g = grad(*p)
        if np.linalg.norm(g) < 1e-12:
            break
        p = p - np.linalg.solve(numeric_hessian(grad, p), g)
    return p


def classify(grad, p):
    hess = numeric_hessian(grad, p)
    return np.linalg.eigvalsh(hess)


MODELS = {
    "muller-brown": (mb_energy, mb_grad),
    "double-well": (dw_energy, dw_grad),
}


def make_calculator(model):
    from ase.calculators.calculator import Calculator, all_changes

    energy, grad = MODELS[model]

    class Surface2D(Calculator):
        implemented_properties = ["energy", "forces"]

        def calculate(self, atoms=None, properties=("energy",), system_changes=all_changes):
            super().calculate(atoms, properties, system_changes)
            x, y = self.atoms.positions[0][:2]
            self.results["energy"] = energy(x, y) / ENERGY_SCALE
            g = grad(x, y) / ENERGY_SCALE
            self.results["forces"] = np.array([[-g[0], -g[1], 0.0]])

    return Surface2D()


def run_dmf(model, waypoints, beta, nmove, tol="tight", nsegs=4):
    """Run PyDMF between waypoints; return the path sampled densely and the optimizer record."""
    from ase import Atoms
    from dmf import DirectMaxFlux, interpolate

    images = [Atoms("H", positions=[[x, y, 0.0]]) for x, y in waypoints]
    for image in images:
        image.calc = make_calculator(model)
    t0 = time.perf_counter()
    mxflx = DirectMaxFlux(images, nmove=nmove, nsegs=nsegs, update_teval=True, beta=beta,
                          remove_rotation_and_translation=False, parallel=False,
                          calc_factory=lambda i: make_calculator(model))
    mxflx.add_ipopt_options({"output_file": f"/tmp/pathopt-{os.getpid()}.out"})  # keep IPOPT's log file out of the shared workspace
    _, info = mxflx.solve(tol=tol)
    elapsed = time.perf_counter() - t0
    ts = np.linspace(0.0, 1.0, 201)
    path = dense_path(mxflx, ts)
    return mxflx, path, info, elapsed


def dense_path(mxflx, ts):
    rows = []
    for t in ts:
        rows.append(np.asarray(mxflx.get_positions(t=np.array([t])))[0][0][:2])
    return np.array(rows)


def summarize(model, path):
    energy, grad = MODELS[model]
    e = np.array([energy(x, y) for x, y in path])
    k = int(np.argmax(e))
    refined = newton_stationary(grad, path[k])
    eig = classify(grad, refined)
    length = float(np.sum(np.hypot(*np.diff(path, axis=0).T)))
    return {"max_index": k, "max_point": path[k].tolist(), "max_energy": float(e[k]),
            "reactant_energy": float(e[0]), "barrier_dmf": float(e[k] - e[0]),
            "refined_saddle": refined.tolist(), "refined_energy": energy(*refined),
            "refined_gradient_norm": float(np.linalg.norm(grad(*refined))),
            "hessian_eigenvalues": eig.tolist(), "negative_eigenvalues": int(np.sum(eig < 0)),
            "path_length": length, "finite": bool(np.all(np.isfinite(path)) and np.all(np.isfinite(e)))}, e


# ----------------------------------------------------------------- activities
def setup():
    refs = {}
    for name, guess in (("saddle_high", (-0.822, 0.624)), ("saddle_low", (0.212, 0.293))):
        p = newton_stationary(mb_grad, guess)
        refs[name] = {"point": p.tolist(), "energy": mb_energy(*p), "hessian_eigenvalues": classify(mb_grad, p).tolist()}
    for name, guess in (("minimum_reactant", MB_START), ("minimum_intermediate", (-0.05, 0.467)), ("minimum_product", MB_END)):
        p = newton_stationary(mb_grad, guess)
        refs[name] = {"point": p.tolist(), "energy": mb_energy(*p), "hessian_eigenvalues": classify(mb_grad, p).tolist()}
    write_json("potentials.json", {
        "seed": SEED, "energy_scale_for_dmf": ENERGY_SCALE, "data_origin": "analytical, no measured data",
        "muller_brown": {"A": MB_A.tolist(), "a": MB_a.tolist(), "b": MB_b.tolist(), "c": MB_c.tolist(),
                         "x0": MB_x0.tolist(), "y0": MB_y0.tolist(), "reference_stationary_points": refs},
        "double_well": {"formula": "(x^2 - 1)^2 + 2 y^2", "minima": [[-1.0, 0.0], [1.0, 0.0]],
                        "exact_saddle": [0.0, 0.0], "exact_saddle_energy": 1.0},
        "betas": list(BETAS), "nmoves": list(NMOVES)})
    write_csv("endpoints.csv", ["surface", "role", "x", "y"], [
        ["muller-brown", "reactant", *refs["minimum_reactant"]["point"]],
        ["muller-brown", "product", *refs["minimum_product"]["point"]],
        ["double-well", "reactant", -1.0, 0.0], ["double-well", "product", 1.0, 0.0]])


def branch_muller_brown():
    refs = read_json("potentials.json")["muller_brown"]["reference_stationary_points"]
    start, end = refs["minimum_reactant"]["point"], refs["minimum_product"]["point"]
    t0 = time.perf_counter()
    _m, path, info, elapsed = run_dmf("muller-brown", [start, end], beta=10.0, nmove=9)
    summary, energy = summarize("muller-brown", path)
    ref = refs["saddle_high"]
    summary["reference_saddle"] = ref["point"]
    summary["reference_energy"] = ref["energy"]
    summary["distance_to_reference"] = float(np.hypot(summary["refined_saddle"][0] - ref["point"][0], summary["refined_saddle"][1] - ref["point"][1]))
    summary["energy_difference_to_reference"] = float(summary["refined_energy"] - ref["energy"])
    summary["dmf_point_distance_to_reference"] = float(np.hypot(summary["max_point"][0] - ref["point"][0], summary["max_point"][1] - ref["point"][1]))
    summary["beta"], summary["nmove"] = 10.0, 9
    summary["ipopt_status"] = int(info["status"])
    write_json("muller-brown-saddle.json", summary)
    write_csv("muller-brown-path.csv", ["s", "x", "y", "energy"], [[f"{t:.6f}", f"{x:.9f}", f"{y:.9f}", f"{e:.9f}"] for t, (x, y), e in zip(np.linspace(0, 1, len(path)), path, energy)])
    write_csv("timings-muller-brown.csv", ["activity", "seconds"], [["dmf_solve", f"{elapsed:.6f}"], ["branch_total", f"{time.perf_counter() - t0:.6f}"]])


def branch_sweep():
    refs = read_json("potentials.json")["muller_brown"]["reference_stationary_points"]
    start, end = refs["minimum_reactant"]["point"], refs["minimum_product"]["point"]
    rows, timing = [], []
    for beta in BETAS:
        for nmove in NMOVES:
            _m, path, info, elapsed = run_dmf("muller-brown", [start, end], beta=beta, nmove=nmove)
            s, _e = summarize("muller-brown", path)
            rows.append([beta, nmove, f"{s['barrier_dmf']:.9f}", f"{s['max_point'][0]:.9f}", f"{s['max_point'][1]:.9f}",
                         f"{s['refined_energy'] - s['reactant_energy']:.9f}", f"{s['refined_saddle'][0]:.9f}", f"{s['refined_saddle'][1]:.9f}",
                         f"{s['path_length']:.9f}", int(info["status"]), int(s["finite"])])
            timing.append([beta, nmove, f"{elapsed:.6f}"])
    write_csv("beta-node-sweep.csv", ["beta", "nmove", "barrier_dmf_max_image", "max_image_x", "max_image_y", "barrier_refined_saddle",
                                      "refined_x", "refined_y", "path_length", "ipopt_status", "finite"], rows)
    write_csv("timings-sweep.csv", ["beta", "nmove", "seconds"], timing)


def branch_double_well():
    t0 = time.perf_counter()
    _m, path, info, elapsed = run_dmf("double-well", [(-1.0, 0.0), (0.0, 0.5), (1.0, 0.0)], beta=10.0, nmove=9)
    s, energy = summarize("double-well", path)
    s["beta"], s["nmove"] = 10.0, 9
    s["max_abs_y"] = float(np.max(np.abs(path[:, 1])))
    s["dmf_image_saddle_error"] = float(np.hypot(*s["max_point"]))
    s["refined_saddle_error"] = float(np.hypot(*s["refined_saddle"]))
    s["barrier_error_refined"] = float(abs(s["refined_energy"] - 1.0))
    s["barrier_error_dmf_image"] = float(abs(s["max_energy"] - 1.0))
    s["ipopt_status"] = int(info["status"])
    _m2, path2, info2, elapsed2 = run_dmf("double-well", [(-1.0, 0.0), (0.0, 0.5), (1.0, 0.0)], beta=10.0, nmove=13, tol=1e-3, nsegs=8)
    s2, _e2 = summarize("double-well", path2)
    s["supplementary_tight_tolerance"] = {"dual_inf_tol": 1e-3, "nsegs": 8, "nmove": 13, "max_abs_y": float(np.max(np.abs(path2[:, 1]))),
                                           "dmf_image_saddle_error": float(np.hypot(*s2["max_point"])), "barrier_error_dmf_image": float(abs(s2["max_energy"] - 1.0)),
                                           "ipopt_status": int(info2["status"])}
    write_csv("double-well-path-supplementary.csv", ["s", "x", "y"], [[f"{t:.6f}", f"{x:.9f}", f"{y:.9f}"] for t, (x, y) in zip(np.linspace(0, 1, len(path2)), path2)])
    write_json("double-well-null.json", s)
    write_csv("double-well-path.csv", ["s", "x", "y", "energy"], [[f"{t:.6f}", f"{x:.9f}", f"{y:.9f}", f"{e:.9f}"] for t, (x, y), e in zip(np.linspace(0, 1, len(path)), path, energy)])
    write_csv("timings-double-well.csv", ["activity", "seconds"], [["dmf_solve", f"{elapsed:.6f}"], ["dmf_solve_supplementary", f"{elapsed2:.6f}"], ["branch_total", f"{time.perf_counter() - t0:.6f}"]])


def aggregate():
    mb = read_json("muller-brown-saddle.json")
    dw = read_json("double-well-null.json")
    sweep = read_csv("beta-node-sweep.csv")
    sw = {(float(r["beta"]), int(r["nmove"])): r for r in sweep}
    d_raw = abs(float(sw[(10.0, 13)]["barrier_dmf_max_image"]) - float(sw[(10.0, 9)]["barrier_dmf_max_image"]))
    d_ref = abs(float(sw[(10.0, 13)]["barrier_refined_saddle"]) - float(sw[(10.0, 9)]["barrier_refined_saddle"]))
    checks = [
        ("A1_refined_saddle_within_1e-2_of_reference", mb["distance_to_reference"] <= 1e-2, f"distance {mb['distance_to_reference']:.3e}"),
        ("A2_saddle_energy_within_0.5", abs(mb["energy_difference_to_reference"]) <= 0.5, f"energy difference {mb['energy_difference_to_reference']:.3e}"),
        ("A3_gradient_norm_le_1e-3", mb["refined_gradient_norm"] <= 1e-3, f"gradient norm {mb['refined_gradient_norm']:.3e}"),
        ("A4_exactly_one_negative_hessian_eigenvalue", mb["negative_eigenvalues"] == 1, f"eigenvalues {mb['hessian_eigenvalues']}"),
        ("B1_barrier_stable_N13_vs_N9_le_0.25_dmf_estimate", d_raw <= 0.25, f"|dE(13)-dE(9)| = {d_raw:.4f} at beta 10 (max-image barrier)"),
        ("B2_all_sweep_outputs_finite", all(r["finite"] == "1" for r in sweep), f"{len(sweep)} (beta, N) runs"),
        ("C1_double_well_saddle_xy_le_1e-4", dw["refined_saddle_error"] <= 1e-4 and all(abs(v) <= 1e-4 for v in dw["refined_saddle"]), f"refined saddle {dw['refined_saddle']}"),
        ("C2_double_well_barrier_error_le_1e-4", dw["barrier_error_refined"] <= 1e-4, f"barrier error {dw['barrier_error_refined']:.3e}"),
        ("C3_double_well_path_transverse_le_1e-4", dw["max_abs_y"] <= 1e-4, f"max |y(s)| = {dw['max_abs_y']:.3e}"),
    ]
    write_csv("validation.csv", ["criterion", "passed", "detail"], [[n, int(bool(ok)), d] for n, ok, d in checks])
    report = {"seed": SEED, "all_criteria_passed": all(ok for _, ok, d in checks),
              "criteria": [{"name": n, "passed": bool(ok), "detail": d} for n, ok, d in checks],
              "supplementary": {"barrier_stability_refined_saddle_N13_vs_N9": d_ref,
                                "double_well_max_image_saddle_error": dw["dmf_image_saddle_error"],
                                "double_well_max_image_barrier_error": dw["barrier_error_dmf_image"],
                                "double_well_supplementary_tight_tolerance": dw["supplementary_tight_tolerance"],
                                "muller_brown_max_image_distance_to_reference": mb["dmf_point_distance_to_reference"]},
              "sha256": {n: sha256(locate(n)) for n in ("muller-brown-path.csv", "beta-node-sweep.csv", "double-well-path.csv", "muller-brown-saddle.json", "double-well-null.json", "potentials.json")}}
    write_json("validation-report.json", report)
    print("criteria passed:", report["all_criteria_passed"])


BUNDLE = ("potentials.json", "endpoints.csv", "muller-brown-saddle.json", "muller-brown-path.csv", "timings-muller-brown.csv",
          "beta-node-sweep.csv", "timings-sweep.csv", "double-well-null.json", "double-well-path.csv", "timings-double-well.csv",
          "validation.csv", "validation-report.json", "double-well-path-supplementary.csv")


def render():
    import matplotlib.pyplot as plt

    pot = read_json("potentials.json")["muller_brown"]["reference_stationary_points"]
    mbp = np.array([[float(r["x"]), float(r["y"]), float(r["energy"])] for r in read_csv("muller-brown-path.csv")])
    mb = read_json("muller-brown-saddle.json")
    gx, gy = np.meshgrid(np.linspace(-1.6, 1.2, 280), np.linspace(-0.4, 2.2, 260))
    gz = np.vectorize(mb_energy)(gx, gy)
    fig, ax = plt.subplots(figsize=(7, 6))
    cs = ax.contourf(gx, gy, np.minimum(gz, 60.0), levels=40, cmap="viridis")
    ax.contour(gx, gy, np.minimum(gz, 60.0), levels=20, colors="white", linewidths=0.3)
    fig.colorbar(cs, ax=ax, label="potential energy (analytical units, clipped at 60)")
    ax.plot(mbp[:, 0], mbp[:, 1], "r-", lw=2, label="PyDMF path (beta 10, 9 movable images)")
    ax.plot(*mb["refined_saddle"], "w*", ms=14, mec="k", label="refined saddle")
    ax.plot(*pot["saddle_high"]["point"], "yo", ms=7, mec="k", label="reference saddle")
    for k in ("minimum_reactant", "minimum_intermediate", "minimum_product"):
        ax.plot(*pot[k]["point"], "ks", ms=6)
    ax.set_xlabel("x"); ax.set_ylabel("y"); ax.set_title("Analytical Mueller-Brown surface and optimized reaction path")
    ax.legend(loc="upper right", fontsize=7)
    fig.tight_layout(); fig.savefig(OUT / "muller-brown-reaction-path.png", dpi=140); plt.close(fig)

    sweep = read_csv("beta-node-sweep.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for beta, color in zip(BETAS, ("#4477aa", "#ee6677", "#228833")):
        sel = [r for r in sweep if float(r["beta"]) == beta]
        axes[0].plot([int(r["nmove"]) for r in sel], [float(r["barrier_dmf_max_image"]) for r in sel], "o-", color=color, label=f"beta {beta:g}")
        axes[1].plot([int(r["nmove"]) for r in sel], [float(r["path_length"]) for r in sel], "o-", color=color, label=f"beta {beta:g}")
    refined = float(sweep[0]["barrier_refined_saddle"])
    axes[0].axhline(refined, color="k", ls="--", lw=1, label="refined saddle barrier")
    axes[0].set_xlabel("movable images (nmove)"); axes[0].set_ylabel("barrier from highest image"); axes[0].set_title("Barrier estimate")
    axes[1].set_xlabel("movable images (nmove)"); axes[1].set_ylabel("path length"); axes[1].set_title("Path length")
    axes[0].legend(fontsize=7); axes[0].set_xticks(NMOVES); axes[1].set_xticks(NMOVES)
    fig.tight_layout(); fig.savefig(OUT / "beta-node-convergence.png", dpi=140); plt.close(fig)

    dw = np.array([[float(r["x"]), float(r["y"]), float(r["energy"])] for r in read_csv("double-well-path.csv")])
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    xs = np.linspace(-1.4, 1.4, 200)
    axes[0].plot(xs, (xs ** 2 - 1) ** 2, "k--", lw=1, label="exact profile at y = 0")
    axes[0].plot(dw[:, 0], dw[:, 2], "r-", label="PyDMF path")
    axes[0].set_xlabel("x"); axes[0].set_ylabel("V"); axes[0].set_title("Symmetric double-well profile"); axes[0].legend(fontsize=7)
    sup = np.array([[float(r["x"]), float(r["y"])] for r in read_csv("double-well-path-supplementary.csv")])
    axes[1].plot(dw[:, 0], np.abs(dw[:, 1]), "b-", label="default tolerance (checked)")
    axes[1].plot(sup[:, 0], np.abs(sup[:, 1]), "g-", label="supplementary: tolerance 1e-3, 8 segments, 13 images")
    axes[1].legend(fontsize=7)
    axes[1].set_yscale("symlog", linthresh=1e-8)
    axes[1].set_xlabel("x"); axes[1].set_ylabel("|y|"); axes[1].set_title("Transverse deviation from the exact path (y = 0)")
    fig.tight_layout(); fig.savefig(OUT / "double-well-null.png", dpi=140); plt.close(fig)

    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name)
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with open(locate(name), "rb") as handle:
                bundle.addfile(info, handle)


if __name__ == "__main__":
    {"setup": setup, "muller-brown": branch_muller_brown, "sweep": branch_sweep, "double-well": branch_double_well,
     "aggregate": aggregate, "render": render}[sys.argv[1]]()
