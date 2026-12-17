"""IDESolver accuracy on analytic Volterra problems, grid and relaxation sweep, zero-kernel null. Synthetic and deterministic."""
import csv
import hashlib
import json
import os
import resource
import sys
import tarfile
import time
import warnings
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SPEC = {
    "synthetic": True,
    "domain": [0.0, 1.0],
    "global_error_tolerance": 1e-8,
    "max_iterations": 200,
    "solver_tolerance": 1e-8,
    "interpolation": "cubic",
    "baseline_n": 200,
    "baseline_smoothing": 0.5,
    "sweep_n": [50, 100, 200, 400],
    "sweep_smoothing": [0.3, 0.5, 0.7],
    "diagnostic_n": [6, 11, 21, 41],
    "diagnostic": {"cubic": {"solver_tolerance": 1e-11, "global_error_tolerance": 1e-11},
                   "linear": {"solver_tolerance": 1e-8, "global_error_tolerance": 1e-8}},
    "problems": {
        "cosine": {"equation": "y' = -int_0^x y(t) dt, y(0) = 1", "exact": "cos(x)"},
        "sine": {"equation": "y' = 1 - int_0^x y(t) dt, y(0) = 0", "exact": "sin(x)"},
        "null": {"equation": "y' = -y + c int_0^x y(t) dt, y(0) = 1, c = 0", "exact": "exp(-x)"},
    },
}
EXACT = {"cosine": np.cos, "sine": np.sin, "null": lambda x: np.exp(-x)}


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def spec():
    return json.loads(locate("benchmark_spec.json").read_text())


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


def solve(problem, n, smoothing, kind, tol, gtol, s):
    """One IDESolver run: metrics, grid, solution and (iteration, global error, max error) history."""
    from idesolver import IDESolver
    lo, hi = s["domain"]
    x = np.linspace(lo, hi, n)
    exact = EXACT[problem](x)
    c = {"cosine": None, "sine": lambda x, y: 1.0, "null": lambda x, y: -y}[problem]
    d = 0.0 if problem == "null" else -1.0
    history = []
    solver = IDESolver(x=x, y_0=0.0 if problem == "sine" else 1.0, c=c, d=lambda x: d, k=lambda x, t: 1.0, f=lambda y: y,
                       lower_bound=lambda x: lo, upper_bound=lambda x: x, global_error_tolerance=gtol, max_iterations=s["max_iterations"],
                       ode_atol=tol, ode_rtol=tol, int_atol=tol, int_rtol=tol, interpolation_kind=kind, smoothing_factor=smoothing)
    t = time.perf_counter()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        y = solver.solve(callback=lambda q, guess, err: history.append((q.iteration, float(err), float(np.abs(guess[0] - exact).max()))))
    seconds = time.perf_counter() - t
    row = {"problem": problem, "n": n, "smoothing_factor": smoothing, "interpolation": kind, "solver_tolerance": tol,
           "global_error_tolerance": gtol, "max_abs_error": float(np.abs(y - exact).max()), "iterations": solver.iteration,
           "final_global_error": float(solver.global_error), "converged": bool(solver.global_error <= gtol), "warnings": len(caught),
           "seconds": seconds, "solution_sha256": hashlib.sha256(np.ascontiguousarray(y).tobytes()).hexdigest()}
    return row, x, y, history


def default(problem, n, smoothing, s):
    return solve(problem, n, smoothing, s["interpolation"], s["solver_tolerance"], s["global_error_tolerance"], s)


def history_rows(label, history):
    return [{"case": label, "iteration": i, "global_error": e, "max_abs_error": m} for i, e, m in history]


def solution_rows(problem, x, y):
    return [{"problem": problem, "x": a, "y_numerical": b, "y_exact": e, "error": b - e} for a, b, e in zip(x, y, EXACT[problem](x))]


def prepare():
    t0 = time.time()
    (OUT / "benchmark_spec.json").write_text(json.dumps(SPEC, indent=1) + "\n")
    finish("prepare", t0)


def baseline():
    t0 = time.time()
    s = spec()
    rows, hist, sol = [], [], []
    for problem in ("cosine", "sine"):
        row, x, y, h = default(problem, s["baseline_n"], s["baseline_smoothing"], s)
        row["repeat_identical"] = default(problem, s["baseline_n"], s["baseline_smoothing"], s)[0]["solution_sha256"] == row["solution_sha256"]
        rows.append(row)
        hist += history_rows(problem, h)
        sol += solution_rows(problem, x, y)
    write_csv("baseline_metrics.csv", rows)
    write_csv("baseline_history.csv", hist)
    write_csv("baseline_solution.csv", sol)
    finish("baseline", t0)


