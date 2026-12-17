"""Lorenz equation discovery with PySINDy: clean benchmark, noise-threshold sweep, time-shuffled null. Synthetic and seeded."""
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
    "system": "dx/dt = sigma (y - x); dy/dt = x (rho - z) - y; dz/dt = x y - beta z",
    "sigma": 10.0, "rho": 28.0, "beta": 8 / 3,
    "initial_state": [-8.0, 8.0, 27.0], "t_end": 10.0, "dt": 0.002,
    "integrator": {"method": "RK45", "rtol": 1e-12, "atol": 1e-12},
    "seed": 42,
    "noise_std_absolute": [0.001, 0.01, 0.05, 0.1],
    "thresholds": [0.05, 0.1, 0.5],
    "benchmark_threshold": 0.1,
    "differentiators": ["FiniteDifference", "SmoothedFiniteDifference"],
    "savgol": {"window_length": 11, "polyorder": 3},
    "polynomial_degree": 2,
    "diagnostic_seeds": list(range(1, 21)),
}
STATE = ["x", "y", "z"]
FEATURES = ["1", "x", "y", "z", "x^2", "x y", "x z", "y^2", "y z", "z^2"]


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


def data():
    return np.load(locate("lorenz_inputs.npz"))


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


def rhs(u, s):
    x, y, z = u
    return np.array([s["sigma"] * (y - x), x * (s["rho"] - z) - y, x * y - s["beta"] * z])


def truth(s):
    c = np.zeros((3, 10))
    c[0, 1], c[0, 2] = -s["sigma"], s["sigma"]
    c[1, 1], c[1, 2], c[1, 6] = s["rho"], -1.0, -1.0
    c[2, 3], c[2, 5] = -s["beta"], 1.0
    return c


def fit(x, t, threshold, kind, s):
    """Fit one SINDy model and score it. clean-derivative R2 is added by the caller when the clean state is known."""
    import pysindy as ps
    from sklearn.metrics import r2_score
    diff = ps.FiniteDifference() if kind == "FiniteDifference" else ps.SmoothedFiniteDifference(smoother_kws=dict(s["savgol"]))
    model = ps.SINDy(optimizer=ps.STLSQ(threshold=threshold), feature_library=ps.PolynomialLibrary(degree=s["polynomial_degree"]),
                     differentiation_method=diff)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        model.fit(x, t=t, feature_names=STATE)
        r2 = float(model.score(x, t=t))
    if model.get_feature_names() != FEATURES:
        raise SystemExit(f"Unexpected library order {model.get_feature_names()}")
    c, ref = np.asarray(model.coefficients()), truth(s)
    on, want = c != 0, ref != 0
    row = {"threshold": threshold, "differentiator": kind, "coefficient_rmse": float(np.sqrt(np.mean((c - ref) ** 2))),
           "max_relative_error_true_terms": float(np.max(np.abs(c - ref)[want] / np.abs(ref[want]))),
           "active_terms": int(on.sum()), "false_positives": int((on & ~want).sum()), "false_negatives": int((~on & want).sum()),
           "exact_support": bool((on == want).all()), "r2_numerical_derivative": r2, "warnings": len(caught)}
    return model, c, row, r2_score


def coefficient_rows(label, c, s):
    ref = truth(s)
    return [{"case": label, "equation": f"d{STATE[i]}/dt", "term": FEATURES[j], "true_coefficient": ref[i, j], "fitted_coefficient": c[i, j],
             "relative_error": abs(c[i, j] - ref[i, j]) / abs(ref[i, j]) if ref[i, j] else ""}
            for i in range(3) for j in range(10) if ref[i, j] or c[i, j]]


def prepare():
    from scipy.integrate import solve_ivp
    t0 = time.time()
    s = SPEC
    n = round(s["t_end"] / s["dt"]) + 1
    t = np.linspace(0, s["t_end"], n)
    g = s["integrator"]
    sol = solve_ivp(lambda _t, u: rhs(u, s), (0, s["t_end"]), s["initial_state"], t_eval=t, **g)
    x = sol.y.T
    rng = np.random.default_rng(s["seed"])
    noisy = np.stack([x + rng.normal(0, e, x.shape) for e in s["noise_std_absolute"]])
    order = np.random.default_rng(s["seed"]).permutation(n)
    np.savez_compressed(OUT / "lorenz_inputs.npz", t=t, clean=x, clean_dot=rhs(x.T, s).T, noisy=noisy, shuffled=x[order], order=order)
    (OUT / "benchmark_spec.json").write_text(json.dumps(s, indent=1) + "\n")
    write_csv("lorenz_clean_trajectory.csv", [{"t": round(float(a), 3), "x": b[0], "y": b[1], "z": b[2]} for a, b in zip(t, x)][::5])
    finish("prepare", t0, time_points=n, clean_sha256=hashlib.sha256(x.tobytes()).hexdigest())


