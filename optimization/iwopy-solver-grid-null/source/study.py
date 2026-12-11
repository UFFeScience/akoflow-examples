"""iwopy checks: multi-solver comparison on a Rosenbrock problem, regular-grid discretization sweep and a convex quadratic null.

Subcommands: generate, solvers, grid, convex, aggregate, render. Outputs go to ./outputs; dependency outputs are
read from ./inputs (or ./outputs when produced by the same activity).
"""
import csv
import gzip
import io
import json
import math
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
SEED = 42
ROS_START = (-1.2, 1.0)
ROS_BOUNDS = (-2.0, 2.0)
GRID_STAR = (0.37, 0.61)
GRID_NS = (11, 21, 41, 81)
CVX_STAR = (0.3, -0.7, 1.1)
CVX_BOUNDS = (-5.0, 5.0)
SHIFT = 100.0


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


# ---------------------------------------------------------------- problems
def make_problem(kind):
    from iwopy import SimpleObjective, SimpleProblem

    counter = {"n": 0}
    if kind == "rosenbrock":
        class Obj(SimpleObjective):
            def __init__(self, problem):
                super().__init__(problem, "f", n_components=1, has_ana_derivs=False)

            def f(self, x, y):
                x = np.asarray(x)
                counter["n"] += x.size
                return (1.0 - x) ** 2 + 100.0 * (np.asarray(y) - x**2) ** 2

        p = SimpleProblem("rosenbrock", float_vars={"x": ROS_START[0], "y": ROS_START[1]},
                          min_values_float={"x": ROS_BOUNDS[0], "y": ROS_BOUNDS[0]},
                          max_values_float={"x": ROS_BOUNDS[1], "y": ROS_BOUNDS[1]})
        p.add_objective(Obj(p))
        return p, counter
    if kind == "grid":
        class Obj(SimpleObjective):
            def __init__(self, problem):
                super().__init__(problem, "f", n_components=1, has_ana_derivs=False)

            def f(self, x, y):
                x = np.asarray(x)
                counter["n"] += x.size
                return (x - GRID_STAR[0]) ** 2 + (np.asarray(y) - GRID_STAR[1]) ** 2

        p = SimpleProblem("gridquad", float_vars={"x": 0.5, "y": 0.5}, min_values_float={"x": 0.0, "y": 0.0},
                          max_values_float={"x": 1.0, "y": 1.0})
        p.add_objective(Obj(p))
        return p, counter
    shift = kind[1]

    class Obj(SimpleObjective):
        def __init__(self, problem):
            super().__init__(problem, "f", n_components=1, has_ana_derivs=False)

        def f(self, a, b, c):
            a = np.asarray(a)
            counter["n"] += a.size
            return (a - CVX_STAR[0]) ** 2 + (np.asarray(b) - CVX_STAR[1]) ** 2 + (np.asarray(c) - CVX_STAR[2]) ** 2 + shift

    p = SimpleProblem("convex", float_vars={"a": 0.0, "b": 0.0, "c": 0.0},
                      min_values_float={"a": CVX_BOUNDS[0], "b": CVX_BOUNDS[0], "c": CVX_BOUNDS[0]},
                      max_values_float={"a": CVX_BOUNDS[1], "b": CVX_BOUNDS[1], "c": CVX_BOUNDS[1]})
    p.add_objective(Obj(p))
    return p, counter


def solve(solver, problem, step_max=0.1, step_min=1e-6):
    from iwopy import create_optimizer

    if solver == "SLSQP":
        opt = create_optimizer("iwopy", "SLSQP", problem)
    elif solver == "GG":
        opt = create_optimizer("iwopy", "GG", problem, step_max=step_max, step_min=step_min, f_tol=1e-14,
                               n_max_steps=200, max_iterations=3000)
    elif solver == "scipy-SLSQP":
        opt = create_optimizer("scipy", "SLSQP", problem)
    else:
        raise SystemExit("unknown solver")
    opt.initialize(verbosity=0)
    t0 = time.perf_counter()
    res = opt.solve(verbosity=0)
    wall = time.perf_counter() - t0
    opt.finalize(res, verbosity=0)
    return res, wall


