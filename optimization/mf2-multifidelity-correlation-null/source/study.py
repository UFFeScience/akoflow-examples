"""MF2 checks: high-vs-low fidelity agreement on standard benchmarks, adjustable-fidelity sweep and a zero-discrepancy null.

All data are SYNTHETIC: deterministic uniform design-of-experiments samples (seed 42) over each function's native domain.
Subcommands: generate, standard, adjustable, null, aggregate, render. Outputs go to ./outputs; dependency outputs are read from ./inputs.
"""
import csv, gzip, io, json, math, os, sys, tarfile, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings("ignore")
OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 42
N = 2000
STANDARD = ["forrester", "currin", "bohachevsky", "park91a", "borehole"]
ADJUSTABLE = ["branin", "paciorek", "hartmann3"]
AS = [0.0, 0.25, 0.5, 0.75, 1.0]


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


def get_fn(group, name, a=None):
    import mf2
    if group == "standard":
        return getattr(mf2, name)
    return getattr(mf2.adjustable, name)(a)


def bounds(fn):
    return np.asarray(fn.l_bound, float), np.asarray(fn.u_bound, float)


def metrics(hi, lo):
    from scipy.stats import pearsonr, spearmanr
    hi, lo = np.ravel(hi), np.ravel(lo)
    err = lo - hi
    ss_tot = float(np.sum((hi - hi.mean()) ** 2))
    r2 = 1.0 - float(np.sum(err ** 2)) / ss_tot
    if np.std(hi) == 0 or np.std(lo) == 0:
        pr, sp = float("nan"), float("nan")
    else:
        pr, sp = float(pearsonr(hi, lo)[0]), float(spearmanr(hi, lo)[0])
    return {"pearson_r": pr, "spearman_rho": sp, "r2_low_predicts_high": r2, "rmse": float(math.sqrt(np.mean(err ** 2))),
            "max_abs_err": float(np.max(np.abs(err))), "std_high": float(np.std(hi)), "std_low": float(np.std(lo)),
            "finite": bool(np.all(np.isfinite(hi)) and np.all(np.isfinite(lo)))}


def samples():
    d = np.load(locate("doe_samples.npz"))
    return {k: d[k] for k in d.files}


def generate():
    import mf2
    rng = np.random.default_rng(SEED)
    data, meta = {}, {}
    for group, names in (("standard", STANDARD), ("adjustable", ADJUSTABLE)):
        for n in names:
            fn = get_fn(group, n, 0.5)
            lo, hi = bounds(fn)
            data[n] = lo + rng.random((N, fn.ndim)) * (hi - lo)
            meta[n] = {"group": group, "ndim": int(fn.ndim), "lower": lo.tolist(), "upper": hi.tolist()}
    np.savez(OUT / "doe_samples.npz", **data)
    write_json("generator.json", {"seed": SEED, "n_per_function": N, "mf2_version": getattr(mf2, "__version__", "2022.6.0"),
        "numpy_version": np.__version__, "functions": meta, "adjustable_A": AS, "synthetic": True,
        "note": "Synthetic deterministic samples; adjustable_forrester does not exist in mf2 2022.6.0, so adjustable hartmann3 replaces it."})
    write_csv("domain-spec.csv", ["function", "group", "ndim", "samples"], [[n, m["group"], m["ndim"], N] for n, m in meta.items()])


def standard_rows():
    X = samples()
    rows = []
    for n in STANDARD:
        fn = get_fn("standard", n)
        m = metrics(fn.high(X[n]), fn.low(X[n]))
        rows.append([n, fn.ndim, N] + [fmt(m[k]) if k != "finite" else m[k] for k in ("pearson_r", "spearman_rho", "r2_low_predicts_high", "rmse", "max_abs_err", "std_high", "std_low", "finite")])
    return rows


STD_HEADER = ["function", "ndim", "n", "pearson_r", "spearman_rho", "r2_low_predicts_high", "rmse", "max_abs_err", "std_high", "std_low", "finite"]


def standard():
    write_csv("standard_suite_metrics.csv", STD_HEADER, standard_rows())
    X = samples()
    pts = {}
    for n in STANDARD:
        fn = get_fn("standard", n)
        pts[n + "_high"] = np.ravel(fn.high(X[n]))
        pts[n + "_low"] = np.ravel(fn.low(X[n]))
    np.savez(OUT / "standard_pairs.npz", **pts)


