"""BayesReconPy (Biswas et al., JOSS 2025, doi:10.21105/joss.08336) probabilistic hierarchical
reconciliation benchmark on the M5 store CA_1, h=1 (11 upper Gaussian + 3,049 bottom PMF series).
Real public base forecasts from supsi-dacd-isaac/BayesReconPy@4dc89792 (data/M5_CA1_basefc.pkl,
SHA-256 checked at image build). bayesreconpy 0.5.2: top-level imports are broken in the wheel, so the
legacy modules (reconc_td_cond, reconc_mix_cond, reconc_gaussian) are imported directly.
No synthetic data."""
import csv, hashlib, json, os, pickle, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings("ignore")
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
DATA = Path("/data/M5_CA1_basefc.pkl")
SHA = "b9ee320c531e1efadf46facac7a3dc5aa7dee547116f132cb5bfe19e372b3975"
SEED, NS = 42, 10000
METHODS = ["base", "bottom-up", "td-cond", "mix-cond", "gaussian"]


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def load():
    d = pickle.load(DATA.open("rb"))
    A = np.asarray(d["A"], dtype=float)
    un, bn = list(d["upper"]), list(d["bottom"])
    mu = np.array([d["upper"][k]["mu"] for k in un], float)
    sd = np.array([d["upper"][k]["sigma"] for k in un], float)
    yu = np.array([d["upper"][k]["actual"] for k in un], float)
    R = np.array([d["upper"][k]["residuals"] for k in un], float).T
    pm = [np.atleast_1d(np.asarray(d["bottom"][k]["pmf"], float)) for k in bn]
    raw_sums = np.array([p.sum() for p in pm])
    pm = [p / p.sum() for p in pm]
    yb = np.array([d["bottom"][k]["actual"] for k in bn], float)
    from bayesreconpy.shrink_cov import _schafer_strimmer_cov
    Sig = np.asarray(_schafer_strimmer_cov(R)["shrink_cov"], float)
    return dict(A=A, un=un, bn=bn, mu=mu, sd=sd, yu=yu, R=R, pm=pm, raw_sums=raw_sums, yb=yb, Sig=Sig)


def pmf_moments(pm):
    m = np.array([np.dot(np.arange(len(p)), p) for p in pm])
    v = np.array([np.dot(np.arange(len(p)) ** 2, p) for p in pm]) - m ** 2
    return m, v


def crps_pmf(p, y):
    F = np.cumsum(p); k = np.arange(len(p))
    H = (k >= y).astype(float)
    tail = 0.0 if y < len(p) else float(y - len(p) + 1)
    return float(np.sum((F - H) ** 2) + tail)


def crps_gauss(m, s, y):
    from scipy.stats import norm
    s = np.maximum(s, 1e-12); z = (y - m) / s
    return s * (z * (2 * norm.cdf(z) - 1) + 2 * norm.pdf(z) - 1 / np.sqrt(np.pi))


def crps_samples(x, y):
    x = np.sort(x); n = len(x)
    e1 = np.mean(np.abs(x - y))
    i = np.arange(1, n + 1)
    e2 = 2 * np.sum((2 * i - n - 1) * x) / (n * n)
    return float(e1 - 0.5 * e2)


def sample_metrics(L, name, B, U, secs, extra=None):
    """B: bottom samples (n_bottom, S); U: upper samples (n_upper, S)."""
    A, yu, yb = L["A"], L["yu"], L["yb"]
    mb, mu_ = B.mean(1), U.mean(1)
    crps_u = np.array([crps_samples(U[i], yu[i]) for i in range(len(yu))])
    crps_b = np.array([crps_samples(B[j].astype(float), yb[j]) for j in range(len(yb))])
    sample_coh = float(np.max(np.abs(A @ B - U)))
    res = dict(method=name, runtime_s=round(secs, 3), n_samples=int(B.shape[1]),
               coherence_inf=float(np.max(np.abs(A @ mb - mu_))), sample_coherence_inf=sample_coh,
               crps_upper_mean=float(crps_u.mean()), crps_bottom_mean=float(crps_b.mean()),
               rmse_upper=float(np.sqrt(np.mean((mu_ - yu) ** 2))), mae_upper=float(np.mean(np.abs(mu_ - yu))),
               rmse_bottom=float(np.sqrt(np.mean((mb - yb) ** 2))), mae_bottom=float(np.mean(np.abs(mb - yb))),
               min_bottom_value=float(B.min()), upper_mean=mu_.tolist(), crps_upper=crps_u.tolist(),
               upper_q05=np.quantile(U, 0.05, axis=1).tolist(), upper_q95=np.quantile(U, 0.95, axis=1).tolist())
    if extra:
        res.update(extra)
    return res


