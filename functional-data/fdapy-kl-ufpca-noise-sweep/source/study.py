# Workflow glue (MIT-style). FDApy 1.0.3 (MIT) is an unmodified dependency. All data are synthetic (seed 42).
"""UFPCA recovery of a known Karhunen-Loeve (Fourier) functional process under noise and sample size."""
import csv, json, os, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings("ignore")
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
_trap = getattr(np, "trapezoid", None) or np.trapz
SEED = 42
GRID = 101
K = 5
LAM = [1.0, 0.5, 0.25, 0.125, 0.0625]
REPS = 20
SIGMAS = (0.0, 0.1, 0.25, 0.5, 1.0)
N_FIXED = 200
NS = (25, 50, 100, 200, 400, 800)
SIGMA_FIXED = 0.25


def locate(name):
    p = OUT / name
    if p.is_file():
        return p
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(header); w.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as h:
        return list(csv.DictReader(h))


def truth():
    from FDApy.simulation import KarhunenLoeve
    t = np.linspace(0, 1, GRID)
    kl = KarhunenLoeve(basis_name="fourier", n_functions=K, argvals=None, random_state=SEED)
    from FDApy.representation import DenseArgvals
    kl = KarhunenLoeve(basis_name="fourier", n_functions=K, argvals=DenseArgvals({"input_dim_0": t}), random_state=SEED)
    kl.new(n_obs=2)
    return t, np.asarray(kl.basis.values)


def one_fit(t, phi, n, sigma, rng, lam=LAM):
    from FDApy.representation import DenseFunctionalData, DenseArgvals, DenseValues
    from FDApy.preprocessing import UFPCA
    sc = rng.standard_normal((n, K)) * np.sqrt(np.array(lam))
    x = sc @ phi + sigma * rng.standard_normal((n, GRID))
    fd = DenseFunctionalData(DenseArgvals({"input_dim_0": t}), DenseValues(x))
    t0 = time.perf_counter()
    u = UFPCA(n_components=K); u.fit(fd)
    dt = time.perf_counter() - t0
    ev = np.asarray(u.eigenvalues)
    ef = np.asarray(u.eigenfunctions.values)
    align = [abs(float(_trap(ef[k] * phi[k], t))) / max(float(np.sqrt(_trap(ef[k] ** 2, t))), 1e-12) for k in range(K)]
    return ev, align, dt


def sweep(kind):
    t, phi = truth()
    rng = np.random.default_rng(SEED + (1 if kind == "noise" else 2))
    conds = [(N_FIXED, s) for s in SIGMAS] if kind == "noise" else [(n, SIGMA_FIXED) for n in NS]
    rows, tim = [], []
    for n, s in conds:
        for r in range(REPS):
            ev, al, dt = one_fit(t, phi, n, s, rng)
            row = [n, s, r] + [f"{v:.6f}" for v in ev] + [f"{v:.6f}" for v in al]
            rows.append(row); tim.append([n, s, r, f"{dt:.4f}"])
    hdr = ["n_obs", "sigma", "rep"] + [f"ev{k+1}" for k in range(K)] + [f"align{k+1}" for k in range(K)]
    write_csv(f"{kind}-replicates.csv", hdr, rows)
    write_csv(f"timings-{kind}.csv", ["n_obs", "sigma", "rep", "fit_seconds"], tim)


def prepare():
    spec = {"seed": SEED, "data_origin": "synthetic", "process": "Karhunen-Loeve, Fourier basis, Gaussian scores",
            "grid_points": GRID, "n_components": K, "true_eigenvalues": LAM, "replicates": REPS,
            "noise_sweep": {"n_obs": N_FIXED, "sigma": list(SIGMAS)},
            "sample_sweep": {"n_obs": list(NS), "sigma": SIGMA_FIXED},
            "null": "pure white noise, no signal"}
    (OUT / "scenario-spec.json").write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n")


def null_control():
    t, phi = truth()
    rng = np.random.default_rng(SEED + 3)
    rows = []
    for r in range(REPS):
        ev, al, _ = one_fit(t, phi, N_FIXED, 1.0, rng, lam=[0.0] * K)
        rows.append([r] + [f"{v:.6f}" for v in ev] + [f"{v:.6f}" for v in al])
    write_csv("null-control.csv", ["rep"] + [f"ev{k+1}" for k in range(K)] + [f"align{k+1}" for k in range(K)], rows)


