"""IKPLS vs scikit-learn NIPALS: numerical equivalence and CPU timing (Engstrom et al., JOSS 2024).

All data are SYNTHETIC, generated with numpy.random.default_rng(42 + config index).
Stages: generate | branch-nipals | branch-ikpls1 | branch-ikpls2 | branch-fastcv | compare | render
"""
import hashlib, json, os, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
DATA = OUT / "data"
FOLDS = 10
REPEATS = 3
LATENT = 10
BASE = dict(N=2000, K=200, A=20)
SWEEPS = {"N": [200, 1000, 2000, 5000], "K": [50, 200, 500], "A": [10, 20, 40]}


def configs():
    seen, out = set(), []
    for axis, vals in SWEEPS.items():
        for v in vals:
            c = dict(BASE); c[axis] = v
            for M in (1, 10):
                key = (c["N"], c["K"], c["A"], M)
                if key not in seen:
                    seen.add(key)
                    out.append(dict(id=f"N{c['N']}_K{c['K']}_A{c['A']}_M{M}", N=c["N"], K=c["K"], A=c["A"], M=M))
    return out


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def peak_mib():
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def load(c):
    d = np.load(DATA / f"{c['id']}.npz")
    return d["X"], d["Y"], d["folds"]


def generate():
    DATA.mkdir(parents=True, exist_ok=True)
    manifest = {"synthetic": True, "generator": "numpy.random.default_rng(42 + index)", "latent_rank": LATENT,
                "model": "X = T P + 0.1 E, Y = T Q + 0.1 F, T ~ N(0,1)", "files": {}}
    for i, c in enumerate(configs()):
        rng = np.random.default_rng(42 + i)
        T = rng.standard_normal((c["N"], LATENT))
        X = T @ rng.standard_normal((LATENT, c["K"])) + 0.1 * rng.standard_normal((c["N"], c["K"]))
        Y = T @ rng.standard_normal((LATENT, c["M"])) + 0.1 * rng.standard_normal((c["N"], c["M"]))
        folds = np.arange(c["N"]) % FOLDS
        p = DATA / f"{c['id']}.npz"
        np.savez(p, X=X, Y=Y, folds=folds)
        manifest["files"][p.name] = {**c, "sha256": sha(p)}
    manifest["peak_rss_mib"] = peak_mib()
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(f"generated {len(manifest['files'])} synthetic configs")


def rmse_curve(Yv, Yp):  # Yp (A, n, M) -> (A,)
    return np.sqrt(((Yp - Yv[None]) ** 2).mean(axis=(1, 2)))


def timed(fn):
    ts = []
    for _ in range(REPEATS):
        t0 = time.perf_counter(); r = fn(); ts.append(time.perf_counter() - t0)
    return r, float(np.median(ts)), ts


def branch(name):
    from sklearn.cross_decomposition import PLSRegression
    from ikpls.numpy import PLS
    from ikpls.fast_cross_validation.numpy import PLS as FastPLS
    flags = dict(center_X=True, center_Y=True, scale_X=False, scale_Y=False)
    rows = []
    for c in configs():
        X, Y, folds = load(c); A = c["A"]
        rec = dict(c, solver=name)
        if name == "nipals":
            def fit():
                m = PLSRegression(n_components=A, scale=False, max_iter=1000, tol=1e-10).fit(X, Y)
                return m.predict(X).reshape(len(X), -1)
            yhat, rec["fit_s"], rec["fit_runs_s"] = timed(fit)
            t0 = time.perf_counter(); errs = []
            for f in range(FOLDS):
                tr, va = folds != f, folds == f
                m = PLSRegression(n_components=A, scale=False, max_iter=1000, tol=1e-10).fit(X[tr], Y[tr])
                errs.append(float(np.sqrt(((m.predict(X[va]).reshape(-1, c["M"]) - Y[va]) ** 2).mean())))
            rec["cv_s"] = time.perf_counter() - t0
            rec["cv_rmse_at_A"] = float(np.mean(errs)); rec["cv_rmse_curve"] = None
        elif name in ("ikpls1", "ikpls2"):
            alg = int(name[-1])
            yhat, rec["fit_s"], rec["fit_runs_s"] = timed(lambda: PLS(algorithm=alg, **flags).fit(X, Y, A).predict(X, n_components=A))
            t0 = time.perf_counter(); curves = []
            for f in range(FOLDS):
                tr, va = folds != f, folds == f
                m = PLS(algorithm=alg, **flags).fit(X[tr], Y[tr], A)
                curves.append(rmse_curve(Y[va], m.predict(X[va])))
            rec["cv_s"] = time.perf_counter() - t0
            curve = np.mean(curves, axis=0)
            rec["cv_rmse_curve"] = curve.tolist(); rec["cv_rmse_at_A"] = float(curve[-1])
        else:  # fast CV, algorithms 1 and 2 (one record each)
            for alg in (1, 2):
                r2 = dict(c, solver=f"fastcv{alg}")
                t0 = time.perf_counter()
                res = FastPLS(algorithm=alg, **flags).cross_validate(X, Y, A, folds, rmse_curve, n_jobs=1, verbose=0)
                r2["cv_s"] = time.perf_counter() - t0
                curve = np.mean([np.asarray(v) for v in res.values()], axis=0)
                r2["cv_rmse_curve"] = curve.tolist(); r2["cv_rmse_at_A"] = float(curve[-1])
                r2["fit_s"] = None; r2["pred_file"] = None
                rows.append(r2)
            print(c["id"], "fastcv done", flush=True)
            continue
        pf = OUT / "pred" / f"{name}_{c['id']}.npy"; pf.parent.mkdir(exist_ok=True)
        np.save(pf, np.asarray(yhat).reshape(len(X), -1)); rec["pred_file"] = str(pf)
        rows.append(rec)
        print(c["id"], name, f"fit {rec['fit_s']:.4f}s cv {rec['cv_s']:.3f}s", flush=True)
    (OUT / f"branch_{name}.json").write_text(json.dumps({"rows": rows, "peak_rss_mib": peak_mib()}, indent=1))