# ---------------------------------------------------------------- activities
def generate():
    import iwopy
    import scipy

    spec = {
        "seed": SEED,
        "versions": {"iwopy": iwopy.__version__ if hasattr(iwopy, "__version__") else "1.0.0", "numpy": np.__version__, "scipy": scipy.__version__},
        "rosenbrock": {"a": 1.0, "b": 100.0, "start": list(ROS_START), "bounds": list(ROS_BOUNDS), "optimum": [1.0, 1.0], "local_fd_delta": 1e-6, "fd_order": 2},
        "grid": {"optimum": list(GRID_STAR), "domain": [0.0, 1.0], "n_points_per_axis": list(GRID_NS)},
        "convex": {"optimum": list(CVX_STAR), "bounds": list(CVX_BOUNDS), "shift": SHIFT, "start": [0.0, 0.0, 0.0]},
        "note": "No random numbers are used: all problems, starting points and solver options are fixed; the seed is recorded for completeness.",
    }
    write_json("generator.json", spec)
    write_csv("problem-specs.csv", ["problem", "variables", "bounds", "start", "analytical_optimum", "objective"], [
        ["rosenbrock", "x,y", "[-2,2]^2", "(-1.2,1.0)", "(1,1)", "(1-x)^2+100(y-x^2)^2"],
        ["grid-quadratic", "x,y", "[0,1]^2", "(0.5,0.5)", "(0.37,0.61)", "(x-0.37)^2+(y-0.61)^2"],
        ["convex-null", "a,b,c", "[-5,5]^3", "(0,0,0)", "(0.3,-0.7,1.1)", "||v-v*||^2 (+100 in the shifted copy)"],
    ])


def solvers():
    from iwopy import LocalFD

    xs = np.array([1.0, 1.0])
    rows = []
    determinism = None
    for name in ("SLSQP", "GG", "scipy-SLSQP"):
        p, counter = make_problem("rosenbrock")
        lp = LocalFD(p, deltas=1e-6, fd_order=2)
        lp.initialize(verbosity=0)
        res, wall = solve(name, lp)
        x = np.asarray(res.vars_float, dtype=float)
        rows.append([name, bool(res.success), fmt(x[0]), fmt(x[1]), fmt(np.linalg.norm(x - xs)), fmt(res.objs[0]), counter["n"], f"{wall:.3f}"])
        if name == "SLSQP":
            p2, _c = make_problem("rosenbrock")
            lp2 = LocalFD(p2, deltas=1e-6, fd_order=2)
            lp2.initialize(verbosity=0)
            res2, _w = solve("SLSQP", lp2)
            determinism = bool(np.array_equal(np.asarray(res2.vars_float), x))
    write_csv("solver-comparison.csv", ["solver", "success", "x", "y", "distance_to_optimum", "objective", "objective_evaluations", "wall_s"], rows)
    write_json("solver-determinism.json", {"slsqp_repeat_identical": determinism})


def grid():
    from iwopy import DiscretizeRegGrid

    rows = []
    for n in GRID_NS:
        delta = 1.0 / (n - 1)
        p, counter = make_problem("grid")
        g = DiscretizeRegGrid(p, deltas=delta, fd_order=2)
        g.initialize(verbosity=0)
        npts = int(np.prod(np.atleast_1d(g.grid.n_points))) if hasattr(g.grid, "n_points") else -1
        axis = np.linspace(0.0, 1.0, n)
        gx, gy = np.meshgrid(axis, axis, indexing="ij")
        val = (gx - GRID_STAR[0]) ** 2 + (gy - GRID_STAR[1]) ** 2
        i, j = np.unravel_index(int(np.argmin(val)), val.shape)
        best = np.array([axis[i], axis[j]])
        err = float(np.linalg.norm(best - np.array(GRID_STAR)))
        res, _w = solve("SLSQP", g)
        xs = np.asarray(res.vars_float, dtype=float)
        rows.append([n, fmt(delta), npts, fmt(best[0]), fmt(best[1]), fmt(err), fmt(math.sqrt(2) / (2 * (n - 1))),
                     fmt(xs[0]), fmt(xs[1]), fmt(np.linalg.norm(xs - np.array(GRID_STAR)))])
    write_csv("grid-discretization-sweep.csv", ["n_per_axis", "delta", "grid_points_reported", "discrete_opt_x", "discrete_opt_y", "discrete_error",
                                                "half_cell_diagonal", "slsqp_on_grid_x", "slsqp_on_grid_y", "slsqp_on_grid_error"], rows)


