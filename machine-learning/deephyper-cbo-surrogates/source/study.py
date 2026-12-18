"""DeepHyper CBO surrogate comparison (Egele et al., JOSS 2025), deephyper 0.13.2, CPU, serial evaluator.

Benchmarks: (a) README Quickstart mixed-space analytical function (y* = 1010);
(b) 5-fold CV accuracy of RandomForestClassifier on a SYNTHETIC make_classification dataset.
Stages: prepare | branch-dummy | branch-et | branch-rf | branch-gp | aggregate | render
"""
import hashlib, json, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings("ignore")
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SEED = 42
YSTAR, YMIN = 1010.0, -1000.0
EVALS_A, EVALS_T = 100, 60
SURR = ["DUMMY", "ET", "RF", "GP"]
ACQ = {"DUMMY": "UCBd", "ET": "UCBd", "RF": "UCBd", "GP": "UCB"}  # GP: UCBd unsupported by sklearn GP predict in 0.13.2


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def peak_mib():
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def prepare():
    import deephyper, sklearn
    from sklearn.datasets import make_classification
    X, y = make_classification(n_samples=600, n_features=20, n_informative=10, n_redundant=4, random_state=SEED)
    np.savez(OUT / "dataset.npz", X=X, y=y)
    cfg = {"synthetic": True, "dataset": "make_classification(n_samples=600,n_features=20,n_informative=10,n_redundant=4,random_state=42)",
           "dataset_sha256": sha(OUT / "dataset.npz"), "class_balance": np.bincount(y).tolist(),
           "analytical": {"space": {"x": [-10.0, 10.0], "b": [0, 10], "function": ["linear", "cubic"]}, "max_evals": EVALS_A, "y_star": YSTAR},
           "tabular": {"model": "RandomForestClassifier(n_jobs=1,random_state=42)", "cv": "StratifiedKFold(5,shuffle=True,random_state=42)", "max_evals": EVALS_T},
           "random_state": SEED, "evaluator": "serial", "acq_func": ACQ,
           "versions": {"deephyper": deephyper.__version__, "sklearn": sklearn.__version__, "numpy": np.__version__}}
    (OUT / "benchmark-config.json").write_text(json.dumps(cfg, indent=1))
    print(json.dumps(cfg["versions"]))


def analytical_problem():
    from deephyper.hpo import HpProblem
    p = HpProblem()
    p.add_hyperparameter((-10.0, 10.0), "x"); p.add_hyperparameter((0, 10), "b"); p.add_hyperparameter(["linear", "cubic"], "function")
    return p


def tabular_problem():
    from deephyper.hpo import HpProblem
    p = HpProblem()
    p.add_hyperparameter((10, 200), "n_estimators"); p.add_hyperparameter((2, 20), "max_depth")
    p.add_hyperparameter((2, 20), "min_samples_split"); p.add_hyperparameter(["sqrt", "log2"], "max_features")
    p.add_hyperparameter(["gini", "entropy"], "criterion")
    return p


async def run_analytical(job):
    t = time.perf_counter(); x, b, f = job.parameters["x"], job.parameters["b"], job.parameters["function"]
    y = x + b if f == "linear" else x ** 3 + b
    return {"objective": float(y), "metadata": {"eval_s": time.perf_counter() - t}}


_DATA = {}
async def run_tabular(job):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import StratifiedKFold, cross_val_score
    t = time.perf_counter(); p = job.parameters
    clf = RandomForestClassifier(n_estimators=int(p["n_estimators"]), max_depth=int(p["max_depth"]),
                                 min_samples_split=int(p["min_samples_split"]), max_features=p["max_features"],
                                 criterion=p["criterion"], n_jobs=1, random_state=SEED)
    acc = cross_val_score(clf, _DATA["X"], _DATA["y"], cv=StratifiedKFold(5, shuffle=True, random_state=SEED), n_jobs=1).mean()
    return {"objective": float(acc), "metadata": {"eval_s": time.perf_counter() - t}}