def summarize(rows):
    out = {}
    for r in rows:
        out.setdefault((int(r["n_obs"]), float(r["sigma"])), []).append(r)
    res = []
    for (n, s), rs in sorted(out.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        rel1 = np.mean([abs(float(r["ev1"]) - LAM[0]) / LAM[0] for r in rs])
        relall = np.mean([[abs(float(r[f"ev{k+1}"]) - LAM[k]) / LAM[k] for k in range(K)] for r in rs])
        a1 = np.mean([float(r["align1"]) for r in rs])
        a5 = np.mean([float(r["align5"]) for r in rs])
        amean = np.mean([[float(r[f"align{k+1}"]) for k in range(K)] for r in rs])
        res.append([n, s, len(rs), f"{rel1:.4f}", f"{relall:.4f}", f"{a1:.4f}", f"{a5:.4f}", f"{amean:.4f}"])
    return res


def aggregate():
    hdr = ["n_obs", "sigma", "reps", "rel_err_ev1", "rel_err_ev_mean", "align1_mean", "align5_mean", "align_mean"]
    ns, ss = summarize(read_csv("noise-replicates.csv")), summarize(read_csv("sample-replicates.csv"))
    write_csv("noise-metrics.csv", hdr, ns); write_csv("sample-metrics.csv", hdr, ss)
    nul = read_csv("null-control.csv")
    nul_align = float(np.mean([float(r["align1"]) for r in nul]))
    nul_ev1 = float(np.mean([float(r["ev1"]) for r in nul]))
    c = []
    n0 = [r for r in ns if float(r[1]) == 0.0][0]
    c.append(["zero_noise_align1_ge_0.99", float(n0[5]), 0.99, float(n0[5]) >= 0.99])
    c.append(["zero_noise_ev1_rel_err_le_0.15", float(n0[3]), 0.15, float(n0[3]) <= 0.15])
    a = [float(r[5]) for r in ns]
    c.append(["align1_nonincreasing_with_noise_tol0.02", a[0] - a[-1], 0.0, all(a[i + 1] <= a[i] + 0.02 for i in range(len(a) - 1))])
    b = [float(r[3]) for r in ss]
    c.append(["ev1_error_smaller_n800_than_n25", b[0] - b[-1], 0.0, b[-1] < b[0]])
    c.append(["null_align1_le_0.5", nul_align, 0.5, nul_align <= 0.5])
    write_csv("validation.csv", ["criterion", "observed", "threshold", "pass"], c)
    (OUT / "validation-report.json").write_text(json.dumps(
        {"null_ev1_mean": nul_ev1, "criteria": [{"name": x[0], "observed": x[1], "threshold": x[2], "pass": bool(x[3])} for x in c]}, indent=2) + "\n")
    write_csv("metrics-summary.csv", hdr, ns + ss)


BUNDLE = ("scenario-spec.json", "noise-replicates.csv", "sample-replicates.csv", "null-control.csv", "noise-metrics.csv",
          "sample-metrics.csv", "timings-noise.csv", "timings-sample.csv", "validation.csv", "validation-report.json",
          "metrics-summary.csv")


def render():
    import matplotlib.pyplot as plt
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name)
            info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            with open(locate(name), "rb") as h:
                bundle.addfile(info, h)
    ns, ss = read_csv("noise-metrics.csv"), read_csv("sample-metrics.csv")
    fig, ax = plt.subplots(1, 2, figsize=(10, 4.2))
    ax[0].plot([float(r["sigma"]) for r in ns], [float(r["align1_mean"]) for r in ns], "o-", label="PC1")
    ax[0].plot([float(r["sigma"]) for r in ns], [float(r["align5_mean"]) for r in ns], "s-", label="PC5")
    ax[0].set_xlabel("noise sigma"); ax[0].set_ylabel("|cos| eigenfunction alignment"); ax[0].set_title("Eigenfunction recovery vs noise (synthetic)")
    ax[0].legend(); ax[0].grid(alpha=0.3)
    ax[1].plot([float(r["sigma"]) for r in ns], [float(r["rel_err_ev1"]) for r in ns], "o-", color="#cc3311")
    ax[1].set_xlabel("noise sigma"); ax[1].set_ylabel("relative error of eigenvalue 1"); ax[1].set_title("Eigenvalue bias vs noise"); ax[1].grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "fig_noise_sweep.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(1, 2, figsize=(10, 4.2))
    ax[0].semilogx([int(r["n_obs"]) for r in ss], [float(r["rel_err_ev_mean"]) for r in ss], "o-", color="#0077bb")
    ax[0].set_xlabel("sample size n"); ax[0].set_ylabel("mean relative eigenvalue error"); ax[0].set_title("Sample-size sweep (sigma=0.25)"); ax[0].grid(alpha=0.3)
    ax[1].semilogx([int(r["n_obs"]) for r in ss], [float(r["align_mean"]) for r in ss], "s-", color="#009988")
    ax[1].set_xlabel("sample size n"); ax[1].set_ylabel("mean alignment (5 PCs)"); ax[1].set_title("Eigenfunction alignment"); ax[1].grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "fig_sample_sweep.png", dpi=150); plt.close(fig)
    nul = read_csv("null-control.csv")
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.boxplot([[float(r[f"ev{k+1}"]) for r in nul] for k in range(K)])
    ax.set_xticklabels([f"ev{k+1}" for k in range(K)])
    ax.set_title("Null control: white noise only (sigma=1)"); ax.set_ylabel("estimated eigenvalue"); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "fig_null_control.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    c = sys.argv[1]
    {"prepare": prepare, "noise": lambda: sweep("noise"), "sample": lambda: sweep("sample"), "null-control": null_control,
     "aggregate": aggregate, "render": render}[c]()