def adjustable():
    X = samples()
    rows = []
    for n in ADJUSTABLE:
        for a in AS:
            fn = get_fn("adjustable", n, a)
            m = metrics(fn.high(X[n]), fn.low(X[n]))
            rows.append([n, fmt(a), N] + [fmt(m[k]) if k != "finite" else m[k] for k in ("pearson_r", "spearman_rho", "r2_low_predicts_high", "rmse", "max_abs_err", "finite")])
    write_csv("adjustable_sweep_metrics.csv", ["function", "A", "n", "pearson_r", "spearman_rho", "r2_low_predicts_high", "rmse", "max_abs_err", "finite"], rows)


def nullctl():
    X = samples()
    rows = []
    for group, names in (("standard", STANDARD), ("adjustable", ADJUSTABLE)):
        for n in names:
            f1, f2 = get_fn(group, n, 0.5), get_fn(group, n, 0.5)
            h1, h2 = f1.high(X[n]), f2.high(X[n])
            m = metrics(h1, h2)
            rows.append([n, group, fmt(m["rmse"]), fmt(m["max_abs_err"]), fmt(abs(m["pearson_r"] - 1.0)), bool(np.array_equal(h1, h2))])
    write_csv("null_control_metrics.csv", ["function", "group", "rmse", "max_abs_err", "abs_pearson_minus_1", "bit_identical_repeat"], rows)
    # exact-match fidelity limit: does any swept A reproduce the high fidelity exactly?
    lim = []
    for n in ADJUSTABLE:
        for a in AS:
            fn = get_fn("adjustable", n, a)
            lim.append([n, fmt(a), fmt(metrics(fn.high(X[n]), fn.low(X[n]))["rmse"])])
    write_csv("exact_match_limit_scan.csv", ["function", "A", "rmse"], lim)