def branch(s):
    from deephyper.hpo import CBO
    from deephyper.evaluator import Evaluator
    d = np.load(OUT / "dataset.npz"); _DATA["X"], _DATA["y"] = d["X"], d["y"]
    tag = s.lower(); res = {}
    for bench, prob, fn, n in [("analytical", analytical_problem(), run_analytical, EVALS_A), ("tabular", tabular_problem(), run_tabular, EVALS_T)]:
        t0 = time.perf_counter()
        ev = Evaluator.create(fn, method="serial")
        df = CBO(prob, surrogate_model=s, acq_func=ACQ[s], random_state=SEED, log_dir=f"/tmp/dh-{tag}-{bench}").search(ev, max_evals=n)
        wall = time.perf_counter() - t0
        df = df.sort_values("job_id").reset_index(drop=True)
        cols = [c for c in df.columns if c.startswith("p:")] + ["objective", "job_id", "job_status", "m:eval_s"]
        df[cols].to_csv(OUT / f"{tag}_{bench}.csv", index=False)
        res[bench] = {"wall_s": round(wall, 3), "eval_s_sum": round(float(df["m:eval_s"].sum()), 3), "n": int(len(df))}
        print(s, bench, float(df.objective.max()), res[bench], flush=True)
    res["peak_rss_mib"] = peak_mib()
    (OUT / f"{tag}_timing.json").write_text(json.dumps(res, indent=1))


def incumbent(v):
    return np.maximum.accumulate(np.asarray(v, float))


def aggregate():
    import pandas as pd
    rows, curves = [], []
    for s in SURR:
        tag = s.lower(); tim = json.loads((OUT / f"{tag}_timing.json").read_text())
        for bench, n in [("analytical", EVALS_A), ("tabular", EVALS_T)]:
            df = pd.read_csv(OUT / f"{tag}_{bench}.csv")
            obj = pd.to_numeric(df["objective"], errors="coerce").to_numpy()
            inc = incumbent(np.nan_to_num(obj, nan=-np.inf))
            if bench == "analytical":
                auc = float(np.mean((inc - YMIN) / (YSTAR - YMIN)))
            else:
                auc = float(np.mean(inc))
            best = float(np.nanmax(obj)); i = int(np.nanargmax(obj)); bp = {c[2:]: df.loc[i, c] for c in df.columns if c.startswith("p:")}
            t = tim[bench]
            rows.append({"surrogate": s, "benchmark": bench, "evals_requested": n, "evals_done": int((df.job_status == "DONE").sum()),
                         "nan_objectives": int(np.isnan(obj).sum()), "best_objective": best,
                         "rel_error_pct": round(100 * abs(YSTAR - best) / YSTAR, 6) if bench == "analytical" else None,
                         "first_eval_reaching_best": i + 1, "normalized_auc": round(auc, 6),
                         "wall_s": t["wall_s"], "objective_eval_s": t["eval_s_sum"],
                         "search_overhead_s": round(t["wall_s"] - t["eval_s_sum"], 3),
                         "overhead_per_eval_s": round((t["wall_s"] - t["eval_s_sum"]) / max(t["n"], 1), 4),
                         "best_params": json.dumps(bp, default=str), "peak_rss_mib": tim["peak_rss_mib"]})
            for k, v in enumerate(inc):
                curves.append({"surrogate": s, "benchmark": bench, "eval": k + 1, "objective": obj[k], "incumbent": v})
    sm = pd.DataFrame(rows); sm.to_csv(OUT / "summary-metrics.csv", index=False)
    pd.DataFrame(curves).to_csv(OUT / "incumbent-curves.csv", index=False)
    g = lambda s, b, k: float(sm[(sm.surrogate == s) & (sm.benchmark == b)][k].iloc[0])
    c1a = {s: {"best": g(s, "analytical", "best_objective"), "rel_error_pct": g(s, "analytical", "rel_error_pct")} for s in ["ET", "RF"]}
    c1a_pass = all(v["best"] >= 1000 and v["rel_error_pct"] <= 1.0 for v in c1a.values())
    auc = {s: g(s, "analytical", "normalized_auc") for s in SURR}
    c1b_pass = auc["ET"] >= auc["DUMMY"] and auc["RF"] >= auc["DUMMY"]
    tab = sm[sm.benchmark == "tabular"]
    c2a_pass = bool(((tab.evals_done == tab.evals_requested) & (tab.nan_objectives == 0)).all() and ((sm.evals_done == sm.evals_requested).all()))
    tb = {s: g(s, "tabular", "best_objective") for s in SURR}
    c2b_pass = max(tb["ET"], tb["RF"], tb["GP"]) >= tb["DUMMY"]
    rep = {"C1a_ET_RF_reach_1000_and_1pct": {"pass": c1a_pass, "observed": c1a},
           "C1b_ET_RF_auc_ge_DUMMY": {"pass": c1b_pass, "observed": auc},
           "C2a_all_evals_DONE_no_NaN": {"pass": c2a_pass, "observed": sm[["surrogate", "benchmark", "evals_done", "nan_objectives"]].to_dict("records")},
           "C2b_bayesian_tabular_ge_DUMMY": {"pass": c2b_pass, "observed": tb},
           "C3_determinism": {"status": "evaluated by comparing the daemon run with an independent local re-run (README)"},
           "C4_two_slot_speedup": {"status": "not measured (1-slot reference run only)"},
           "readme_reference": {"function": "cubic", "x": 9.999582, "b": 10, "y": 1009.8747}}
    (OUT / "validation-report.json").write_text(json.dumps(rep, indent=1, default=str))
    print(json.dumps({k: v.get("pass") for k, v in rep.items()}))