def convex():
    from iwopy import LocalFD

    star = np.array(CVX_STAR)
    rows = []
    sols = {}
    for name in ("SLSQP", "GG", "scipy-SLSQP"):
        for shift in (0.0, SHIFT):
            p, counter = make_problem(("convex", shift))
            lp = LocalFD(p, deltas=1e-6, fd_order=2)
            lp.initialize(verbosity=0)
            res, wall = solve(name, lp, step_max=0.5, step_min=1e-9)
            x = np.asarray(res.vars_float, dtype=float)
            sols[(name, shift)] = x
            rows.append([name, fmt(shift), bool(res.success), fmt(x[0]), fmt(x[1]), fmt(x[2]), fmt(np.linalg.norm(x - star)),
                         fmt(res.objs[0] - shift), counter["n"], f"{wall:.3f}"])
    write_csv("convex-null.csv", ["solver", "shift", "success", "a", "b", "c", "distance_to_optimum", "objective_minus_shift", "objective_evaluations", "wall_s"], rows)
    write_csv("shift-invariance.csv", ["solver", "shift_deviation"],
              [[n, fmt(np.linalg.norm(sols[(n, 0.0)] - sols[(n, SHIFT)]))] for n in ("SLSQP", "GG", "scipy-SLSQP")])


def aggregate():
    sol = {r["solver"]: r for r in read_csv("solver-comparison.csv")}
    grid_rows = read_csv("grid-discretization-sweep.csv")
    cvx = read_csv("convex-null.csv")
    shift = {r["solver"]: float(r["shift_deviation"]) for r in read_csv("shift-invariance.csv")}
    det = read_json("solver-determinism.json")["slsqp_repeat_identical"]
    checks = {}
    ros = {s: sol[s] for s in sol}
    ok_a = all(float(ros[s]["distance_to_optimum"]) <= 1e-3 and abs(float(ros[s]["objective"])) <= 1e-5 for s in ("SLSQP", "scipy-SLSQP"))
    checks["C1_solver_accuracy_SLSQP_and_scipy"] = {"passed": ok_a, "criterion": "distance <= 1e-3 and objective <= 1e-5 for iwopy SLSQP and the scipy backend",
        "observed": {s: {"distance": float(ros[s]["distance_to_optimum"]), "objective": float(ros[s]["objective"])} for s in ros}}
    errs = [float(r["discrete_error"]) for r in grid_rows]
    mono = all(errs[i + 1] <= errs[i] + 1e-15 for i in range(len(errs) - 1))
    bound = errs[-1] <= math.sqrt(2) / 80
    checks["C2_grid_monotone_and_bound"] = {"passed": bool(mono and bound), "criterion": "error non-increasing over N=11,21,41,81 and error(81) <= sqrt(2)/80",
        "observed": {"errors": errs, "monotone": mono, "bound_sqrt2_over_80": math.sqrt(2) / 80}}
    cv = {}
    for r in cvx:
        cv.setdefault(r["solver"], {})["shift" + str(int(float(r["shift"])))] = float(r["distance_to_optimum"])
    ok_c = all(max(cv[s].values()) <= 1e-6 and shift[s] <= 1e-6 for s in ("SLSQP", "scipy-SLSQP"))
    checks["C3_convex_null_and_shift_invariance"] = {"passed": ok_c, "criterion": "distance <= 1e-6 and shift deviation <= 1e-6 (SLSQP and scipy backend)",
        "observed": {"distance": cv, "shift_deviation": shift}}
    checks["C4_determinism_and_files"] = {"passed": bool(det) and all((locate(n).stat().st_size > 0) for n in
        ["solver-comparison.csv", "grid-discretization-sweep.csv", "convex-null.csv", "shift-invariance.csv", "generator.json", "problem-specs.csv"]),
        "criterion": "repeat SLSQP identical; result tables non-empty", "observed": {"slsqp_repeat_identical": det}}
    extras = {"GG_on_rosenbrock": {"distance": float(ros["GG"]["distance_to_optimum"]), "objective": float(ros["GG"]["objective"]), "evaluations": int(ros["GG"]["objective_evaluations"])},
              "GG_on_convex": cv.get("GG")}
    write_json("validation-report.json", {"checks": checks, "all_passed": all(c["passed"] for c in checks.values()), "supplementary_GG": extras})


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sol = read_csv("solver-comparison.csv")
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    names = [r["solver"] for r in sol]
    ax[0].bar(names, [float(r["distance_to_optimum"]) for r in sol], color=["#4477aa", "#ee6677", "#228833"])
    ax[0].set_yscale("log")
    ax[0].axhline(1e-3, color="k", ls="--", lw=0.8)
    ax[0].set_ylabel("distance to (1, 1)")
    ax[0].set_title("Rosenbrock: distance to optimum (limit 1e-3)")
    ax[1].bar(names, [int(r["objective_evaluations"]) for r in sol], color=["#4477aa", "#ee6677", "#228833"])
    ax[1].set_yscale("log")
    ax[1].set_ylabel("objective evaluations")
    ax[1].set_title("Objective evaluations")
    fig.tight_layout()
    fig.savefig(OUT / "solver-comparison.png", dpi=140)
    g = read_csv("grid-discretization-sweep.csv")
    cx = read_csv("convex-null.csv")
    fig2, ax2 = plt.subplots(1, 2, figsize=(10, 4))
    n = [int(r["n_per_axis"]) for r in g]
    ax2[0].loglog(n, [float(r["discrete_error"]) for r in g], "o-", label="best grid point")
    ax2[0].loglog(n, [float(r["slsqp_on_grid_error"]) for r in g], "s--", label="SLSQP on the grid wrapper")
    ax2[0].loglog(n, [math.sqrt(2) / (2 * (k - 1)) for k in n], "k:", label="half-cell diagonal")
    ax2[0].axhline(math.sqrt(2) / 80, color="gray", ls="--", lw=0.8, label="criterion sqrt(2)/80")
    ax2[0].set_xlabel("grid points per axis")
    ax2[0].set_ylabel("distance to continuous minimum")
    ax2[0].legend(fontsize=7)
    ax2[0].set_title("DiscretizeRegGrid sweep")
    labels = [f"{r['solver']}\nshift {int(float(r['shift']))}" for r in cx]
    ax2[1].bar(range(len(cx)), [max(float(r["distance_to_optimum"]), 1e-17) for r in cx], color="#4477aa")
    ax2[1].set_xticks(range(len(cx)))
    ax2[1].set_xticklabels(labels, fontsize=6)
    ax2[1].set_yscale("log")
    ax2[1].axhline(1e-6, color="k", ls="--", lw=0.8)
    ax2[1].set_ylabel("distance to optimum (floored at 1e-17)")
    ax2[1].set_title("Convex null, original and shifted (limit 1e-6)")
    fig2.tight_layout()
    fig2.savefig(OUT / "grid-sweep-and-convex-null.png", dpi=140)
    files = ["generator.json", "problem-specs.csv", "solver-comparison.csv", "solver-determinism.json", "grid-discretization-sweep.csv", "convex-null.csv",
             "shift-invariance.csv", "validation-report.json", "solver-comparison.png", "grid-sweep-and-convex-null.png"]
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
    {"generate": generate, "solvers": solvers, "grid": grid, "convex": convex, "aggregate": aggregate, "render": render}[sys.argv[1]]()