def aggregate():
    std = read_csv("standard_suite_metrics.csv")
    adj = read_csv("adjustable_sweep_metrics.csv")
    nul = read_csv("null_control_metrics.csv")
    checks = {}
    ok1 = all(r["finite"] == "True" and float(r["std_high"]) > 0 and float(r["std_low"]) > 0 and abs(float(r["pearson_r"])) <= 1.0 + 1e-12 and float(r["rmse"]) > 0 for r in std)
    checks["C1_standard_suite_finite_bounded"] = {"passed": ok1, "criterion": "finite, non-zero variance, |r|<=1, RMSE>0 for 5 standard functions",
        "observed": {r["function"]: {"pearson_r": float(r["pearson_r"]), "rmse": float(r["rmse"])} for r in std}}
    obs, ok2 = {}, True
    for n in ADJUSTABLE:
        rr = [r for r in adj if r["function"] == n]
        rm = [float(r["rmse"]) for r in rr]
        pr = [float(r["pearson_r"]) for r in rr]
        d = np.diff(rm)
        mono = bool(np.all(d >= -1e-12) or np.all(d <= 1e-12))
        fin = all(r["finite"] == "True" for r in rr)
        obs[n] = {"rmse_by_A": rm, "pearson_by_A": pr, "rmse_monotone": mono, "finite": fin}
        ok2 = ok2 and mono and fin
    checks["C2_adjustable_sweep_consistent"] = {"passed": bool(ok2), "criterion": "finite metrics and RMSE(A) monotone (either direction) for each adjustable function over A=0,0.25,0.5,0.75,1", "observed": obs}
    ok3 = all(float(r["rmse"]) <= 1e-12 and float(r["max_abs_err"]) <= 1e-12 and float(r["abs_pearson_minus_1"]) <= 1e-12 for r in nul)
    checks["C3_zero_discrepancy_null"] = {"passed": ok3, "criterion": "high-vs-high RMSE, max abs err and |r-1| <= 1e-12 on all 8 functions", "observed": {r["function"]: float(r["rmse"]) for r in nul}}
    a, b = standard_rows(), [[r[k] if k != "finite" else r[k] == "True" for k in STD_HEADER] for r in []]
    rep = [[str(x) for x in r] for r in a] == [[r[k] for k in STD_HEADER] for r in std]
    files = ["doe_samples.npz", "standard_suite_metrics.csv", "adjustable_sweep_metrics.csv", "null_control_metrics.csv", "generator.json"]
    checks["C4_determinism_and_files"] = {"passed": bool(rep and all(locate(f).stat().st_size > 0 for f in files)), "criterion": "recomputation of the standard table reproduces it exactly; artifacts non-empty (seed 42)", "observed": {"standard_table_recomputed_identical": rep}}
    extra = {n: {"rmse_at_A": dict(zip([str(x) for x in AS], [float(r["rmse"]) for r in adj if r["function"] == n]))} for n in ADJUSTABLE}
    write_json("validation_report.json", {"checks": checks, "all_passed": all(c["passed"] for c in checks.values()), "adjustable_summary": extra,
        "deviations": ["adjustable_forrester is not available in mf2 2022.6.0; adjustable hartmann3 used as the third adjustable function.", "Only the 1-slot profile was measured (criterion 5 partially evaluated)."]})


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pairs = np.load(locate("standard_pairs.npz"))
    fig, ax = plt.subplots(1, 5, figsize=(16, 3.4))
    for i, n in enumerate(STANDARD):
        hi, lo = pairs[n + "_high"], pairs[n + "_low"]
        ax[i].scatter(hi, lo, s=3, alpha=0.4, color="#4477aa")
        lim = [min(hi.min(), lo.min()), max(hi.max(), lo.max())]
        ax[i].plot(lim, lim, "k--", lw=0.8)
        ax[i].set_title(n, fontsize=9)
        ax[i].set_xlabel("high fidelity")
        if i == 0:
            ax[i].set_ylabel("low fidelity")
    fig.suptitle("Synthetic DoE samples (N=2000, seed 42): low vs high fidelity, dashed = identity", fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "fig1_multifidelity_parity.png", dpi=140)
    adj = read_csv("adjustable_sweep_metrics.csv")
    fig2, ax2 = plt.subplots(1, 2, figsize=(10, 4))
    for n in ADJUSTABLE:
        rr = [r for r in adj if r["function"] == n]
        ax2[0].plot([float(r["A"]) for r in rr], [float(r["pearson_r"]) for r in rr], "o-", label=n)
        ax2[1].plot([float(r["A"]) for r in rr], [float(r["rmse"]) for r in rr], "o-", label=n)
    ax2[0].set_xlabel("fidelity parameter A"); ax2[0].set_ylabel("Pearson r"); ax2[0].legend(fontsize=8)
    ax2[1].set_xlabel("fidelity parameter A"); ax2[1].set_ylabel("RMSE"); ax2[1].set_yscale("symlog", linthresh=1e-3)
    fig2.suptitle("Adjustable-fidelity sweep (synthetic samples)", fontsize=10)
    fig2.tight_layout()
    fig2.savefig(OUT / "fig2_adjustable_fidelity_sweep.png", dpi=140)
    nul = read_csv("null_control_metrics.csv")
    fig3, ax3 = plt.subplots(figsize=(8, 3.6))
    ax3.bar([r["function"] for r in nul], [max(float(r["max_abs_err"]), 1e-17) for r in nul], color="#228833")
    ax3.axhline(1e-12, color="k", ls="--", lw=0.8)
    ax3.set_yscale("log"); ax3.set_ylim(1e-18, 1e-10)
    ax3.set_ylabel("max |high - high| (floored at 1e-17)"); ax3.set_title("Zero-discrepancy null (limit 1e-12)")
    plt.setp(ax3.get_xticklabels(), rotation=30, fontsize=8)
    fig3.tight_layout()
    fig3.savefig(OUT / "fig3_null_control_check.png", dpi=140)
    files = ["generator.json", "domain-spec.csv", "standard_suite_metrics.csv", "adjustable_sweep_metrics.csv", "null_control_metrics.csv",
             "exact_match_limit_scan.csv", "validation_report.json", "fig1_multifidelity_parity.png", "fig2_adjustable_fidelity_sweep.png", "fig3_null_control_check.png"]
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
    {"generate": generate, "standard": standard, "adjustable": adjustable, "nullctl": nullctl, "aggregate": aggregate, "render": render}[sys.argv[1]]()
