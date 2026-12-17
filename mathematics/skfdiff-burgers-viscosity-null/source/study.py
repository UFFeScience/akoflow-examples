"""Viscous Burgers' equation, viscosity sweep and linear-diffusion null with skfdiff. Synthetic data."""
import csv
import json
import os
import resource
import sys
import tarfile
import time
import warnings
from pathlib import Path

import numpy as np

time.clock = time.perf_counter  # removed in Python 3.8; skfdiff 0.6.0 uses it only to time its steps
warnings.filterwarnings("ignore")
OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SPEC = {
    "synthetic": True, "domain": "periodic, 0 <= x < 2*pi", "points": 256, "t_end": 1.0, "dt": 0.01,
    "scheme": "RODASPR, fixed step", "space": "centered differences, second order",
    "benchmark": {"nu": 0.05, "offset": 1.0, "initial": "1 + sin(x)"},
    "sweep": {"nu": [0.01, 0.05, 0.10, 0.20], "offset": 0.0, "initial": "sin(x)", "extended_t_end": 3.0, "extended_points": [256, 1024]},
    "null": {"nu": 0.10, "initial": "sin(x)"},
    "grid_convergence_points": [64, 128, 256, 512, 1024],
    "time_convergence": {"dt": [0.1, 0.05, 0.025, 0.0125], "reference_dt": 0.0015625, "theta": 1, "schemes": ["Theta", "ROS2", "ROS3PRL", "RODASPR"]},
}
BURGERS, DIFFUSION = "-U*dxU + nu*dxxU", "nu*dxxU"
COL = {0.01: "#ee6677", 0.05: "#4477aa", 0.1: "#228833", 0.2: "#ccbb44"}


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def spec():
    return json.loads(locate("grid_config.json").read_text())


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
    (OUT / name).write_text(json.dumps(value, indent=1, allow_nan=False, default=lambda v: v.item()) + "\n")