def write(name, res):
    (OUT / f"metrics_{name}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if not isinstance(v, list)}))


def fetch_validate():
    t = time.time()
    h = hashlib.sha256(DATA.read_bytes()).hexdigest()
    assert h == SHA, h
    L = load()
    mb, vb = pmf_moments(L["pm"])
    incoh = np.abs(L["A"] @ mb - L["mu"])
    man = {"source": "supsi-dacd-isaac/BayesReconPy@4dc89792c8ef5c230ff7905c16974dcad98a6149 data/M5_CA1_basefc.pkl",
           "sha256": h, "bytes": DATA.stat().st_size, "A_shape": list(L["A"].shape), "upper_series": L["un"],
           "n_bottom": len(L["bn"]), "residual_rows": int(L["R"].shape[0]),
           "pmf_raw_sum_min": float(L["raw_sums"].min()), "pmf_raw_sum_max": float(L["raw_sums"].max()),
           "pmf_renormalised": True, "pmf_min_value": float(min(p.min() for p in L["pm"])),
           "pmf_max_support": int(max(len(p) for p in L["pm"])),
           "base_incoherence_inf": float(incoh.max()), "base_incoherence_by_upper": dict(zip(L["un"], incoh.round(4).tolist())),
           "seconds": round(time.time() - t, 2)}
    assert L["A"].shape == (11, 3049)
    (OUT / "dataset_manifest.json").write_text(json.dumps(man, indent=1))
    print(json.dumps(man))


def base_and_bu():
    L = load(); A = L["A"]
    t = time.time()
    mb, vb = pmf_moments(L["pm"])
    crps_u = crps_gauss(L["mu"], L["sd"], L["yu"])
    crps_b = np.array([crps_pmf(p, y) for p, y in zip(L["pm"], L["yb"])])
    base = dict(method="base", runtime_s=round(time.time() - t, 3), n_samples=0,
                coherence_inf=float(np.max(np.abs(A @ mb - L["mu"]))), sample_coherence_inf=None,
                crps_upper_mean=float(crps_u.mean()), crps_bottom_mean=float(crps_b.mean()),
                rmse_upper=float(np.sqrt(np.mean((L["mu"] - L["yu"]) ** 2))), mae_upper=float(np.mean(np.abs(L["mu"] - L["yu"]))),
                rmse_bottom=float(np.sqrt(np.mean((mb - L["yb"]) ** 2))), mae_bottom=float(np.mean(np.abs(mb - L["yb"]))),
                min_bottom_value=0.0, upper_actual=L["yu"].tolist(), upper_mean=L["mu"].tolist(), crps_upper=crps_u.tolist(),
                upper_q05=(L["mu"] - 1.6449 * L["sd"]).tolist(), upper_q95=(L["mu"] + 1.6449 * L["sd"]).tolist())
    write("base", base)
    t = time.time()
    rng = np.random.default_rng(SEED)
    B = np.empty((len(L["pm"]), NS), dtype=np.int32)
    for j, p in enumerate(L["pm"]):
        B[j] = rng.choice(len(p), size=NS, p=p)
    U = A @ B
    write("bottom-up", sample_metrics(L, "bottom-up", B, U, time.time() - t))


def run_cond(kind):
    L = load(); A = L["A"]
    fb = {k: p for k, p in zip(L["bn"], L["pm"])}
    fu = {"mu": L["mu"], "Sigma": L["Sig"]}
    if kind == "td-cond":
        from bayesreconpy.reconc_td_cond import reconc_td_cond as f
    else:
        from bayesreconpy.reconc_mix_cond import reconc_mix_cond as f
    t = time.time()
    r = f(A, fb, fu, bottom_in_type="pmf", num_samples=NS, return_type="samples", seed=SEED)
    secs = time.time() - t
    B = np.asarray(r["bottom_reconciled"]["samples"]); U = np.asarray(r["upper_reconciled"]["samples"])
    extra = {"kept_fraction": B.shape[1] / NS}
    if "ESS" in r:
        extra["ESS"] = float(r["ESS"])
    res = sample_metrics(L, kind, B, U, secs, extra)
    shape = B.shape
    del r, B, U
    import gc; gc.collect()
    if kind == "td-cond":
        t2 = time.time()
        r2 = f(A, fb, fu, bottom_in_type="pmf", num_samples=NS, return_type="samples", seed=SEED)
        B2 = np.asarray(r2["bottom_reconciled"]["samples"]); U2 = np.asarray(r2["upper_reconciled"]["samples"])
        res2 = sample_metrics(L, kind, B2, U2, time.time() - t2)
        keys = ["crps_upper_mean", "crps_bottom_mean", "rmse_upper", "mae_upper", "rmse_bottom", "mae_bottom"]
        res["repeat_max_abs_diff"] = float(max(abs(res[k] - res2[k]) for k in keys)) if B2.shape == shape else float("inf")
        res["repeat_runtime_s"] = round(time.time() - t2, 3)
    write(kind, res)


def gaussian():
    L = load(); A = L["A"]
    from bayesreconpy.reconc_gaussian import reconc_gaussian
    mb, vb = pmf_moments(L["pm"])
    nu = len(L["mu"])
    m0 = np.concatenate([L["mu"], mb])
    S0 = np.zeros((nu + len(mb),) * 2)
    S0[:nu, :nu] = L["Sig"]; S0[np.arange(nu, nu + len(mb)), np.arange(nu, nu + len(mb))] = np.maximum(vb, 1e-6)
    t = time.time()
    r = reconc_gaussian(A, m0.tolist(), S0)
    secs = time.time() - t
    m = np.asarray(r["bottom_reconciled_mean"]); C = np.asarray(r["bottom_reconciled_covariance"])
    del S0
    um = A @ m; us = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", A, C, A), 0))
    bs = np.sqrt(np.maximum(np.diag(C), 0))
    crps_u = crps_gauss(um, us, L["yu"]); crps_b = crps_gauss(m, bs, L["yb"])
    res = dict(method="gaussian", runtime_s=round(secs, 3), n_samples=0,
               coherence_inf=float(np.max(np.abs(A @ m - um))), sample_coherence_inf=None,
               crps_upper_mean=float(crps_u.mean()), crps_bottom_mean=float(crps_b.mean()),
               rmse_upper=float(np.sqrt(np.mean((um - L["yu"]) ** 2))), mae_upper=float(np.mean(np.abs(um - L["yu"]))),
               rmse_bottom=float(np.sqrt(np.mean((m - L["yb"]) ** 2))), mae_bottom=float(np.mean(np.abs(m - L["yb"]))),
               min_bottom_value=float(m.min()), negative_bottom_means=int((m < 0).sum()),
               upper_mean=um.tolist(), crps_upper=crps_u.tolist(),
               upper_q05=(um - 1.6449 * us).tolist(), upper_q95=(um + 1.6449 * us).tolist(),
               note="continuous Gaussian approximation: bottom PMFs replaced by their mean/variance; CRPS vs integer actuals")
    write("gaussian", res)


def aggregate():
    man = json.loads(locate("dataset_manifest.json").read_text())
    M = {m: json.loads(locate(f"metrics_{m}.json").read_text()) for m in METHODS}
    cols = ["method", "runtime_s", "n_samples", "coherence_inf", "sample_coherence_inf", "crps_upper_mean", "crps_bottom_mean",
            "rmse_upper", "mae_upper", "rmse_bottom", "mae_bottom", "min_bottom_value"]
    with open(OUT / "metrics_summary.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols)
        for m in METHODS:
            w.writerow([M[m].get(c) for c in cols])
    with open(OUT / "upper_level_metrics.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["method", "series", "actual", "mean", "q05", "q95", "crps"])
        for m in METHODS:
            for i, s in enumerate(man["upper_series"]):
                w.writerow([m, s, M["base"]["upper_actual"][i], M[m]["upper_mean"][i], M[m]["upper_q05"][i], M[m]["upper_q95"][i], M[m]["crps_upper"][i]])
    rec = ["bottom-up", "td-cond", "mix-cond", "gaussian"]
    td, base = M["td-cond"], M["base"]
    checks = {
        "C1_coherence_reconciled_le_1e-6": {m: M[m]["coherence_inf"] for m in rec},
        "C1_base_incoherence_gt_1e-3": base["coherence_inf"],
        "C2_td_crps_upper_lt_base": [td["crps_upper_mean"], base["crps_upper_mean"]],
        "C2_td_crps_bottom_lt_base": [td["crps_bottom_mean"], base["crps_bottom_mean"]],
        "C2_td_rmse_upper_le_base": [td["rmse_upper"], base["rmse_upper"]],
        "C2_td_bottom_nonnegative_min": td["min_bottom_value"],
        "C3_td_repeat_max_abs_diff": td["repeat_max_abs_diff"],
    }
    passed = {
        "C1": all(v <= 1e-6 for v in checks["C1_coherence_reconciled_le_1e-6"].values()) and base["coherence_inf"] > 1e-3,
        "C2": td["crps_upper_mean"] < base["crps_upper_mean"] and td["rmse_upper"] <= base["rmse_upper"] and td["min_bottom_value"] >= 0,
        "C2_bottom_crps_also_lower": td["crps_bottom_mean"] < base["crps_bottom_mean"],
        "C3": td["repeat_max_abs_diff"] <= 1e-9,
    }
    nan = any(isinstance(v, float) and not np.isfinite(v) for m in METHODS for v in M[m].values())
    passed["C5_no_nan"] = not nan
    rep = {"checks": checks, "passed": passed, "dataset": man}
    (OUT / "validation_report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(passed))


def render():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with tarfile.open(locate("aggregate-bundle.tar.gz")) as t:
        t.extractall(OUT / "agg", filter="data")
    A_ = OUT / "agg"
    man = json.loads((A_ / "dataset_manifest.json").read_text())
    M = {m: json.loads((A_ / f"metrics_{m}.json").read_text()) for m in METHODS}
    L = load()
    cols = {"base": "#888888", "bottom-up": "#1f77b4", "td-cond": "#d62728", "mix-cond": "#2ca02c", "gaussian": "#9467bd"}
    # fig1: upper-level forecast intervals vs actual
    fig, ax = plt.subplots(figsize=(11, 5))
    xs = np.arange(len(man["upper_series"])); off = np.linspace(-0.3, 0.3, len(METHODS))
    for k, m in enumerate(METHODS):
        mean = np.array(M[m]["upper_mean"]); lo = np.array(M[m]["upper_q05"]); hi = np.array(M[m]["upper_q95"])
        rel = lambda v: v / L["yu"]
        ax.errorbar(xs + off[k], rel(mean), yerr=[rel(mean) - rel(lo), rel(hi) - rel(mean)], fmt="o", ms=4, capsize=2, color=cols[m], label=m)
    ax.axhline(1, color="k", lw=1, ls="--", label="actual (=1)")
    ax.set_xticks(xs); ax.set_xticklabels(man["upper_series"], rotation=30)
    ax.set_ylabel("forecast / actual sales (90% interval)"); ax.set_title("M5 CA_1, h=1: upper-level forecasts relative to observed sales")
    ax.legend(ncol=3, fontsize=8); fig.tight_layout(); fig.savefig(OUT / "fig1_upper_forecasts_vs_actual.png", dpi=130); plt.close(fig)
    # fig2: CRPS and RMSE per method
    fig, axs = plt.subplots(1, 3, figsize=(13, 4))
    for ax, key, title in zip(axs, ["crps_upper_mean", "crps_bottom_mean", "rmse_upper"], ["mean CRPS, 11 upper series", "mean CRPS, 3,049 items", "RMSE of upper means"]):
        vals = [M[m][key] for m in METHODS]
        ax.bar(METHODS, vals, color=[cols[m] for m in METHODS]); ax.set_title(title); ax.tick_params(axis="x", rotation=30)
        for i, v in enumerate(vals):
            ax.text(i, v, f"{v:.3g}", ha="center", va="bottom", fontsize=8)
    fig.suptitle("Accuracy (lower is better)"); fig.tight_layout(); fig.savefig(OUT / "fig2_crps_rmse_comparison.png", dpi=130); plt.close(fig)
    # fig3: coherence and runtime
    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    coh = [max(M[m]["coherence_inf"], 1e-16) for m in METHODS]
    axs[0].bar(METHODS, coh, color=[cols[m] for m in METHODS]); axs[0].set_yscale("log"); axs[0].axhline(1e-6, color="k", ls="--", lw=1)
    axs[0].set_title("||A·E[bottom] − E[upper]||∞ (floor 1e-16)"); axs[0].tick_params(axis="x", rotation=30)
    rt = [M[m]["runtime_s"] for m in METHODS]
    axs[1].bar(METHODS, rt, color=[cols[m] for m in METHODS]); axs[1].set_title("reconciliation wall-clock (s, 1 CPU)"); axs[1].tick_params(axis="x", rotation=30)
    fig.tight_layout(); fig.savefig(OUT / "fig3_coherence_and_runtime.png", dpi=130); plt.close(fig)
    # bundle for collection (new path, last activity re-emits results)
    keep = [p for p in sorted(A_.iterdir())] + sorted(OUT.glob("fig*.png"))
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as t:
        for p in keep:
            t.add(p, arcname=p.name)
    print("rendered", [p.name for p in keep])


def aggregate_bundle():
    aggregate()
    with tarfile.open(OUT / "aggregate-bundle.tar.gz", "w:gz") as t:
        for p in ["dataset_manifest.json", *[f"metrics_{m}.json" for m in METHODS]]:
            t.add(locate(p), arcname=p)
        for p in ["metrics_summary.csv", "upper_level_metrics.csv", "validation_report.json"]:
            t.add(OUT / p, arcname=p)


if __name__ == "__main__":
    {"fetch-validate": fetch_validate, "baseline-bu": base_and_bu, "td-cond": lambda: run_cond("td-cond"),
     "mix-cond": lambda: run_cond("mix-cond"), "gaussian": gaussian, "aggregate-validate": aggregate_bundle,
     "render": render}[sys.argv[1]]()