def sweep():
    t0 = time.time()
    s = spec()
    rows, hist, diag = [], [], []
    for a in s["sweep_smoothing"]:
        for n in s["sweep_n"]:
            row, _x, _y, h = default("cosine", n, a, s)
            rows.append(row)
            if n == s["baseline_n"]:
                hist += history_rows(str(a), h)
    for kind, cfg in s["diagnostic"].items():
        for n in s["diagnostic_n"]:
            row = solve("cosine", n, s["baseline_smoothing"], kind, cfg["solver_tolerance"], cfg["global_error_tolerance"], s)[0]
            diag.append(row)
            print(json.dumps(row), flush=True)
    write_csv("sweep_metrics.csv", rows)
    write_csv("sweep_history.csv", hist)
    write_csv("diagnostic_coarse_grids.csv", diag)
    finish("sweep", t0)


def null():
    t0 = time.time()
    s = spec()
    row, x, y, h = default("null", s["baseline_n"], s["baseline_smoothing"], s)
    write_csv("null_metrics.csv", [row])
    write_csv("null_history.csv", history_rows("null", h))
    write_csv("null_solution.csv", solution_rows("null", x, y))
    finish("null", t0)


def order(rows):
    h = [1 / (int(r["n"]) - 1) for r in rows]
    return float(np.polyfit(np.log(h), np.log([float(r["max_abs_error"]) for r in rows]), 1)[0])