def benchmark():
    t0 = time.time()
    s, d = spec(), data()
    x, t = d["clean"], d["t"]
    model, c, row, r2 = fit(x, t, s["benchmark_threshold"], "FiniteDifference", s)
    row["r2_exact_derivative"] = float(r2(d["clean_dot"], model.predict(x)))
    row["repeat_identical"] = bool(np.array_equal(fit(x, t, s["benchmark_threshold"], "FiniteDifference", s)[1], c))
    sim = np.asarray(model.simulate(x[0], t))
    err = np.linalg.norm(sim - x, axis=1)
    late = np.flatnonzero(err > 1.0)
    row["simulation_max_state_error"] = float(err.max())
    row["simulation_time_error_exceeds_1"] = float(t[late[0]]) if late.size else "never within 10"
    write_csv("benchmark_metrics.csv", [row])
    write_csv("benchmark_coefficients.csv", coefficient_rows("clean", c, s))
    write_csv("benchmark_simulation.csv", [{"t": round(float(a), 3), "x": p[0], "y": p[1], "z": p[2], "state_error": e}
                                            for a, p, e in zip(t, sim, err)][::5])
    (OUT / "recovered_equations.txt").write_text("".join(f"d{n}/dt = {e}\n" for n, e in zip(STATE, model.equations(6))))
    print((OUT / "recovered_equations.txt").read_text())
    finish("benchmark", t0)


def sweep():
    t0 = time.time()
    s, d = spec(), data()
    x, t = d["clean"], d["t"]
    rows, coefs, extra = [], [], []
    for i, e in enumerate(s["noise_std_absolute"]):
        for lam in s["thresholds"]:
            for kind in s["differentiators"]:
                model, c, row, r2 = fit(d["noisy"][i], t, lam, kind, s)
                row["r2_exact_derivative"] = float(r2(d["clean_dot"], model.predict(x)))
                rows.append({"noise_std": e, **row})
                coefs += coefficient_rows(f"noise={e};threshold={lam};{kind}", c, s)
    for seed in s["diagnostic_seeds"]:
        rng = np.random.default_rng(seed)
        for e in s["noise_std_absolute"]:
            xn = x + rng.normal(0, e, x.shape)
            for kind in s["differentiators"]:
                extra.append({"seed": seed, "noise_std": e, **fit(xn, t, s["benchmark_threshold"], kind, s)[2]})
    write_csv("sweep_metrics.csv", rows)
    write_csv("sweep_coefficients.csv", coefs)
    write_csv("diagnostic_noise_seeds.csv", extra)
    finish("sweep", t0, fits=len(rows) + len(extra))


def null():
    t0 = time.time()
    s, d = spec(), data()
    _m, c, row, _r = fit(d["shuffled"], d["t"], s["benchmark_threshold"], "FiniteDifference", s)
    write_csv("null_metrics.csv", [row])
    write_csv("null_coefficients.csv", coefficient_rows("time-shuffled", c, s))
    finish("null", t0)


def series(rows, kind, lam=None):
    sel = [r for r in rows if r["differentiator"] == kind and (lam is None or float(r["threshold"]) == lam)]
    return [float(r["coefficient_rmse"]) for r in sorted(sel, key=lambda r: float(r["noise_std"]))]


def rising(v):
    return all(a < b for a, b in zip(v, v[1:]))