def compare():
    import pandas as pd
    rows = []
    for b in ("nipals", "ikpls1", "ikpls2", "fastcv"):
        rows += json.loads((OUT / f"branch_{b}.json").read_text())["rows"]
    df = pd.DataFrame(rows)
    df.drop(columns=["cv_rmse_curve", "fit_runs_s"]).to_csv(OUT / "timings.csv", index=False)
    eq = []
    for cid, g in df.groupby("id", sort=False):
        s = {r.solver: r for r in g.itertuples()}
        ref = np.load(s["nipals"].pred_file); scale = np.abs(ref).max()
        e = dict(id=cid, N=s["nipals"].N, K=s["nipals"].K, A=s["nipals"].A, M=s["nipals"].M)
        for a in ("ikpls1", "ikpls2"):
            e[f"pred_rel_diff_{a}_vs_nipals"] = float(np.abs(np.load(s[a].pred_file) - ref).max() / scale)
            e[f"cv_rmse_rel_diff_{a}_vs_nipals_at_A"] = abs(s[a].cv_rmse_at_A - s["nipals"].cv_rmse_at_A) / s["nipals"].cv_rmse_at_A
        for a in (1, 2):
            naive = np.asarray(s[f"ikpls{a}"].cv_rmse_curve); fast = np.asarray(s[f"fastcv{a}"].cv_rmse_curve)
            e[f"cv_curve_rel_diff_fastcv{a}_vs_ikpls{a}"] = float(np.abs(fast - naive).max() / naive.max())
            e[f"cv_speedup_fastcv{a}_vs_ikpls{a}"] = s[f"ikpls{a}"].cv_s / s[f"fastcv{a}"].cv_s
        e["fit_speedup_ikpls1_vs_nipals"] = s["nipals"].fit_s / s["ikpls1"].fit_s
        e["fit_speedup_ikpls2_vs_nipals"] = s["nipals"].fit_s / s["ikpls2"].fit_s
        eq.append(e)
    eqd = pd.DataFrame(eq); eqd.to_csv(OUT / "equivalence.csv", index=False)
    curves = df[df.cv_rmse_curve.notna()][["id", "solver", "cv_rmse_curve"]]
    long = [dict(id=r.id, solver=r.solver, a=i + 1, cv_rmse=v) for r in curves.itertuples() for i, v in enumerate(r.cv_rmse_curve)]
    pd.DataFrame(long).to_csv(OUT / "cv_rmse_curves.csv", index=False)
    base2 = eqd[(eqd.N == 2000) & (eqd.K == 200) & (eqd.A == 20) & (eqd.M == 10)].iloc[0]
    pred_max = float(eqd[[c for c in eqd if c.startswith("pred_rel_diff")]].max().max())
    fcv_max = float(eqd[[c for c in eqd if c.startswith("cv_curve_rel_diff")]].max().max())
    crit = {
        "C1_ikpls_vs_nipals_predictions": {"threshold": 1e-6, "observed_max_rel_diff": pred_max, "pass": pred_max <= 1e-6},
        "C2_fastcv_vs_naive_cv_curve": {"threshold": 1e-8, "observed_max_rel_diff": fcv_max, "pass": fcv_max <= 1e-8},
        "C3_ikpls_fit_faster_than_nipals_baseline_pls2": {"speedup_ikpls1": float(base2.fit_speedup_ikpls1_vs_nipals),
            "speedup_ikpls2": float(base2.fit_speedup_ikpls2_vs_nipals),
            "pass": bool(max(base2.fit_speedup_ikpls1_vs_nipals, base2.fit_speedup_ikpls2_vs_nipals) > 1)},
        "C4_fastcv_faster_than_naive_cv_baseline_pls2": {"speedup_alg1": float(base2.cv_speedup_fastcv1_vs_ikpls1),
            "speedup_alg2": float(base2.cv_speedup_fastcv2_vs_ikpls2),
            "pass": bool(min(base2.cv_speedup_fastcv1_vs_ikpls1, base2.cv_speedup_fastcv2_vs_ikpls2) > 1)},
    }
    rep = {"synthetic_data": True, "criteria": crit, "n_configs": len(eqd), "folds": FOLDS, "fit_repeats": REPEATS,
           "nipals_settings": "PLSRegression(scale=False, max_iter=1000, tol=1e-10)", "peak_rss_mib": peak_mib()}
    (OUT / "validation_report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(crit, indent=1))


def render():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    t = pd.read_csv(OUT / "timings.csv"); eq = pd.read_csv(OUT / "equivalence.csv"); cv = pd.read_csv(OUT / "cv_rmse_curves.csv")
    colors = {"nipals": "#444", "ikpls1": "#1f77b4", "ikpls2": "#ff7f0e", "fastcv1": "#2ca02c", "fastcv2": "#d62728"}
    fig, axes = plt.subplots(2, 3, figsize=(15, 8.5))
    for row, (what, label) in enumerate((("fit_s", "single fit time (s)"), ("cv_s", f"{FOLDS}-fold CV time (s)"))):
        for col, axis in enumerate(("N", "K", "A")):
            ax = axes[row, col]
            others = [a for a in ("N", "K", "A") if a != axis]
            sub = t[(t[others[0]] == BASE[others[0]]) & (t[others[1]] == BASE[others[1]])]
            for (solver, M), g in sub.groupby(["solver", "M"]):
                g = g.dropna(subset=[what]).sort_values(axis)
                if g.empty: continue
                ax.plot(g[axis], g[what], marker="o" if M == 1 else "s", ls="-" if M == 1 else "--",
                        color=colors[solver], label=f"{solver} PLS{1 if M == 1 else 2}")
            ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel(axis); ax.set_ylabel(label); ax.grid(alpha=.3)
    axes[0, 0].legend(fontsize=7, ncol=2); axes[1, 0].legend(fontsize=7, ncol=2)
    fig.suptitle("CPU timing of PLS solvers (synthetic data, 1 CPU); solid = PLS1 (M=1), dashed = PLS2 (M=10)")
    fig.tight_layout(); fig.savefig(OUT / "timing_scaling.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(11, 4.8)); x = np.arange(len(eq)); w = 0.2
    for j, c in enumerate(["pred_rel_diff_ikpls1_vs_nipals", "pred_rel_diff_ikpls2_vs_nipals",
                           "cv_curve_rel_diff_fastcv1_vs_ikpls1", "cv_curve_rel_diff_fastcv2_vs_ikpls2"]):
        ax.bar(x + (j - 1.5) * w, np.maximum(eq[c], 1e-18), w, label=c.replace("_", " "))
    ax.axhline(1e-6, color="k", ls=":", lw=1); ax.axhline(1e-8, color="gray", ls=":", lw=1)
    ax.set_yscale("log"); ax.set_xticks(x); ax.set_xticklabels(eq.id, rotation=60, ha="right", fontsize=7)
    ax.set_ylabel("max relative difference"); ax.legend(fontsize=7); ax.set_title("Numerical equivalence (dotted: C1 1e-6, C2 1e-8)")
    fig.tight_layout(); fig.savefig(OUT / "numerical_equivalence.png", dpi=130); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for ax, M in zip(axes, (1, 10)):
        cid = f"N2000_K200_A40_M{M}"
        for s, g in cv[cv.id == cid].groupby("solver"):
            ax.plot(g.a, g.cv_rmse, color=colors[s], label=s, lw=3 if s.startswith("ikpls") else 1.2,
                    ls="-" if s.startswith("ikpls") else "--")
        ax.set_title(f"{FOLDS}-fold CV RMSE, {cid}"); ax.set_xlabel("latent components"); ax.set_ylabel("RMSE"); ax.legend(); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(OUT / "cv_rmse_curves.png", dpi=130); plt.close(fig)

    X, Y, _ = load(dict(id="N2000_K200_A20_M10"))
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    im = axes[0].imshow(X[:200], aspect="auto", cmap="RdBu_r"); fig.colorbar(im, ax=axes[0])
    axes[0].set_title("SYNTHETIC predictor matrix X (first 200 of 2000 rows)"); axes[0].set_xlabel("variable k"); axes[0].set_ylabel("sample")
    s = np.linalg.svd(X - X.mean(0), compute_uv=False)
    axes[1].semilogy(np.arange(1, 41), s[:40] ** 2 / (s ** 2).sum(), "o-"); axes[1].axvline(LATENT, color="r", ls=":")
    axes[1].set_title(f"Explained variance (true latent rank {LATENT})"); axes[1].set_xlabel("component")
    fig.tight_layout(); fig.savefig(OUT / "synthetic_data_overview.png", dpi=130); plt.close(fig)

    keep = ["manifest.json", "timings.csv", "equivalence.csv", "cv_rmse_curves.csv", "validation_report.json",
            "timing_scaling.png", "numerical_equivalence.png", "cv_rmse_curves.png", "synthetic_data_overview.png"]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for k in keep: tf.add(OUT / k, arcname=k)
    print(json.dumps({k: sha(OUT / k) for k in keep}, indent=1))


if __name__ == "__main__":
    warnings.filterwarnings("ignore")
    a = sys.argv[1]
    {"generate": generate, "compare": compare, "render": render}.get(a, lambda: branch(a.replace("branch-", "")))()