def render():
    import pandas as pd, matplotlib.pyplot as plt
    cur = pd.read_csv(OUT / "incumbent-curves.csv"); sm = pd.read_csv(OUT / "summary-metrics.csv")
    col = {"DUMMY": "#888888", "ET": "#1b9e77", "RF": "#d95f02", "GP": "#7570b3"}
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    for s in SURR:
        c = cur[(cur.surrogate == s) & (cur.benchmark == "analytical")]
        ax[0].plot(c["eval"], c.incumbent, label=s, color=col[s], lw=2)
        ax[1].plot(c["eval"], YSTAR - c.incumbent, label=s, color=col[s], lw=2)
    ax[0].axhline(YSTAR, ls="--", c="k", lw=1, label="y* = 1010"); ax[0].axhline(1000, ls=":", c="r", lw=1, label="README check 1000")
    ax[0].set_ylim(800, 1015); ax[0].set_xlabel("evaluation"); ax[0].set_ylabel("incumbent objective"); ax[0].legend(); ax[0].set_title("Analytical Quickstart benchmark")
    ax[1].set_yscale("symlog", linthresh=0.01); ax[1].set_xlabel("evaluation"); ax[1].set_ylabel("regret y* - incumbent"); ax[1].set_title("Regret (symlog)")
    fig.tight_layout(); fig.savefig(OUT / "fig1_analytical_convergence.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    for s in SURR:
        c = cur[(cur.surrogate == s) & (cur.benchmark == "tabular")]
        ax.scatter(c["eval"], c.objective, s=8, color=col[s], alpha=0.35); ax.plot(c["eval"], c.incumbent, label=s, color=col[s], lw=2)
    ax.set_xlabel("evaluation"); ax.set_ylabel("5-fold CV accuracy"); ax.set_title("RandomForest HPO on synthetic make_classification"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "fig2_tabular_hpo_convergence.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    for i, b in enumerate(["analytical", "tabular"]):
        d = sm[sm.benchmark == b].set_index("surrogate").loc[SURR]
        ax[i].bar(SURR, d.objective_eval_s, color="#bbbbbb", label="objective evaluations")
        ax[i].bar(SURR, d.search_overhead_s, bottom=d.objective_eval_s, color=[col[s] for s in SURR], label="search overhead")
        for k, s in enumerate(SURR):
            ax[i].text(k, d.wall_s[s], f"best {d.best_objective[s]:.4g}", ha="center", va="bottom", fontsize=8)
        ax[i].set_ylabel("wall-clock seconds (1 CPU)"); ax[i].set_title(f"{b}: time vs best objective"); ax[i].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "fig3_surrogate_tradeoff.png", dpi=150); plt.close(fig)
    bundle = OUT / "results-bundle.tar.gz"
    with tarfile.open(bundle, "w:gz") as t:
        for p in sorted(OUT.glob("*")):
            if p.name != bundle.name and p.suffix in (".csv", ".json", ".png", ".npz"):
                t.add(p, arcname=f"results/{p.name}")
    print("rendered", sha(bundle))


if __name__ == "__main__":
    a = sys.argv[1]
    {"prepare": prepare, "aggregate": aggregate, "render": render}.get(a, lambda: branch(a.split("-", 1)[1].upper()))()
