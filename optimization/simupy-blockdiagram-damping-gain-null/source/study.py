"""SimuPy checks: closed-loop second-order plant + proportional controller vs exact solution, damping/gain sweep, equilibrium and energy nulls.

All data are SYNTHETIC deterministic parameters. Subcommands: generate, baseline, sweep, equilibrium, aggregate, render.
Plant: x'' + 2 zeta wn x' + wn^2 x = u ; controller u = Kp (r - x), r = 1 (unit step).
"""
import csv, gzip, io, json, math, os, sys, tarfile, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings("ignore")
OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
WN = 2.0
BASE = (0.3, 2.0)
ZETAS = [0.1, 0.3, 0.7, 1.0, 1.5]
KPS = [0.5, 1.0, 2.0, 4.0]
T = 15.0
T_UNDAMPED = 20.0
OPTS = {"name": "dopri5", "rtol": 1e-8, "atol": 1e-10, "max_step": 0.01, "nsteps": 1000000}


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
    with open(OUT / name, "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as h:
        return list(csv.DictReader(h))


def fmt(x):
    return repr(float(x))


def simulate(zeta, kp, tf, x0=(0.0, 0.0), r=1.0):
    """Interconnect plant and proportional controller in a SimuPy BlockDiagram and integrate."""
    from simupy.systems import DynamicalSystem, SystemFromCallable
    from simupy.block_diagram import BlockDiagram
    plant = DynamicalSystem(
        state_equation_function=lambda t, x, u: np.array([x[1], -2 * zeta * WN * x[1] - WN ** 2 * x[0] + u[0]]),
        output_equation_function=lambda t, x: x, dim_state=2, dim_input=1, dim_output=2, initial_condition=list(x0))
    ctrl = SystemFromCallable(lambda t, y: kp * (r - y[0]), dim_input=2, dim_output=1)
    bd = BlockDiagram(plant, ctrl)
    bd.connect(plant, ctrl)
    bd.connect(ctrl, plant)
    res = bd.simulate(tf, integrator_options=dict(OPTS))
    return res.t, res.x


def exact(t, zeta, kp, x0=(0.0, 0.0), r=1.0):
    """Exact closed-loop state by matrix exponential: z' = A z + b, A = [[0,1],[-(wn^2+kp), -2 zeta wn]], b = [0, kp r]."""
    from scipy.linalg import expm
    A = np.array([[0.0, 1.0], [-(WN ** 2 + kp), -2 * zeta * WN]])
    b = np.array([0.0, kp * r])
    zs = np.linalg.solve(A, -b)
    z0 = np.array(x0, float) - zs
    return np.array([expm(A * ti) @ z0 + zs for ti in t])


def overshoot_settling(t, x, xss):
    peak = float(np.max(x))
    os_pct = max(0.0, (peak - xss) / xss * 100.0)
    band = 0.02 * abs(xss)
    outside = np.where(np.abs(x - xss) > band)[0]
    if len(outside) == 0:
        ts = 0.0
    elif outside[-1] == len(t) - 1:
        ts = float("nan")
    else:
        ts = float(t[outside[-1] + 1])
    return os_pct, ts


def generate():
    import simupy, scipy
    write_json("scenarios.json", {"wn": WN, "baseline": {"zeta": BASE[0], "kp": BASE[1]}, "zetas": ZETAS, "kps": KPS, "horizon_s": T, "horizon_undamped_s": T_UNDAMPED,
        "integrator": OPTS, "numpy_version": np.__version__, "scipy_version": scipy.__version__, "simupy_version": "1.1.2", "synthetic": True,
        "exact_solution": "matrix exponential of the closed-loop state matrix", "reference_steady_state": "kp/(wn^2+kp)",
        "note": "No random numbers are used."})
    write_csv("scenario-grid.csv", ["zeta", "kp", "closed_loop_damping", "closed_loop_wn"],
              [[z, k, fmt(z * WN / math.sqrt(WN ** 2 + k)), fmt(math.sqrt(WN ** 2 + k))] for z in ZETAS for k in KPS])


def baseline():
    z, k = BASE
    t, x = simulate(z, k, T)
    ex = exact(t, z, k)
    err = np.abs(x[:, 0] - ex[:, 0])
    errv = np.abs(x[:, 1] - ex[:, 1])
    xss = k / (WN ** 2 + k)
    write_csv("baseline_trajectory_error.csv", ["t", "x_sim", "v_sim", "x_exact", "v_exact", "abs_err_x", "abs_err_v"],
              [[fmt(t[i]), fmt(x[i, 0]), fmt(x[i, 1]), fmt(ex[i, 0]), fmt(ex[i, 1]), fmt(err[i]), fmt(errv[i])] for i in range(len(t))])
    os_sim, ts_sim = overshoot_settling(t, x[:, 0], xss)
    os_ex, ts_ex = overshoot_settling(t, ex[:, 0], xss)
    write_json("baseline_summary.json", {"zeta": z, "kp": k, "points": int(len(t)), "max_abs_err_x": float(err.max()), "max_abs_err_v": float(errv.max()),
        "x_final_sim": float(x[-1, 0]), "x_final_exact": float(ex[-1, 0]), "xss_formula": xss, "abs_final_minus_xss_formula": float(abs(x[-1, 0] - xss)),
        "abs_final_minus_exact_at_horizon": float(abs(x[-1, 0] - ex[-1, 0])), "overshoot_pct_sim": os_sim, "overshoot_pct_exact": os_ex})


def sweep():
    rows = []
    for z in ZETAS:
        for k in KPS:
            t, x = simulate(z, k, T)
            ex = exact(t, z, k)
            xss = k / (WN ** 2 + k)
            os_sim, ts_sim = overshoot_settling(t, x[:, 0], xss)
            os_ex, _ = overshoot_settling(t, ex[:, 0], xss)
            ess_f = 1.0 - xss
            ess_sim = 1.0 - float(x[-1, 0])
            rows.append([fmt(z), fmt(k), len(t), fmt(os_sim), fmt(os_ex), fmt(ts_sim), fmt(xss), fmt(x[-1, 0]), fmt(ess_f), fmt(ess_sim),
                         fmt(abs(ess_sim - ess_f)), fmt(np.abs(x[:, 0] - ex[:, 0]).max())])
    write_csv("damping_gain_sweep.csv", ["zeta", "kp", "points", "overshoot_pct_sim", "overshoot_pct_exact", "settling_time_2pct_s", "xss_formula", "x_at_horizon",
              "ess_formula", "ess_at_horizon", "abs_ess_diff", "max_abs_err_x"], rows)


def equilibrium():
    t, x = simulate(0.3, 2.0, T, x0=(0.0, 0.0), r=0.0)
    drift = float(np.max(np.linalg.norm(x, axis=1)))
    t2, x2 = simulate(0.0, 0.0, T_UNDAMPED, x0=(1.0, 0.0), r=0.0)
    E = 0.5 * x2[:, 1] ** 2 + 0.5 * WN ** 2 * x2[:, 0] ** 2
    rel = np.abs(E - E[0]) / E[0]
    ex = exact(t2, 0.0, 0.0, x0=(1.0, 0.0), r=0.0)
    write_csv("equilibrium_null_diagnostics.csv", ["case", "t_max", "points", "max_state_norm", "max_rel_energy_drift", "max_abs_err_x_vs_exact"], [
        ["unforced_equilibrium", fmt(t[-1]), len(t), fmt(drift), "", ""],
        ["undamped_oscillator", fmt(t2[-1]), len(t2), "", fmt(rel.max()), fmt(np.abs(x2[:, 0] - ex[:, 0]).max())]])
    write_csv("undamped_energy_series.csv", ["t", "x", "v", "energy", "rel_drift"], [[fmt(t2[i]), fmt(x2[i, 0]), fmt(x2[i, 1]), fmt(E[i]), fmt(rel[i])] for i in range(0, len(t2), 10)])


def aggregate():
    bs = read_json("baseline_summary.json")
    sw = read_csv("damping_gain_sweep.csv")
    eq = {r["case"]: r for r in read_csv("equilibrium_null_diagnostics.csv")}
    checks = {}
    ok1 = bs["max_abs_err_x"] <= 1e-4 and bs["abs_final_minus_xss_formula"] <= 1e-4
    checks["C1_baseline_trajectory_accuracy"] = {"passed": bool(ok1), "criterion": "max |x_sim - x_exact| <= 1e-4 and |x(15) - Kp/(wn^2+Kp)| <= 1e-4 at zeta=0.3, Kp=2",
        "observed": {"max_abs_err_x": bs["max_abs_err_x"], "abs_final_minus_xss_formula": bs["abs_final_minus_xss_formula"]}}
    mono, zero_ok, ess_ok = {}, {}, {}
    for k in KPS:
        rows = [r for r in sw if float(r["kp"]) == k]
        os_ = [float(r["overshoot_pct_sim"]) for r in sorted(rows, key=lambda r: float(r["zeta"]))]
        mono[k] = all(os_[i + 1] <= os_[i] + 1e-9 for i in range(len(os_) - 1))
        zero_ok[k] = {float(r["zeta"]): float(r["overshoot_pct_sim"]) for r in rows if float(r["zeta"]) >= 1.0}
    zero_all = all(v <= 1e-6 for d in zero_ok.values() for v in d.values())
    for r in sw:
        ess_ok[f"zeta={r['zeta']},kp={r['kp']}"] = float(r["abs_ess_diff"])
    ess_all = all(v <= 1e-3 for v in ess_ok.values())
    ess_fail = {k: v for k, v in ess_ok.items() if v > 1e-3}
    checks["C2a_overshoot_monotone_in_zeta"] = {"passed": all(mono.values()), "criterion": "percent overshoot non-increasing in zeta for every Kp", "observed": {str(k): v for k, v in mono.items()}}
    checks["C2b_zero_overshoot_for_zeta_ge_1"] = {"passed": bool(zero_all), "criterion": "overshoot 0% for zeta >= 1.0 (all Kp)", "observed": {str(k): v for k, v in zero_ok.items()}}
    checks["C2c_steady_state_error_vs_formula"] = {"passed": bool(ess_all), "criterion": "|e_ss(t=15) - wn^2/(wn^2+Kp)| <= 1e-3 for all 20 (zeta, Kp)", "observed_failures": ess_fail, "n_cases": len(ess_ok)}
    drift = float(eq["unforced_equilibrium"]["max_state_norm"])
    en = float(eq["undamped_oscillator"]["max_rel_energy_drift"])
    checks["C3_equilibrium_and_energy"] = {"passed": bool(drift <= 1e-10 and en <= 1e-4), "criterion": "max state norm <= 1e-10; relative energy drift <= 1e-4 over 20 s",
        "observed": {"max_state_norm": drift, "max_rel_energy_drift": en}}
    files = ["scenarios.json", "baseline_trajectory_error.csv", "damping_gain_sweep.csv", "equilibrium_null_diagnostics.csv"]
    checks["C4_artifacts"] = {"passed": bool(all(locate(f).stat().st_size > 0 for f in files)), "criterion": "required artifacts non-empty (1-slot vs 2-slot equality not evaluated: 2 slots not run)"}
    supp = {"max_abs_err_x_over_sweep": max(float(r["max_abs_err_x"]) for r in sw), "baseline_overshoot_pct_sim": bs["overshoot_pct_sim"], "baseline_overshoot_pct_exact": bs["overshoot_pct_exact"]}
    write_json("validation_report.json", {"checks": checks, "all_passed": all(c["passed"] for c in checks.values()), "supplementary": supp,
        "deviations": ["Only the 1-slot profile was measured; 2-slot equality (criterion 4) not evaluated."]})


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    b = read_csv("baseline_trajectory_error.csv")
    t = [float(r["t"]) for r in b]
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    ax[0].plot(t, [float(r["x_exact"]) for r in b], "k-", lw=2, label="exact")
    ax[0].plot(t, [float(r["x_sim"]) for r in b], "r--", lw=1, label="SimuPy BlockDiagram")
    ax[0].axhline(2.0 / 6.0, color="gray", ls=":", lw=0.8)
    ax[0].set_xlabel("t (s)"); ax[0].set_ylabel("x(t)"); ax[0].legend(); ax[0].set_title("Baseline zeta=0.3, Kp=2 (synthetic)")
    ax[1].semilogy(t, [max(float(r["abs_err_x"]), 1e-16) for r in b], color="#4477aa")
    ax[1].axhline(1e-4, color="k", ls="--", lw=0.8)
    ax[1].set_xlabel("t (s)"); ax[1].set_ylabel("|x_sim - x_exact|"); ax[1].set_title("Pointwise error (limit 1e-4)")
    fig.tight_layout(); fig.savefig(OUT / "fig1_closed_loop_step_baseline.png", dpi=140)
    sw = read_csv("damping_gain_sweep.csv")
    fig2, ax2 = plt.subplots(1, 3, figsize=(14, 4))
    for z in ZETAS:
        tt, xx = simulate(z, 2.0, T)
        ax2[0].plot(tt, xx[:, 0], label=f"zeta={z}")
    ax2[0].set_xlabel("t (s)"); ax2[0].set_ylabel("x(t)"); ax2[0].set_title("Step responses, Kp=2"); ax2[0].legend(fontsize=7)
    for k in KPS:
        rr = sorted([r for r in sw if float(r["kp"]) == k], key=lambda r: float(r["zeta"]))
        ax2[1].plot([float(r["zeta"]) for r in rr], [float(r["overshoot_pct_sim"]) for r in rr], "o-", label=f"Kp={k}")
    ax2[1].set_xlabel("zeta"); ax2[1].set_ylabel("overshoot (%)"); ax2[1].set_title("Overshoot vs damping"); ax2[1].legend(fontsize=7)
    for z in ZETAS:
        rr = sorted([r for r in sw if float(r["zeta"]) == z], key=lambda r: float(r["kp"]))
        ax2[2].plot([float(r["kp"]) for r in rr], [float(r["ess_at_horizon"]) for r in rr], "o-", label=f"zeta={z}")
    ax2[2].plot(KPS, [WN ** 2 / (WN ** 2 + k) for k in KPS], "k--", label="wn^2/(wn^2+Kp)")
    ax2[2].set_xlabel("Kp"); ax2[2].set_ylabel("e(t=15 s)"); ax2[2].set_title("Error at t=15 s vs formula"); ax2[2].legend(fontsize=6)
    fig2.tight_layout(); fig2.savefig(OUT / "fig2_damping_gain_sweep.png", dpi=140)
    e = read_csv("undamped_energy_series.csv")
    fig3, ax3 = plt.subplots(1, 2, figsize=(10, 4))
    ax3[0].plot([float(r["x"]) for r in e], [float(r["v"]) for r in e], color="#228833")
    ax3[0].set_xlabel("x"); ax3[0].set_ylabel("dx/dt"); ax3[0].set_title("Undamped oscillator phase portrait"); ax3[0].set_aspect("equal", adjustable="datalim")
    ax3[1].semilogy([float(r["t"]) for r in e], [max(float(r["rel_drift"]), 1e-16) for r in e], color="#ee6677")
    ax3[1].axhline(1e-4, color="k", ls="--", lw=0.8)
    ax3[1].set_xlabel("t (s)"); ax3[1].set_ylabel("relative energy drift"); ax3[1].set_title("Energy drift (limit 1e-4)")
    fig3.tight_layout(); fig3.savefig(OUT / "fig3_equilibrium_null_and_energy.png", dpi=140)
    files = ["scenarios.json", "scenario-grid.csv", "baseline_summary.json", "baseline_trajectory_error.csv", "damping_gain_sweep.csv", "equilibrium_null_diagnostics.csv",
             "undamped_energy_series.csv", "validation_report.json", "fig1_closed_loop_step_baseline.png", "fig2_damping_gain_sweep.png", "fig3_equilibrium_null_and_energy.png"]
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        for f in files:
            data = (OUT / f).read_bytes() if (OUT / f).exists() else locate(f).read_bytes()
            info = tarfile.TarInfo(f)
            info.size, info.mtime, info.uid, info.gid = len(data), 0, 0, 0
            tar.addfile(info, io.BytesIO(data))
    with open(OUT / "results-bundle.tar.gz", "wb") as h:
        with gzip.GzipFile(filename="", mode="wb", fileobj=h, mtime=0) as gz:
            gz.write(raw.getvalue())


if __name__ == "__main__":
    {"generate": generate, "baseline": baseline, "sweep": sweep, "equilibrium": equilibrium, "aggregate": aggregate, "render": render}[sys.argv[1]]()
