"""Haldane Chern insulator with tightbinder: topological benchmark, mass sweep, trivial nulls. Analytic and deterministic."""
import contextlib
import csv
import io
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
    "synthetic": True,
    "model": "Haldane honeycomb lattice, two bands, one filled",
    "t1": 1.0, "t2": 0.2, "phi_over_pi": 0.5,
    "critical_mass": "3 sqrt(3) t2 sin(phi)",
    "benchmark_mass_ratio": 0.2,
    "sweep_mass_ratio": [0.2, 0.6, 1.0, 1.4, 1.8],
    "null_mass_ratio": 2.0,
    "mesh": 30,
    "band_path": ["Gamma", "K", "M", "K'", "Gamma"], "band_points": 150,
    "wannier": {"number_of_points": 30, "full_BZ": True, "nk_subpath": 50, "refine_mesh": True},
    "diagnostic_start_offsets": {"uniform": 60, "fine_from": 0.44, "fine_to": 0.57, "fine_step": 0.002},
    "diagnostic_phase_map": {"mesh": 12, "phi_points": 41, "mass_points": 31, "mass_over_t2_max": 6.0},
}


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def spec():
    return json.loads(locate("model_spec.json").read_text())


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


def model(s, ratio, t2=None, phi=None):
    """Haldane model whose mass is `ratio` times the critical mass of the reference t2 and phi = pi/2."""
    from tightbinder.models import HaldaneModel
    return HaldaneModel(t1=s["t1"], t2=s["t2"] if t2 is None else t2, phi=np.pi * s["phi_over_pi"] if phi is None else phi,
                        m=ratio * 3 * np.sqrt(3) * s["t2"])


def berry_flux(m, n):
    """Fukui-Hatsugai-Suzuki flux of the lower band through each plaquette of an n x n mesh, and the energies at its corners."""
    b = np.asarray(m.reciprocal_basis)
    k = np.array([(i * b[0] + j * b[1]) / n for i in range(n + 1) for j in range(n + 1)])
    r = m.solve(k)
    u = r.eigen_states[:, :, 0].reshape(n + 1, n + 1, -1)
    link = lambda p, q: np.sum(p.conj() * q, axis=-1)
    a, c, d, e = u[:-1, :-1], u[1:, :-1], u[1:, 1:], u[:-1, 1:]
    return np.angle(link(a, c) * link(c, d) * link(d, e) * link(e, a)), r.eigen_energy


def gap(m, energies):
    b = np.asarray(m.reciprocal_basis)
    corners = m.solve([(b[0] - b[1]) / 3, -(b[0] - b[1]) / 3]).eigen_energy
    return float(min((energies[1] - energies[0]).min(), (corners[1] - corners[0]).min()))


def wannier(m, w, offset=None):
    """Package Wannier-centre flow: package Chern estimate, winding of the same flow, and the flow itself."""
    from tightbinder import topology
    extra = None if offset is None else np.asarray(m.reciprocal_basis)[1] * offset
    with contextlib.redirect_stdout(io.StringIO()):
        flow = topology.calculate_wannier_centre_flow(m, w["number_of_points"], full_BZ=w["full_BZ"], additional_k=extra,
                                                      nk_subpath=w["nk_subpath"], refine_mesh=w["refine_mesh"])
        estimate = float(topology.calculate_chern_number(flow))
    phase = np.unwrap(flow.sum(axis=1) * np.pi)
    return estimate, float((phase[-1] - phase[0]) / (2 * np.pi)), flow


def evaluate(label, m, s):
    flux, energies = berry_flux(m, s["mesh"])
    est, winding, flow = wannier(m, s["wannier"])
    scale = np.abs(flux).max()
    row = {"case": label, "t2": m.t2, "mass": m.m, "mass_over_critical": m.m / (3 * np.sqrt(3) * s["t2"]), "direct_gap": gap(m, energies),
           "chern_package": est, "chern_link": float(flux.sum() / (2 * np.pi)), "wannier_winding": winding,
           "berry_antisymmetry_residual": float(np.abs(flux + flux[::-1, ::-1]).max() / scale)}
    return row, flux, flow