def aggregate():
    t0 = time.time()
    s = spec()
    b, w, n, g = (read_csv(f) for f in ("benchmark_metrics.csv", "sweep_metrics.csv", "null_metrics.csv", "diagnostic_noise_seeds.csv"))
    b, n, lam = b[0], n[0], s["benchmark_threshold"]
    keys = ("coefficient_rmse", "max_relative_error_true_terms", "active_terms", "false_positives", "false_negatives", "r2_numerical_derivative")
    summary = [{"section": sec, "noise_std": r.get("noise_std", 0), "threshold": r["threshold"], "differentiator": r["differentiator"], "metric": k, "value": r[k]}
               for sec, rows in (("benchmark", [b]), ("sweep", w), ("shuffled_null", [n])) for r in rows for k in keys]
    write_csv("summary_metrics.csv", summary)
    fd, sm = series(w, "FiniteDifference", lam), series(w, "SmoothedFiniteDifference", lam)
    per = []
    for seed in s["diagnostic_seeds"]:
        r = [q for q in g if int(q["seed"]) == seed]
        a, z = series(r, "FiniteDifference"), series(r, "SmoothedFiniteDifference")
        per.append((rising(a), z[-1] < a[-1]))
    r2, rel, nr2 = float(b["r2_numerical_derivative"]), float(b["max_relative_error_true_terms"]), float(n["r2_numerical_derivative"])
    report = {
        "synthetic_data": True,
        "criterion_1_exact_support": {"passed": b["exact_support"] == "True", "false_positives": int(b["false_positives"]), "false_negatives": int(b["false_negatives"])},
        "criterion_2_coefficient_accuracy": {"passed": rel <= 0.02 and r2 >= 0.999, "max_relative_error": rel, "r2": r2, "r2_exact_derivative": float(b["r2_exact_derivative"])},
        "criterion_3_noise_sweep": {"passed": rising(fd) and sm[-1] < fd[-1], "noise_std": s["noise_std_absolute"], "finite_difference_rmse": fd,
                                    "smoothed_rmse": sm, "monotonic": rising(fd), "smoothed_better_at_largest_noise": sm[-1] < fd[-1]},
        "criterion_4_null_collapse": {"passed": nr2 <= 0.05, "r2": nr2, "active_terms": int(n["active_terms"])},
        "criterion_5_operational": {"finite_metrics": all(np.isfinite(float(r["value"])) for r in summary), "in_run_repeat_identical": b["repeat_identical"] == "True",
                                    "one_vs_two_slots": "not measured"},
        "diagnostic_noise_seeds_not_a_criterion": {"seeds": len(per), "monotonic": sum(p[0] for p in per), "smoothed_better": sum(p[1] for p in per)},
    }
    (OUT / "validation_report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report))
    finish("aggregate", t0)


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LogNorm
    t0 = time.time()
    s, d = spec(), data()
    blue, red, green = "#4477aa", "#ee6677", "#228833"
    col = lambda rows, k: np.array([float(r[k]) for r in rows])
    sim = read_csv("benchmark_simulation.csv")
    x = d["clean"]
    fig = plt.figure(figsize=(13, 5.6), constrained_layout=True)
    grid = fig.add_gridspec(3, 2, width_ratios=[1.15, 1])
    ax = fig.add_subplot(grid[:, 0], projection="3d")
    ax.plot(*x.T, color=red, lw=3, alpha=0.4, label="Lorenz system (synthetic truth)")
    ax.plot(col(sim, "x"), col(sim, "y"), col(sim, "z"), color=blue, lw=0.8, label="recovered PySINDy model")
    ax.set(xlabel="x", ylabel="y", zlabel="z", title="Attractor: truth and recovered model")
    ax.legend(loc="upper left", fontsize=9)
    for i, k in enumerate(("x", "z")):
        a = fig.add_subplot(grid[i, 1])
        a.plot(d["t"], x[:, STATE.index(k)], color=red, lw=3.5, alpha=0.4)
        a.plot(col(sim, "t"), col(sim, k), color=blue, lw=1)
        a.set_ylabel(k)
        a.tick_params(labelbottom=False)
    a = fig.add_subplot(grid[2, 1])
    e = col(sim, "state_error")
    a.semilogy(col(sim, "t")[1:], np.maximum(e[1:], 1e-16), color="black", lw=1)
    a.set(xlabel="time", ylabel="state error")
    a.grid(alpha=0.3)
    fig.savefig(OUT / "lorenz_attractor_comparison.png", dpi=140)
    plt.close(fig)

    W = read_csv("sweep_metrics.csv")
    noise, lams, kinds = s["noise_std_absolute"], s["thresholds"], s["differentiators"]
    get = lambda k, e, l: next(r for r in W if r["differentiator"] == k and float(r["noise_std"]) == e and float(r["threshold"]) == l)
    v = col(W, "coefficient_rmse")
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), constrained_layout=True)
    for ax, k in zip(axes, kinds):
        m = np.array([[float(get(k, e, l)["coefficient_rmse"]) for e in noise] for l in lams])
        norm = LogNorm(v.min(), v.max())
        im = ax.imshow(m, norm=norm, cmap="viridis", aspect="auto")
        for i, l in enumerate(lams):
            for j, e in enumerate(noise):
                r = get(k, e, l)
                tag = "exact terms" if r["exact_support"] == "True" else f"{r['false_positives']} false, {r['false_negatives']} missing"
                ax.text(j, i, f"{m[i, j]:.2g}\n{tag}", ha="center", va="center", fontsize=9, color="black" if norm(m[i, j]) > 0.6 else "white")
        ax.set_xticks(range(len(noise)), noise)
        ax.set_yticks(range(len(lams)), lams)
        ax.set(xlabel="noise standard deviation (state units)", ylabel="STLSQ threshold", title=k)
    fig.colorbar(im, ax=axes, label="coefficient RMSE")
    fig.savefig(OUT / "noise_threshold_rmse_heatmap.png", dpi=140)
    plt.close(fig)

    b, n, lam = read_csv("benchmark_metrics.csv")[0], read_csv("null_metrics.csv")[0], s["benchmark_threshold"]
    cases = [("clean", b)] + [(f"noise\n{e}", get("FiniteDifference", e, lam)) for e in noise] + [("time-\nshuffled", n)]
    colors = [green] + [blue] * len(noise) + [red]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), constrained_layout=True)
    for ax, k, title in ((axes[0], "r2_numerical_derivative", "Derivative prediction R²"), (axes[1], "active_terms", "Active terms (true model: 7)")):
        y = [float(r[k]) for _c, r in cases]
        bars = ax.bar([c for c, _r in cases], y, color=colors)
        ax.bar_label(bars, [f"{q:.3f}" if k.startswith("r2") else f"{q:.0f}" for q in y])
        ax.set_title(title)
        ax.margins(y=0.12)
    axes[1].axhline(7, color="black", ls="--", lw=1)
    fig.suptitle(f"FiniteDifference, threshold {lam}")
    fig.savefig(OUT / "benchmark_vs_null_r2.png", dpi=140)
    plt.close(fig)

    G = read_csv("diagnostic_noise_seeds.csv")
    fig, ax = plt.subplots(figsize=(8, 5), constrained_layout=True)
    for k, c in zip(kinds, (blue, red)):
        q = np.array([[float(r["coefficient_rmse"]) for r in G if r["differentiator"] == k and float(r["noise_std"]) == e] for e in noise])
        ax.fill_between(noise, q.min(1), q.max(1), color=c, alpha=0.2)
        ax.loglog(noise, np.median(q, 1), "--", color=c, label=f"{k}: median and range, {q.shape[1]} extra seeds")
        ax.loglog(noise, series(W, k, lam), "o-", color=c, label=f"{k}: seed {s['seed']}")
    ax.set(xlabel="noise standard deviation (state units)", ylabel="coefficient RMSE", title=f"Coefficient error against noise, threshold {lam}")
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=9)
    fig.savefig(OUT / "noise_seed_robustness.png", dpi=140)
    plt.close(fig)

    names = ["benchmark_spec.json", "lorenz_inputs.npz", "lorenz_clean_trajectory.csv", "benchmark_metrics.csv", "benchmark_coefficients.csv", "benchmark_simulation.csv",
             "recovered_equations.txt", "sweep_metrics.csv", "sweep_coefficients.csv", "diagnostic_noise_seeds.csv", "null_metrics.csv", "null_coefficients.csv",
             "summary_metrics.csv", "validation_report.json"] + [f"stage-{k}.json" for k in ("prepare", "benchmark", "sweep", "null", "aggregate")]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:
        for name in names:
            tar.add(locate(name), arcname=name)
    finish("render", t0)


if __name__ == "__main__":
    {"prepare": prepare, "benchmark": benchmark, "sweep": sweep, "shuffled-null": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