def aggregate():
    t0 = time.time()
    s = spec()
    a, b, d, c = (read_csv(n) for n in ("baseline_metrics.csv", "sweep_metrics.csv", "diagnostic_coarse_grids.csv", "null_metrics.csv"))
    summary = []
    for section, rows in (("baseline", a), ("sweep", b), ("diagnostic", d), ("zero_kernel_null", c)):
        for r in rows:
            for k in ("max_abs_error", "iterations", "final_global_error", "warnings", "seconds"):
                summary.append({"section": section, "problem": r["problem"], "n": r["n"], "smoothing_factor": r["smoothing_factor"],
                                "interpolation": r["interpolation"], "metric": k, "value": r[k]})
    write_csv("metrics_summary.csv", summary)
    c1 = {r["problem"]: {"max_abs_error": float(r["max_abs_error"]), "final_global_error": float(r["final_global_error"]), "iterations": int(r["iterations"]),
                         "passed": float(r["max_abs_error"]) <= 1e-4 and float(r["final_global_error"]) <= 1e-7} for r in a}
    c2 = {}
    for f in s["sweep_smoothing"]:
        g = sorted((r for r in b if float(r["smoothing_factor"]) == f), key=lambda r: int(r["n"]))
        e = [float(r["max_abs_error"]) for r in g]
        mono = all(p > q for p, q in zip(e, e[1:]))
        c2[f"smoothing_{f}"] = {"errors": e, "monotonic": mono, "observed_order": order(g), "iterations": [int(r["iterations"]) for r in g],
                                "passed": mono and order(g) >= 1.5}
    n = c[0]
    c3 = {"max_abs_error": float(n["max_abs_error"]), "iterations": int(n["iterations"]), "final_global_error": float(n["final_global_error"]),
          "accuracy_passed": float(n["max_abs_error"]) <= 1e-5, "iterations_passed": int(n["iterations"]) <= 3}
    extra = {}
    for kind in s["diagnostic"]:
        g = sorted((r for r in d if r["interpolation"] == kind), key=lambda r: int(r["n"]))
        extra[kind] = {"n": [int(r["n"]) for r in g], "errors": [float(r["max_abs_error"]) for r in g], "observed_order": order(g),
                       "quadrature_warnings": [int(r["warnings"]) for r in g]}
    report = {"synthetic_data": True,
              "criterion_1_baseline_accuracy": {"passed": c1["cosine"]["passed"], **c1},
              "criterion_2_grid_convergence": {"passed": all(v["passed"] for v in c2.values()), **c2},
              "criterion_3_zero_kernel_null": {"passed": c3["accuracy_passed"] and c3["iterations_passed"], **c3},
              "criterion_4_operational": {"finite_metrics": all(np.isfinite(float(r["value"])) for r in summary),
                                          "in_run_repeat_identical": all(r["repeat_identical"] == "True" for r in a), "one_vs_two_slots": "not measured"},
              "diagnostic_coarse_grids_not_a_criterion": extra}
    (OUT / "validation_report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report))
    finish("aggregate", t0)


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t0 = time.time()
    s = spec()
    blue, red, green = "#4477aa", "#ee6677", "#228833"
    col = lambda rows, k: np.array([float(r[k]) for r in rows])
    sol = read_csv("baseline_solution.csv") + read_csv("null_solution.csv")
    fig, axes = plt.subplots(2, 3, figsize=(13, 6), sharex=True, constrained_layout=True, gridspec_kw={"height_ratios": [2, 1]})
    for j, (p, t) in enumerate((("cosine", "y' = -∫y,  exact cos(x)"), ("sine", "y' = 1 - ∫y,  exact sin(x)"), ("null", "Zero kernel: y' = -y,  exact exp(-x)"))):
        r = [q for q in sol if q["problem"] == p]
        axes[0, j].plot(col(r, "x"), col(r, "y_exact"), color=red, lw=4, alpha=0.5, label="exact")
        axes[0, j].plot(col(r, "x"), col(r, "y_numerical"), "--", color=blue, label=f"IDESolver, N = {len(r)}")
        axes[0, j].set_title(t)
        axes[0, j].legend()
        axes[1, j].plot(col(r, "x"), col(r, "error"), color=blue)
        axes[1, j].axhline(0, color="grey", lw=0.8)
        axes[1, j].set_xlabel("x")
    axes[0, 0].set_ylabel("y(x)")
    axes[1, 0].set_ylabel("numerical - exact")
    fig.savefig(OUT / "volterra_baseline_and_null.png", dpi=140)
    plt.close(fig)

    B, D = read_csv("sweep_metrics.csv"), read_csv("diagnostic_coarse_grids.csv")
    rep = json.loads(locate("validation_report.json").read_text())["diagnostic_coarse_grids_not_a_criterion"]
    dx = lambda rows: 1 / (col(rows, "n") - 1)
    fig, ax = plt.subplots(figsize=(8, 5.2), constrained_layout=True)
    for f, m, c in zip(s["sweep_smoothing"], "osD", (blue, red, green)):
        r = [q for q in B if float(q["smoothing_factor"]) == f]
        ax.loglog(dx(r), col(r, "max_abs_error"), m + "-", color=c, ms=9 - 2 * "osD".index(m), label=f"issue sweep, smoothing {f}, tolerance 1e-8")
    for kind, ls, c in (("cubic", "--", "black"), ("linear", ":", "#aa3377")):
        r = [q for q in D if q["interpolation"] == kind]
        ax.loglog(dx(r), col(r, "max_abs_error"), "^" + ls, color=c,
                  label=f"coarse grids, {kind}, tolerance {s['diagnostic'][kind]['solver_tolerance']:.0e}: order {rep[kind]['observed_order']:.1f}")
    ax.set(xlabel="grid spacing", ylabel="largest absolute error against cos(x)", title="Grid refinement: solver tolerance hides the grid error for N ≥ 50")
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8)
    fig.savefig(OUT / "grid_convergence_loglog.png", dpi=140)
    plt.close(fig)

    H = read_csv("sweep_history.csv")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), constrained_layout=True)
    for f, c in zip(s["sweep_smoothing"], (blue, red, green)):
        r = [q for q in H if float(q["case"]) == f]
        axes[0].semilogy(col(r, "iteration"), col(r, "global_error"), "o-", ms=3, color=c, label=f"smoothing {f}: {len(r) - 1} iterations")
        axes[1].semilogy(col(r, "iteration"), col(r, "max_abs_error"), "o-", ms=3, color=c, label=f"smoothing {f}")
    axes[0].axhline(s["global_error_tolerance"], color="grey", ls="--", lw=1, label="stopping tolerance")
    axes[0].set(title="Global error between iterates (stopping rule)", xlabel="iteration", ylabel="global error")
    axes[1].set(title="Largest error against cos(x)", xlabel="iteration", ylabel="absolute error")
    for ax in axes:
        ax.grid(alpha=0.3)
        ax.legend(fontsize=9)
    fig.savefig(OUT / "relaxation_iteration_history.png", dpi=140)
    plt.close(fig)

    names = ["benchmark_spec.json", "baseline_metrics.csv", "baseline_history.csv", "baseline_solution.csv", "sweep_metrics.csv", "sweep_history.csv",
             "diagnostic_coarse_grids.csv", "null_metrics.csv", "null_history.csv", "null_solution.csv", "metrics_summary.csv",
             "validation_report.json"] + [f"stage-{k}.json" for k in ("prepare", "baseline", "sweep", "null", "aggregate")]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:
        for name in names:
            tar.add(locate(name), arcname=name)
    finish("render", t0)


if __name__ == "__main__":
    {"prepare": prepare, "baseline": baseline, "sweep": sweep, "null-kernel": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