def berry_rows(label, flux, m):
    b = np.asarray(m.reciprocal_basis)
    n = len(flux)
    area = abs(b[0, 0] * b[1, 1] - b[0, 1] * b[1, 0]) / n ** 2
    out = []
    for i in range(n):
        for j in range(n):
            k = ((i + 0.5) * b[0] + (j + 0.5) * b[1]) / n
            out.append({"case": label, "i": i, "j": j, "kx": k[0], "ky": k[1], "flux": flux[i, j], "berry_curvature": flux[i, j] / area})
    return out


def band_rows(label, m, s):
    b = np.asarray(m.reciprocal_basis)
    nodes = [np.zeros(3), (b[0] - b[1]) / 3, b[0] / 2, (2 * b[0] + b[1]) / 3, np.zeros(3)]
    length = np.concatenate([[0], np.cumsum([np.linalg.norm(q - p) for p, q in zip(nodes, nodes[1:])])])
    at = np.unique(np.concatenate([np.linspace(0, length[-1], s["band_points"] - 3), length[1:-1]]))
    k = np.array([[np.interp(d, length, [p[c] for p in nodes]) for c in range(3)] for d in at])
    e = m.solve(k).eigen_energy
    return [{"case": label, "path_length": d, "kx": q[0], "ky": q[1], "lower_band": lo, "upper_band": hi} for d, q, lo, hi in zip(at, k, e[0], e[1])]


def flow_rows(label, flow):
    return [{"case": label, "step": i, "wannier_centre": w} for i, w in enumerate(flow.sum(axis=1))]


def prepare():
    t0 = time.time()
    (OUT / "model_spec.json").write_text(json.dumps(SPEC, indent=1) + "\n")
    finish("prepare", t0)


def benchmark():
    from tightbinder.models import AgarwalaChern
    t0 = time.time()
    s = spec()
    m = model(s, s["benchmark_mass_ratio"])
    row, flux, flow = evaluate("topological", m, s)
    again = evaluate("topological", m, s)[0]
    row["repeat_identical"] = again == {k: v for k, v in row.items()}
    write_csv("benchmark_metrics.csv", [row])
    write_csv("benchmark_bands.csv", band_rows("topological", m, s))
    write_csv("benchmark_berry.csv", berry_rows("topological", flux, m))
    # Diagnostic: the same model, with the Wannier flow started elsewhere in the zone, for both signs of the flux phase.
    scan = []
    for sign in (1, -1):
        d = s["diagnostic_start_offsets"]
        uniform = [("uniform", i / d["uniform"]) for i in range(d["uniform"])]
        fine = [("fine", o) for o in np.arange(d["fine_from"], d["fine_to"], d["fine_step"])]
        for grid, o in uniform + fine:
            est, winding, f = wannier(model(s, s["benchmark_mass_ratio"], phi=sign * np.pi / 2), s["wannier"], o)
            scan.append({"grid": grid, "phi_over_pi": sign * 0.5, "start_offset": o, "chern_package": est, "wannier_winding": winding,
                         "first_centre": f.sum(axis=1)[0], "last_but_one_centre": f.sum(axis=1)[-2]})
    write_csv("diagnostic_start_offset.csv", scan)
    # Positive control: the model and settings of the package's own test_chern_number.
    ref = AgarwalaChern(m=-1)
    ref.initialize_hamiltonian()
    w = {**s["wannier"], "number_of_points": 10}
    est, winding, f = wannier(ref, w)
    write_csv("package_test_control.csv", [{"model": "AgarwalaChern(m=-1)", "chern_package": est, "upstream_expected": 0.9804999999999999, "wannier_winding": winding}])
    write_csv("benchmark_flow.csv", flow_rows("Haldane, 0.2 critical mass", flow) + flow_rows("AgarwalaChern(m=-1)", f))
    finish("benchmark", t0)


def sweep():
    t0 = time.time()
    s = spec()
    write_csv("mass_sweep.csv", [evaluate(f"mass ratio {r}", model(s, r), s)[0] for r in s["sweep_mass_ratio"]])
    c = s["diagnostic_phase_map"]
    from tightbinder.models import HaldaneModel
    rows = []
    for phi in np.linspace(-1, 1, c["phi_points"]):
        for mass in np.linspace(-1, 1, c["mass_points"]) * c["mass_over_t2_max"]:
            edge = 3 * np.sqrt(3) * np.sin(np.pi * phi)
            flux, _e = berry_flux(HaldaneModel(t1=s["t1"], t2=s["t2"], phi=np.pi * phi, m=mass * s["t2"]), c["mesh"])
            rows.append({"phi_over_pi": phi, "mass_over_t2": mass, "chern_link": float(flux.sum() / (2 * np.pi)),
                         "analytic_abs_chern": int(abs(mass) < abs(edge)), "on_boundary": bool(abs(abs(mass) - abs(edge)) < 1e-9)})
    write_csv("diagnostic_phase_map.csv", rows)
    finish("sweep", t0)