def finish(stage, t0, **extra):
    info = {"stage": stage, "seconds": round(time.time() - t0, 3),
            "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), **extra}
    write_json(f"stage-{stage}.json", info)
    print(json.dumps(info))


def grid(n):
    return np.linspace(0, 2 * np.pi, n, endpoint=False)


def exact(x, t, nu, offset=0.0):
    """Exact u and du/dx for u(x,0) = offset + sin(x): Cole-Hopf integral, with logarithmic scaling."""
    y = np.linspace(-3 * np.pi, 3 * np.pi, 24001)
    u, ux = np.empty(len(x)), np.empty(len(x))
    for i, v in enumerate((np.asarray(x) - offset * t + np.pi) % (2 * np.pi) - np.pi):
        e = np.cos(y) / (2 * nu) - (v - y) ** 2 / (4 * nu * t)
        w = np.exp(e - e.max())
        w /= w.sum()
        mean = w @ y
        u[i] = offset + (v - mean) / t
        ux[i] = (1 - w @ (y - mean) ** 2 / (2 * nu * t)) / t
    return u, ux


def series(x, t, nu):
    """Same solution (offset 0) from the Fourier-Bessel series; needs moderate nu to avoid cancellation."""
    from scipy.special import ive
    n, z = np.arange(1, 200), 1 / (2 * nu)
    c = 2 * ive(n, z) * np.exp(-n ** 2 * nu * t)
    return 2 * nu * (np.sin(np.outer(x, n)) @ (n * c)) / (ive(0, z) + np.cos(np.outer(x, n)) @ c)


def solve(equation, u0, nu, dt, t_end, scheme="RODASPR", **options):
    """Integrate with skfdiff; returns times and solutions, including the initial state."""
    from loguru import logger
    from skfdiff import Model, Simulation
    logger.remove()
    options.setdefault("time_stepping", False)  # the package default is an adaptive step for every scheme
    model = Model(equation, "U(x)", parameters="nu", boundary_conditions="periodic")
    fields = model.Fields(x=grid(len(u0)), U=u0, nu=nu)
    times, values = [0.0], [np.array(u0)]
    for t, f in Simulation(model, fields, dt=dt, tmax=t_end, scheme=scheme, **options):
        times.append(float(t))
        values.append(np.array(f["U"].values))
    assert abs(times[-1] - t_end) < 1e-9
    return np.array(times), np.array(values)


def rel(a, b):
    return float(np.linalg.norm(a - b) / np.linalg.norm(b))


def slope(u):
    return (np.roll(u, -1, -1) - np.roll(u, 1, -1)) * u.shape[-1] / (4 * np.pi)


def energy(u):
    return (u ** 2).sum(-1) * np.pi / u.shape[-1]


def mass(u):
    return u.sum(-1) * 2 * np.pi / u.shape[-1]


def generate():
    t0 = time.time()
    s, x = SPEC, grid(SPEC["points"])
    b, w = s["benchmark"], s["sweep"]
    data = {"x": x, "benchmark_u0": b["offset"] + np.sin(x), "sine_u0": np.sin(x), "benchmark_exact": exact(x, s["t_end"], b["nu"], b["offset"])[0]}
    gap = 0.0
    for nu in w["nu"]:
        for t in (1.0, 2.0, 3.0):
            data[f"sweep_exact_nu{nu}_t{t:.0f}"] = exact(x, t, nu)[0]
            if nu >= 0.05:
                gap = max(gap, float(abs(series(x, t, nu) - data[f"sweep_exact_nu{nu}_t{t:.0f}"]).max()))
    data["null_exact"] = np.exp(-s["null"]["nu"] * s["t_end"]) * np.sin(x)
    np.savez_compressed(OUT / "initial_conditions.npz", **data)
    write_json("grid_config.json", s)
    finish("generate", t0, max_abs_difference_integral_vs_series_nu_ge_0_05=gap)


def benchmark():
    t0 = time.time()
    s, z = spec(), arrays("initial_conditions.npz")
    nu, off, dt, end = s["benchmark"]["nu"], s["benchmark"]["offset"], s["dt"], s["t_end"]
    t, u = solve(BURGERS, z["benchmark_u0"], nu, dt, end)
    ref = z["benchmark_exact"]
    write_json("burgers_benchmark.json", {"nu": nu, "relative_l2_error": rel(u[-1], ref), "max_abs_error": float(abs(u[-1] - ref).max()),
                                          "initial_mass": float(mass(u[0])), "max_abs_mass_change": float(abs(mass(u) - mass(u[0])).max()), "steps": len(t) - 1})
    np.savez_compressed(OUT / "burgers_profiles.npz", x=z["x"], t=t, u=u, exact=ref)
    rows = []
    for n in s["grid_convergence_points"]:
        x = grid(n)
        v = solve(BURGERS, off + np.sin(x), nu, dt, end)[1][-1]
        rows.append({"points": n, "relative_l2_error": rel(v, exact(x, end, nu, off)[0]), "observed_order": ""})
        if len(rows) > 1:
            rows[-1]["observed_order"] = np.log2(rows[-2]["relative_l2_error"] / rows[-1]["relative_l2_error"])
    write_csv("grid_convergence.csv", rows)
    c, rows = s["time_convergence"], []
    fine = solve(BURGERS, z["benchmark_u0"], nu, c["reference_dt"], end)[1][-1]
    for scheme in c["schemes"]:
        prev = None
        for h in c["dt"]:
            v = solve(BURGERS, z["benchmark_u0"], nu, h, end, scheme)[1][-1]
            e = rel(v, fine)
            rows.append({"scheme": scheme, "dt": h, "time_error": e, "observed_order": "" if prev is None else np.log2(prev / e), "total_error_vs_exact": rel(v, ref)})
            prev = e
    write_csv("time_convergence.csv", rows)
    write_csv("step_error_estimate.csv", estimator(z["benchmark_u0"], nu, c["dt"]))
    finish("benchmark", t0)


def estimator(u0, nu, steps):
    """Compare skfdiff's internal one-step error estimate with the true one-step error (same grid)."""
    from skfdiff import Model
    from skfdiff.core.temporal_schemes import get_temporal_scheme
    model = Model(BURGERS, "U(x)", parameters="nu", boundary_conditions="periodic")
    fields = model.Fields(x=grid(len(u0)), U=u0, nu=nu)
    rows = []
    for name in ("ROS3PRL", "RODASPR"):
        for h in steps:
            scheme = get_temporal_scheme(name)(model)
            _, new, est = scheme._fixed_step(0.0, fields.copy(), h)
            true = solve(BURGERS, u0, nu, h / 64, h)[1][-1]
            v = np.array(new["U"].values)
            rows.append({"scheme": name, "dt": h, "estimated_error": float(est), "true_error": float(abs(v - true).max()), "max_abs_update": float(abs(v - u0).max())})
    return rows


def sweep():
    t0 = time.time()
    s, z = spec(), arrays("initial_conditions.npz")
    w = s["sweep"]
    rows, ext, curves, prof = [], [], [], {"x": z["x"]}
    for nu in w["nu"]:
        for n in w["extended_points"]:
            x = grid(n)
            t, u = solve(BURGERS, np.sin(x), nu, s["dt"], w["extended_t_end"])
            g, e, m = abs(slope(u)).max(1), energy(u), mass(u)
            ge = np.array([1.0] + [abs(exact([np.pi], v, nu)[1][0]) for v in t[1:]])  # steepest point is x = pi
            curves += [{"nu": nu, "points": n, "t": f"{a:.2f}", "max_abs_gradient": b, "exact_max_abs_gradient": c, "energy": d} for a, b, c, d in zip(t, g, ge, e)]
            one = int(np.argmin(abs(t - s["t_end"])))
            if n == s["points"]:
                k = slice(0, one + 1)
                rows.append({"nu": nu, "relative_l2_error_t1": rel(u[one], z[f"sweep_exact_nu{nu}_t1"]), "peak_gradient_to_t1": g[k].max(), "time_of_peak_to_t1": t[g[k].argmax()],
                             "exact_peak_gradient_to_t1": ge[k].max(), "energy_t0": e[0], "energy_t1": e[one], "energy_ratio_t1": e[one] / e[0],
                             "energy_strictly_decreasing": int((np.diff(e[k]) < 0).all()), "max_abs_mass_to_t1": abs(m[k]).max()})
                prof.update({f"nu{nu}_t{int(v)}": u[int(np.argmin(abs(t - v)))] for v in (1, 2, 3)})
            row = {"nu": nu, "points": n, "peak_gradient": g.max(), "time_of_peak": t[g.argmax()], "exact_peak_gradient": ge.max(), "exact_time_of_peak": t[ge.argmax()]}
            for v in (1.0, 2.0, 3.0):
                row[f"relative_l2_error_t{v:.0f}"] = rel(u[int(np.argmin(abs(t - v)))], exact(x, v, nu)[0])
            row["max_overshoot_above_initial"] = max(0.0, u.max() - 1)
            row["cell_reynolds_t0"] = 2 * np.pi / n / nu
            ext.append(row)
    write_csv("viscosity_sweep.csv", rows)
    write_csv("viscosity_extended.csv", ext)
    write_csv("viscosity_time_series.csv", curves)
    np.savez_compressed(OUT / "sweep_profiles.npz", **prof)
    finish("sweep", t0)


def spectrum(u):
    p = abs(np.fft.rfft(u) / len(u)) ** 2
    p[1:-1] *= 2
    return p


def null():
    t0 = time.time()
    s, z = spec(), arrays("initial_conditions.npz")
    nu = s["null"]["nu"]
    t, u = solve(DIFFUSION, z["sine_u0"], nu, s["dt"], s["t_end"])
    _, v = solve(BURGERS, z["sine_u0"], nu, s["dt"], s["t_end"])
    high = lambda a: float(spectrum(a)[2:].sum() / spectrum(a).sum())
    amp = [2 * abs(np.fft.rfft(a)[1]) / len(a) for a in u]
    write_json("diffusion_null.json", {"nu": nu, "relative_l2_error": rel(u[-1], z["null_exact"]), "max_high_mode_energy_fraction": max(high(a) for a in u),
                                       "fitted_decay_rate": float(-np.polyfit(t, np.log(amp), 1)[0]), "positive_control_burgers_high_mode_fraction": high(v[-1])})
    write_csv("null_time_series.csv", [{"t": f"{a:.2f}", "amplitude": b, "exact_amplitude": np.exp(-nu * a), "diffusion_high_mode_fraction": high(c), "burgers_high_mode_fraction": high(d)}
                                       for a, b, c, d in zip(t, amp, u, v)])
    np.savez_compressed(OUT / "null_profiles.npz", x=z["x"], diffusion=u[-1], burgers=v[-1], exact=z["null_exact"])
    finish("null", t0)


def aggregate():
    t0 = time.time()
    b, d = (json.loads(locate(n).read_text()) for n in ("burgers_benchmark.json", "diffusion_null.json"))
    w = sorted(read_csv("viscosity_sweep.csv"), key=lambda r: -float(r["nu"]))
    peaks = np.array([float(r["peak_gradient_to_t1"]) for r in w])
    tables = [read_csv(n) for n in ("viscosity_sweep.csv", "viscosity_extended.csv", "viscosity_time_series.csv", "null_time_series.csv", "grid_convergence.csv", "time_convergence.csv", "step_error_estimate.csv")]
    finite = all(np.isfinite(float(v)) for rows in tables for r in rows for k, v in r.items() if k != "scheme" and v != "")
    checks = [("1_benchmark_error", b["relative_l2_error"], "< 1e-2", b["relative_l2_error"] < 1e-2),
              ("1_mass_change", b["max_abs_mass_change"], "< 1e-4", b["max_abs_mass_change"] < 1e-4),
              ("2_peak_gradient_smallest_increase", np.diff(peaks).min(), "> 0 as nu falls", bool((np.diff(peaks) > 0).all())),
              ("2_energy_decreases_for_every_nu", max(float(r["energy_ratio_t1"]) for r in w), "< 1 and monotone", all(float(r["energy_ratio_t1"]) < 1 and r["energy_strictly_decreasing"] == "1" for r in w)),
              ("3_null_error", d["relative_l2_error"], "< 5e-3", d["relative_l2_error"] < 5e-3),
              ("3_null_high_mode_energy", d["max_high_mode_energy_fraction"], "< 1e-6", d["max_high_mode_energy_fraction"] < 1e-6),
              ("4_outputs_finite", float(finite), "all finite", finite)]
    write_csv("summary_metrics.csv", [{"criterion": a, "observed": v, "limit": c, "passed": int(p)} for a, v, c, p in checks])
    report = {"synthetic_data": True, "criteria": {a: {"observed": v, "limit": c, "passed": bool(p)} for a, v, c, p in checks}, "one_vs_two_slots": "not measured",
              "benchmark": b, "null": d}
    write_json("validation_report.json", report)
    print(json.dumps(report, default=lambda v: v.item()))
    finish("aggregate", t0)


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t0 = time.time()
    b, p, n = arrays("burgers_profiles.npz"), arrays("sweep_profiles.npz"), arrays("null_profiles.npz")
    nus = spec()["sweep"]["nu"]
    ic = arrays("initial_conditions.npz")
    f = lambda rows, k: np.array([float(r[k]) for r in rows])

    def save(fig, name):
        for ax in fig.axes:
            if ax.get_label() != "<colorbar>":
                ax.grid(alpha=0.3)
        fig.savefig(OUT / name, dpi=140)
        plt.close(fig)

    fig, ax = plt.subplots(1, 3, figsize=(15, 4.4), constrained_layout=True)
    im = ax[0].pcolormesh(b["x"], b["t"], b["u"], cmap="viridis", shading="nearest", rasterized=True)
    fig.colorbar(im, ax=ax[0], label="u", shrink=0.9)
    ax[0].set(title="Wave travelling and steepening (ν = 0.05)", xlabel="x", ylabel="time")
    ax[1].plot(b["x"], b["u"][0], ":", color="#777777", label="initial state")
    ax[1].plot(b["x"], b["exact"], color="black", lw=1.2, label="exact, t = 1")
    ax[1].plot(b["x"][::6], b["u"][-1][::6], "o", ms=4, color=COL[0.05], label="skfdiff, t = 1 (every 6th point)")
    ax[1].set(title="Numerical and exact profiles", xlabel="x", ylabel="u", ylim=(-0.15, 2.65))
    ax[1].legend(fontsize=8, loc="upper right")
    ax[2].plot(b["x"], 1000 * (b["u"][-1] - b["exact"]), color=COL[0.05])
    ax[2].set(title="Error at t = 1", xlabel="x", ylabel="numerical minus exact (×10⁻³)")
    save(fig, "burgers_benchmark_profile.png")

    ts = read_csv("viscosity_time_series.csv")
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.4), constrained_layout=True)
    for nu in nus:
        g = [r for r in ts if float(r["nu"]) == nu and r["points"] == "256"]
        ax[0].plot(p["x"], p[f"nu{nu}_t1"], color=COL[nu], label=f"ν = {nu}")
        ax[1].plot(f(g, "t"), f(g, "exact_max_abs_gradient"), color="black", lw=0.8, ls="--", label="exact" if nu == nus[0] else None)
        ax[1].plot(f(g, "t"), f(g, "max_abs_gradient"), color=COL[nu], label=f"ν = {nu}")
        ax[2].plot(f(g, "t"), f(g, "energy") / float(g[0]["energy"]), color=COL[nu], label=f"ν = {nu}")
    ax[0].set(title="Profiles at t = 1", xlabel="x", ylabel="u")
    ax[1].set(title="Steepest gradient, 256 points", xlabel="time", ylabel="max |∂u/∂x|", yscale="log")
    ax[2].set(title="Kinetic energy", xlabel="time", ylabel="E(t) / E(0)")
    for a in ax[1:]:
        a.axvline(1, color="#777777", lw=0.8, ls=":")
    for a in ax:
        a.legend(fontsize=8)
    save(fig, "viscosity_sweep_steepening.png")

    nt = read_csv("null_time_series.csv")
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.4), constrained_layout=True)
    ax[0].plot(f(nt, "t"), f(nt, "exact_amplitude"), color="black", lw=1.2, label="exact exp(-νt)")
    ax[0].plot(f(nt, "t")[::5], f(nt, "amplitude")[::5], "o", ms=4, color=COL[0.1], label="skfdiff, linear diffusion")
    ax[0].set(title="Amplitude decay of the null (ν = 0.10)", xlabel="time", ylabel="amplitude of sin x")
    ax[1].plot(n["x"], n["diffusion"], color=COL[0.1], label="linear diffusion")
    ax[1].plot(n["x"], n["burgers"], color="#aa3377", label="Burgers, same ν")
    ax[1].set(title="Profiles at t = 1", xlabel="x", ylabel="u")
    k = np.arange(0, 21)
    for key, col, mk, lab in (("diffusion", COL[0.1], "o", "linear diffusion"), ("burgers", "#aa3377", "s", "Burgers, same ν")):
        q = spectrum(n[key])
        ax[2].semilogy(k[1:], np.maximum(q / q.sum(), 1e-36)[1:21], mk + "-", ms=4, color=col, label=lab)
    ax[2].set(title="Energy in each Fourier mode at t = 1", xlabel="mode k", ylabel="fraction of total energy", xticks=range(0, 21, 4))
    for a in ax:
        a.legend(fontsize=8)
    save(fig, "linear_diffusion_null_check.png")

    gc, tc, se = read_csv("grid_convergence.csv"), read_csv("time_convergence.csv"), read_csv("step_error_estimate.csv")
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.4), constrained_layout=True)
    ax[0].plot(p["x"], ic["sweep_exact_nu0.01_t2"], color="black", lw=1.2, label="exact")
    ax[0].plot(p["x"], p["nu0.01_t2"], "o-", ms=3.5, lw=0.8, color=COL[0.01], label="skfdiff, 256 points")
    ax[0].set(title="After the fixed horizon: ν = 0.01, t = 2", xlabel="x (zoom on the front)", ylabel="u", xlim=(2.6, 3.7))
    ax[1].loglog(f(gc, "points"), f(gc, "relative_l2_error"), "o-", color=COL[0.05], label="grid error (ν = 0.05, t = 1)")
    ax[1].loglog(f(gc, "points"), float(gc[0]["relative_l2_error"]) * (64 / f(gc, "points")) ** 2, ":", color="black", label="second-order slope")
    ax[1].set(title="Grid convergence", xlabel="grid points", ylabel="relative L2 error")
    ax[1].set_xticks(f(gc, "points"), [r["points"] for r in gc])
    ax[1].minorticks_off()
    for name, col in zip(("Theta", "ROS2", "ROS3PRL", "RODASPR"), ("#777777", "#ccbb44", "#4477aa", "#aa3377")):
        g = [r for r in tc if r["scheme"] == name]
        ax[2].loglog(f(g, "dt"), f(g, "time_error"), "o-", color=col, label=name)
    ax[2].set_xticks(sorted({float(r["dt"]) for r in tc}), ["0.0125", "0.025", "0.05", "0.1"])
    ax[2].minorticks_off()
    ax[2].set(title="Time-step convergence (fixed steps)", xlabel="time step", ylabel="relative L2 error from time stepping")
    for a in ax:
        a.legend(fontsize=8)
    save(fig, "resolution_limits.png")

    names = ["grid_config.json", "initial_conditions.npz", "burgers_benchmark.json", "burgers_profiles.npz", "grid_convergence.csv", "time_convergence.csv", "step_error_estimate.csv",
             "viscosity_sweep.csv", "viscosity_extended.csv", "viscosity_time_series.csv", "sweep_profiles.npz", "diffusion_null.json", "null_time_series.csv", "null_profiles.npz",
             "summary_metrics.csv", "validation_report.json"]
    names += [f"stage-{k}.json" for k in ("generate", "benchmark", "sweep", "null", "aggregate")]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:
        for name in names:
            tar.add(locate(name), arcname=name)
    finish("render", t0)


if __name__ == "__main__":
    {"generate": generate, "benchmark": benchmark, "sweep": sweep, "diffusion-null": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