def null():
    t0 = time.time()
    s = spec()
    rows, bands, berry = [], [], []
    for label, t2 in (("trivial, 2 critical masses", None), ("trivial, t2 = 0", 0.0)):
        m = model(s, s["null_mass_ratio"], t2=t2)
        row, flux, _f = evaluate(label, m, s)
        rows.append(row)
        bands += band_rows(label, m, s)
        berry += berry_rows(label, flux, m)
    write_csv("null_metrics.csv", rows)
    write_csv("null_bands.csv", bands)
    write_csv("null_berry.csv", berry)
    finish("null", t0)


def aggregate():
    t0 = time.time()
    b, w, n = read_csv("benchmark_metrics.csv"), read_csv("mass_sweep.csv"), read_csv("null_metrics.csv")
    scan, control, pm = read_csv("diagnostic_start_offset.csv"), read_csv("package_test_control.csv")[0], read_csv("diagnostic_phase_map.csv")
    keys = ("direct_gap", "chern_package", "chern_link", "wannier_winding", "berry_antisymmetry_residual")
    summary = [{"section": sec, "case": r["case"], "mass_over_critical": r["mass_over_critical"], "metric": k, "value": r[k]}
               for sec, rows in (("benchmark", b), ("sweep", w), ("null", n)) for r in rows for k in keys]
    write_csv("summary_metrics.csv", summary)
    gaps = [float(r["direct_gap"]) for r in w]
    ratio = [round(float(r["mass_over_critical"]), 9) for r in w]
    at = ratio.index(1.0)
    by = {}
    for est in ("chern_package", "chern_link"):
        v = lambda r: abs(float(r[est]))
        by[est] = {"criterion_1_topological": {"abs_chern": v(b[0]), "passed": abs(v(b[0]) - 1) <= 0.05},
                   "criterion_2_trivial_null": {"abs_chern": [v(r) for r in n], "gaps": [float(r["direct_gap"]) for r in n],
                                                "passed": all(v(r) <= 0.05 and float(r["direct_gap"]) > 0.5 for r in n)},
                   "criterion_3_sweep_chern": {"abs_chern": dict(zip(map(str, ratio), [v(r) for r in w])),
                                               "passed": all(v(r) >= 0.95 if q < 1 else v(r) <= 0.05 for q, r in zip(ratio, w) if q != 1)}}
    inside = [r for r in pm if r["on_boundary"] == "False"]
    near = {(g, s): [(float(r["start_offset"]), float(r["chern_package"])) for r in scan if r["grid"] == g and float(r["phi_over_pi"]) == s]
            for g in ("uniform", "fine") for s in (0.5, -0.5)}
    report = {
        "synthetic_data": True, "estimates": by,
        "criterion_3_gap_closing": {"gaps": dict(zip(map(str, ratio), gaps)), "passed": gaps[at] < 0.05 and all(gaps[at] < g for i, g in enumerate(gaps) if i != at)},
        "criterion_4_outputs": {"finite_metrics": all(np.isfinite(float(r["value"])) for r in summary)},
        "criterion_5_operational": {"in_run_repeat_identical": b[0]["repeat_identical"] == "True", "one_vs_two_slots": "not measured"},
        "cross_check_winding_equals_link": all(abs(abs(float(r["wannier_winding"])) - abs(float(r["chern_link"]))) < 1e-6 for r in b + n + [r for q, r in zip(ratio, w) if q != 1]),
        "diagnostics_not_criteria": {
            "package_test_control": {"chern_package": float(control["chern_package"]), "upstream_expected": float(control["upstream_expected"])},
            "start_offset": {f"{g} grid, phi={k}pi": {"offsets": len(v), "package_within_0.05_of_1": sum(abs(q - 1) <= 0.05 for _o, q in v),
                                                            "offsets_within": [round(o, 6) for o, q in v if abs(q - 1) <= 0.05],
                                                            "min": min(q for _o, q in v), "max": max(q for _o, q in v)} for (g, k), v in near.items()},
            "start_offset_winding_abs_is_1": all(abs(abs(float(r["wannier_winding"])) - 1) < 1e-6 for r in scan),
            "phase_map": {"points": len(inside), "boundary_points_excluded": len(pm) - len(inside),
                          "agree_with_analytic": sum(abs(abs(float(r["chern_link"])) - int(r["analytic_abs_chern"])) < 1e-6 for r in inside)}}}
    (OUT / "validation_report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, indent=1))
    finish("aggregate", t0)


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t0 = time.time()
    s = spec()
    blue, red, green, purple = "#4477aa", "#ee6677", "#228833", "#aa3377"
    col = lambda rows, k: np.array([float(r[k]) for r in rows])
    bands = read_csv("benchmark_bands.csv") + read_csv("null_bands.csv")
    berry = read_csv("benchmark_berry.csv") + read_csv("null_berry.csv")
    cases = [("topological", "Topological: M = 0.2 Mc"), ("trivial, 2 critical masses", "Trivial: M = 2 Mc"), ("trivial, t2 = 0", "Trivial: t2 = 0")]
    b = 2 * np.pi * np.array([[1 / np.sqrt(3), 1.0], [1 / np.sqrt(3), -1.0]])
    n = s["mesh"]
    grid = np.arange(n + 1) / n
    I, J = np.meshgrid(grid, grid, indexing="ij")
    side = np.linalg.norm(b[0]) / np.sqrt(3)
    hexagon = side * np.array([[np.cos(a), np.sin(a)] for a in np.pi / 2 + np.arange(7) * np.pi / 3])
    ticks = np.cumsum([0, side, side / 2, side / 2, side])
    fig, axes = plt.subplots(2, 3, figsize=(13, 8.4), constrained_layout=True, gridspec_kw={"height_ratios": [1, 1.35]})
    for j, (case, title) in enumerate(cases):
        r = [q for q in bands if q["case"] == case]
        ax = axes[0, j]
        ax.plot(col(r, "path_length"), col(r, "lower_band"), color=blue)
        ax.plot(col(r, "path_length"), col(r, "upper_band"), color=red)
        ax.set_xticks(ticks, ["Γ", "K", "M", "K'", "Γ"])
        for x in ticks:
            ax.axvline(x, color="grey", lw=0.5)
        ax.set(title=title, ylim=(-3.9, 3.9), xlim=(0, ticks[-1]))
        omega = col([q for q in berry if q["case"] == case], "berry_curvature").reshape(n, n)
        top = np.abs(omega).max()
        ax = axes[1, j]
        for p in (-1, 0):
            for q in (-1, 0):
                x, y = (I + p)[..., None] * b[0] + (J + q)[..., None] * b[1], None
                im = ax.pcolormesh(x[..., 0], x[..., 1], omega, cmap="RdBu_r", vmin=-top, vmax=top)
        ax.plot(*hexagon.T, color="black", lw=1.2)
        ax.set(aspect="equal", xlim=(-4.4, 4.4), ylim=(-4.6, 4.6), xlabel="kx", title="Berry curvature, lower band")
        fig.colorbar(im, ax=ax, shrink=0.8)
    axes[0, 0].set_ylabel("energy / t1")
    axes[1, 0].set_ylabel("ky")
    fig.savefig(OUT / "haldane_bands_berry.png", dpi=140)
    plt.close(fig)

    w = read_csv("mass_sweep.csv")
    x = col(w, "mass_over_critical")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), constrained_layout=True)
    fine = np.linspace(0, 2, 201)
    axes[0].plot(fine, 2 * abs(1 - fine) * 3 * np.sqrt(3) * s["t2"], color="grey", lw=1, label="analytic gap at K point, 2 |M - Mc|")
    axes[0].plot(x, col(w, "direct_gap"), "o", color=blue, ms=8, label="computed direct gap")
    axes[0].set(xlabel="M / Mc", ylabel="direct gap / t1", title="Gap closes at the critical mass")
    ok = np.abs(x - 1) > 1e-9
    axes[1].step([0, 1, 1, 2], [1, 1, 0, 0], color="grey", lw=1, label="exact |C|")
    axes[1].plot(x[ok], np.abs(col(w, "chern_link"))[ok], "o", color=green, ms=9, label="link estimate")
    axes[1].plot(x[ok], np.abs(col(w, "chern_package"))[ok], "X", color=red, ms=8, label="package calculate_chern_number")
    axes[1].set(xlabel="M / Mc", ylabel="|Chern number|", title="Chern number on both sides (undefined at Mc)", ylim=(-0.1, 1.15))
    for ax in axes:
        ax.axvline(1, color="black", ls=":", lw=1)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=9)
    fig.savefig(OUT / "phase_transition_sweep.png", dpi=140)
    plt.close(fig)

    flow, scan = read_csv("benchmark_flow.csv"), read_csv("diagnostic_start_offset.csv")
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.6), constrained_layout=True)
    for ax, case, title in ((axes[0], "Haldane, 0.2 critical mass", "Haldane flow: one full turn"), (axes[1], "AgarwalaChern(m=-1)", "Package's own test model")):
        y = col([r for r in flow if r["case"] == case], "wannier_centre")
        q = np.arange(len(y))
        ax.plot(q, y, ".", color=blue)
        ax.plot([q[0], q[-2]], [y[0], y[-2]], "o", mfc="none", mec=red, ms=12, mew=2, label="the two points used by the package")
        ax.set(title=title, xlabel="step along the Brillouin zone", ylabel="Wannier centre (wraps at ±1)", ylim=(-1.1, 1.45))
        ax.legend(fontsize=8, loc="upper center")
    for p, c, m in ((0.5, blue, "o"), (-0.5, purple, "s")):
        r = [q for q in scan if float(q["phi_over_pi"]) == p]
        axes[2].plot(col(r, "start_offset"), col(r, "chern_package"), m, color=c, ms=4, label=f"φ = {'+' if p > 0 else '-'}π/2")
    axes[2].axhline(1, color="grey", lw=1, label="exact |C|")
    axes[2].set(title="Package estimate against starting point", xlabel="start offset / reciprocal vector", ylabel="calculate_chern_number", ylim=(-0.1, 1.15))
    axes[2].legend(fontsize=8)
    for ax in axes:
        ax.grid(alpha=0.3)
    fig.savefig(OUT / "package_estimator_diagnostic.png", dpi=140)
    plt.close(fig)

    pm, c = read_csv("diagnostic_phase_map.csv"), s["diagnostic_phase_map"]
    z = col(pm, "chern_link").reshape(c["phi_points"], c["mass_points"]).T
    edge = np.array([r["on_boundary"] == "True" for r in pm]).reshape(c["phi_points"], c["mass_points"]).T
    fig, ax = plt.subplots(figsize=(8.6, 5), constrained_layout=True)
    im = ax.pcolormesh(np.linspace(-1, 1, c["phi_points"]), np.linspace(-1, 1, c["mass_points"]) * c["mass_over_t2_max"], np.where(edge, np.nan, z),
                       cmap="RdBu_r", vmin=-1.3, vmax=1.3, shading="nearest")
    ph = np.linspace(-1, 1, 400)
    for sg in (1, -1):
        ax.plot(ph, sg * 3 * np.sqrt(3) * np.sin(np.pi * ph), color="black", lw=1.5, label="analytic boundary" if sg > 0 else None)
    fig.colorbar(im, ax=ax, ticks=[-1, 0, 1], label="Chern number (link estimate)")
    ax.set(xlabel="φ / π", ylabel="M / t2", title="Haldane phase diagram", xlim=(-1, 1))
    ax.legend(loc="upper right", fontsize=9)
    fig.savefig(OUT / "haldane_phase_diagram.png", dpi=140)
    plt.close(fig)

    names = ["model_spec.json", "benchmark_metrics.csv", "benchmark_bands.csv", "benchmark_berry.csv", "benchmark_flow.csv", "diagnostic_start_offset.csv",
             "package_test_control.csv", "mass_sweep.csv", "diagnostic_phase_map.csv", "null_metrics.csv", "null_bands.csv", "null_berry.csv",
             "summary_metrics.csv", "validation_report.json"] + [f"stage-{k}.json" for k in ("prepare", "benchmark", "sweep", "null", "aggregate")]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:
        for name in names:
            tar.add(locate(name), arcname=name)
    finish("render", t0)


if __name__ == "__main__":
    {"prepare": prepare, "benchmark": benchmark, "sweep": sweep, "trivial-null": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
