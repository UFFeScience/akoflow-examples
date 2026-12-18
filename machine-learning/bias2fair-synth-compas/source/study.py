"""Synthetic data vs subgroup-targeted and hybrid bias mitigation on COMPAS.
Source: Mota & Recamonde-Mendoza, "From Bias to Fairness: Can Synthetic Data Bridge the Gap in Tabular
Machine Learning?", BRACIS 2026, doi:10.1007/978-3-032-39904-5_33; code MIT @ mlab-inf-ufrgs/bias2fair-synth 4287ad8.
Data: ProPublica COMPAS two-year recidivism (compas-scores-two-years.csv bundled upstream), cleaned by the
upstream utils/data_loader_compas.py. run_single() below is copied from upstream scripts/run_experiment.py.
Adaptations: CatBoost task_type='CPU', thread_count=1 (upstream GPU); generator GaussianCopula only;
LFR not run; predictions/synthetic rows are not written to disk; first 5 upstream seeds."""
import hashlib, json, os, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
UP = Path(os.environ.get("UPSTREAM_DIR", "/app/upstream"))
sys.path.insert(0, str(UP))
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
RAW_SHA = "c451db85908b2f7fef1d83203bedf6b71ecda0d5af468d82ae62178f91d0cc7d"
TARGET, SENSITIVE = "two_year_recid", "race"
BRANCHES = {
    "s1-s2": [("S1", "None", "Baseline"), ("S2", "Reweighing", "Baseline"), ("S2", "DIRemover", "Baseline")],
    "s3": [("S3_2.0", "None", "GaussianCopula")],
    "s5": [("S5", "None", "GaussianCopula")],
    "s6": [("S6", "Reweighing", "GaussianCopula")],
}
MODELS = ["LogisticRegression", "SVM", "CatBoost"]


def seeds():
    from scripts.seed_manager import get_fixed_seeds
    return get_fixed_seeds()[:5]


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def dump(p, o):
    Path(p).write_text(json.dumps(o, indent=1, default=float))


def peak_mib():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


# ---------------------------------------------------------------- copied from upstream (CPU adaptation)
def get_models(seed):
    from sklearn.linear_model import LogisticRegression
    from sklearn.svm import SVC
    from catboost import CatBoostClassifier
    return {
        'LogisticRegression': LogisticRegression(random_state=seed, max_iter=1000),
        'SVM':                SVC(random_state=seed, probability=True),
        'CatBoost':           CatBoostClassifier(random_state=seed, verbose=0,
                                                 iterations=500, task_type='CPU', thread_count=1,
                                                 allow_writing_files=False),
    }


def build_generator(name, metadata):
    from sdv.single_table import GaussianCopulaSynthesizer
    if name == 'GaussianCopula':
        return GaussianCopulaSynthesizer(metadata)
    raise ValueError(f'Generator not available in the CPU slice: {name}')


def run_single(scenario, generator_name, mitigator_name, seed, data, target, sensitive):
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import StandardScaler
    from aif360.sklearn.preprocessing import Reweighing
    from aif360.algorithms.preprocessing import DisparateImpactRemover
    from aif360.datasets import BinaryLabelDataset
    from sdv.metadata import SingleTableMetadata
    from sdv.sampling import Condition
    from utils.metrics import calculate_metrics
    from scripts.seed_manager import set_seed
    set_seed(seed)
    train, test = train_test_split(
        data, test_size=0.2, random_state=seed,
        stratify=data[target].astype(str) + '_' + data[sensitive].astype(str))
    train = train.copy(); test = test.copy()
    weights = None; dir_remover = None
    if scenario in ['S2', 'S6']:
        if mitigator_name == 'Reweighing':
            X_rw = train.drop(columns=[target]).set_index(sensitive, drop=True)
            y_rw = train[target]
            rw = Reweighing(prot_attr=sensitive)
            _, w = rw.fit_transform(X_rw, y_rw)
            weights = w.values if hasattr(w, 'values') else np.asarray(w)
        elif mitigator_name == 'DIRemover':
            bld_train = BinaryLabelDataset(df=train, label_names=[target], protected_attribute_names=[sensitive])
            dir_remover = DisparateImpactRemover(repair_level=1.0)
            train_repaired = dir_remover.fit_transform(bld_train)
            train_repaired_df, _ = train_repaired.convert_to_dataframe()
            for col in train.columns:
                if col in train_repaired_df.columns:
                    train[col] = train_repaired_df[col].values
    synth = None
    if scenario.startswith('S3') or scenario in ['S5', 'S6']:
        metadata = SingleTableMetadata()
        metadata.detect_from_dataframe(train)
        for col in list(metadata.columns.keys()):
            meta = metadata.columns[col]
            if meta['sdtype'] not in ['numerical', 'categorical', 'boolean', 'datetime']:
                if pd.api.types.is_numeric_dtype(train[col]):
                    metadata.update_column(column_name=col, sdtype='numerical')
                else:
                    metadata.update_column(column_name=col, sdtype='categorical')
        gen = build_generator(generator_name, metadata)
        if scenario.startswith('S3'):
            alpha = float(scenario.split('_')[1])
            gen.fit(train)
            n_to_generate = int((alpha - 1.0) * len(train))
            synth = gen.sample(n_to_generate)
            train_final = pd.concat([train, synth], ignore_index=True)
        else:
            train_for_gen = (train.sample(n=len(train), replace=True, weights=weights, random_state=seed)
                             if (scenario == 'S6' and weights is not None) else train)
            n_ideal = len(train_for_gen) // 4
            group_counts = train_for_gen.groupby([sensitive, target]).size()
            gen.fit(train_for_gen)
            synths = []
            for (sens_val, targ_val), count in group_counts.items():
                if count < n_ideal:
                    cond = Condition(num_rows=int(n_ideal - count),
                                     column_values={sensitive: sens_val, target: targ_val})
                    synths.append(gen.sample_from_conditions(conditions=[cond]))
            if synths:
                synth = pd.concat(synths, ignore_index=True)
                train_final = pd.concat([train, synth], ignore_index=True)
            else:
                train_final = train
            if scenario == 'S6' and weights is not None:
                X_rw2 = train_final.drop(columns=[target]).set_index(sensitive, drop=False)
                y_rw2 = train_final[target]
                rw2 = Reweighing(prot_attr=sensitive)
                _, w2 = rw2.fit_transform(X_rw2, y_rw2)
                weights = w2.values if hasattr(w2, 'values') else np.asarray(w2)
    else:
        train_final = train
    s_test = test[sensitive].values.copy()
    if scenario == 'S2' and mitigator_name == 'DIRemover':
        bld_test = BinaryLabelDataset(df=test, label_names=[target], protected_attribute_names=[sensitive])
        test_repaired = dir_remover.fit_transform(bld_test)
        test_repaired_df, _ = test_repaired.convert_to_dataframe()
        for col in test.columns:
            if col in test_repaired_df.columns:
                test[col] = test_repaired_df[col].values
    X_train = train_final.drop(columns=[target]).set_index(sensitive, drop=False)
    y_train = train_final[target]
    X_test = test.drop(columns=[target]).set_index(sensitive, drop=False)
    y_test = test[target]
    num_cols = X_train.select_dtypes(include='number').columns
    scaler = StandardScaler()
    X_train_scaled = X_train.copy(); X_test_scaled = X_test.copy()
    if len(num_cols) > 0:
        X_train_scaled[num_cols] = scaler.fit_transform(X_train[num_cols])
        X_test_scaled[num_cols] = scaler.transform(X_test[num_cols])
    results = []
    for model_name, model in get_models(seed).items():
        t0 = time.time()
        if weights is not None:
            model.fit(X_train_scaled, y_train, sample_weight=weights)
        else:
            model.fit(X_train_scaled, y_train)
        y_pred = model.predict(X_test_scaled)
        y_prob = model.predict_proba(X_test_scaled)[:, 1]
        m = calculate_metrics(y_test, y_pred, y_prob, s_test, save_path=None)
        m.update({'scenario': scenario, 'mitigator': mitigator_name, 'generator': generator_name,
                  'model': model_name, 'seed': seed, 'n_train_final': int(len(train_final)),
                  'n_synthetic': int(0 if synth is None else len(synth)), 'fit_seconds': time.time() - t0})
        results.append(m)
    return results
# ----------------------------------------------------------------------------------------------------


def prepare():
    raw = (UP / "data/compas-scores-two-years.csv").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == RAW_SHA
    from utils.data_loader_compas import load_compas
    df = load_compas(str(UP / "data/compas-scores-two-years.csv")).reset_index(drop=True)
    df.to_csv(OUT / "compas_clean.csv", index=False)
    g = df.groupby([SENSITIVE, TARGET]).size()
    man = {"raw_sha256": RAW_SHA, "raw_bytes": len(raw), "rows": int(len(df)), "columns": list(df.columns),
           "clean_sha256": hashlib.sha256((OUT / "compas_clean.csv").read_bytes()).hexdigest(),
           "race_counts": {"african_american_0": int((df.race == 0).sum()), "caucasian_1": int((df.race == 1).sum())},
           "strata": {f"race={a},recid={b}": int(v) for (a, b), v in g.items()},
           "base_rate_by_race": {str(k): float(v) for k, v in df.groupby(SENSITIVE)[TARGET].mean().items()},
           "seeds": seeds(), "test_size": 0.2, "peak_rss_mib": peak_mib()}
    dump(OUT / "splits_manifest.json", man)
    print(json.dumps(man), flush=True)


def load():
    return pd.read_csv(locate("compas_clean.csv"))


def branch(key):
    data = load(); rows = []; t0 = time.time()
    for sc, mit, gen in BRANCHES[key]:
        for s in seeds():
            t1 = time.time()
            r = run_single(sc, gen, mit, s, data, TARGET, SENSITIVE)
            for x in r:
                x["cell_seconds"] = time.time() - t1
            rows += r
            print(sc, mit, gen, s, f"{time.time() - t1:.1f}s", flush=True)
    dump(OUT / f"metrics_{key.replace('-', '_')}.json",
         {"branch": key, "rows": rows, "wall_seconds": time.time() - t0, "peak_rss_mib": peak_mib()})


def label(r):
    return r["scenario"] if r["mitigator"] in ("None",) else f"{r['scenario']}-{r['mitigator']}"


def aggregate():
    rows = []; bt = {}
    for k in BRANCHES:
        b = json.loads(locate(f"metrics_{k.replace('-', '_')}.json").read_text())
        rows += b["rows"]; bt[k] = {"wall_seconds": b["wall_seconds"], "peak_rss_mib": b["peak_rss_mib"]}
    df = pd.DataFrame(rows); df["config"] = df.apply(label, axis=1)
    df.to_csv(OUT / "metrics_all_seeds.csv", index=False)
    met = ["f1", "auc_roc", "auc_pr", "accuracy", "statistical_parity_difference", "disparate_impact",
           "equal_opportunity_difference", "average_absolute_odds_difference"]
    df["abs_spd"] = df.statistical_parity_difference.abs()
    summ = df.groupby(["config", "model"])[met + ["abs_spd"]].agg(["mean", "std"])
    summ.columns = [f"{a}_{b}" for a, b in summ.columns]; summ = summ.reset_index()
    summ.to_csv(OUT / "metrics_summary.csv", index=False)
    m = summ.set_index(["config", "model"])
    # C1
    util = df[["f1", "auc_roc", "auc_pr", "accuracy"]].to_numpy()
    c1 = bool(np.isfinite(df[met].to_numpy()).all() and (util >= 0).all() and (util <= 1).all()
              and df.statistical_parity_difference.between(-1, 1).all()
              and df.equal_opportunity_difference.between(-1, 1).all()
              and df.average_absolute_odds_difference.between(0, 1).all() and len(df) == 6 * 5 * 3)
    s1 = float(np.mean([m.loc[("S1", x), "abs_spd_mean"] for x in MODELS]))
    c3d = {x: {"S5": m.loc[("S5", x), "abs_spd_mean"], "S3_2.0": m.loc[("S3_2.0", x), "abs_spd_mean"]} for x in MODELS}
    c3n = sum(v["S5"] < v["S3_2.0"] for v in c3d.values())
    c4d = {}
    for x in MODELS:
        a, b = m.loc[("S1", x)], m.loc[("S6-Reweighing", x)]
        red = a.abs_spd_mean - b.abs_spd_mean
        c4d[x] = {"S1_abs_spd": a.abs_spd_mean, "S6_abs_spd": b.abs_spd_mean, "abs_reduction": red,
                  "rel_reduction": red / a.abs_spd_mean, "auc_drop": a.auc_roc_mean - b.auc_roc_mean,
                  "fair_ok": bool(red >= 0.05 or red / a.abs_spd_mean >= 0.20),
                  "auc_ok": bool(abs(a.auc_roc_mean - b.auc_roc_mean) <= 0.06)}
    c4n = sum(v["fair_ok"] and v["auc_ok"] for v in c4d.values())
    # C5 determinism: re-run seed 42 S1 and S5 with LogisticRegression
    data = load(); s0 = seeds()[0]; det = {}
    for sc, mit, gen in [("S1", "None", "Baseline"), ("S5", "None", "GaussianCopula")]:
        r = [x for x in run_single(sc, gen, mit, s0, data, TARGET, SENSITIVE) if x["model"] == "LogisticRegression"][0]
        o = df[(df.scenario == sc) & (df.model == "LogisticRegression") & (df.seed == s0)].iloc[0]
        det[sc] = {"auc_diff": abs(r["auc_roc"] - o.auc_roc),
                   "spd_diff": abs(r["statistical_parity_difference"] - o.statistical_parity_difference)}
    c5 = all(v["auc_diff"] <= 1e-6 and v["spd_diff"] <= 1e-6 for v in det.values())
    # Upstream comparison (LR and SVM; upstream CatBoost ran on GPU)
    up = pd.read_csv(UP / "outputs/compas_results.csv")
    up = up[up.generator.isin(["Baseline", "GaussianCopula"]) & up.seed.isin(seeds()) & up.model.isin(["LogisticRegression", "SVM"])]
    up["mitigator"] = up.mitigator.fillna("None")
    j = df.merge(up, on=["scenario", "mitigator", "generator", "model", "seed"], suffixes=("", "_up"))
    j["d_auc"] = (j.auc_roc - j.auc_roc_up).abs(); j["d_spd"] = (j.statistical_parity_difference - j.statistical_parity_difference_up).abs()
    j[["config", "model", "seed", "auc_roc", "auc_roc_up", "d_auc", "statistical_parity_difference",
       "statistical_parity_difference_up", "d_spd"]].to_csv(OUT / "reference_comparison.csv", index=False)
    refc = {c: {"rows": int(len(g)), "max_d_auc": float(g.d_auc.max()), "max_d_spd": float(g.d_spd.max()),
                "exact_1e6": bool((g.d_auc <= 1e-6).all() and (g.d_spd <= 1e-6).all())} for c, g in j.groupby("config")}
    rep = {"criteria": {
        "C1_completeness": {"pass": c1, "rows": int(len(df))},
        "C2_baseline_bias": {"pass": bool(s1 >= 0.08), "mean_abs_spd_S1": s1, "threshold": 0.08},
        "C3_S5_vs_S3": {"pass": bool(c3n >= 2), "classifiers_passing": int(c3n), "detail": c3d},
        "C4_hybrid_tradeoff": {"pass": bool(c4n >= 2), "classifiers_passing": int(c4n), "detail": c4d},
        "C5_determinism": {"pass": bool(c5), "seed": s0, "detail": det},
        "C6_operational": {"pass": "see README (1-slot wall time from daemon events; 2-slot not measured)",
                           "branch_wall_seconds": bt}},
        "reference_comparison": refc, "peak_rss_mib_aggregate": peak_mib()}
    dump(OUT / "validation_report.json", rep)
    print(json.dumps(rep["criteria"], default=float, indent=1), json.dumps(refc, indent=1), flush=True)


def render():
    import matplotlib.pyplot as plt
    summ = pd.read_csv(locate("metrics_summary.csv"))
    df = pd.read_csv(locate("metrics_all_seeds.csv"))
    rep = json.loads(locate("validation_report.json").read_text())
    data = load()
    cfgs = ["S1", "S2-Reweighing", "S2-DIRemover", "S3_2.0", "S5", "S6-Reweighing"]
    col = dict(zip(cfgs, ["#222222", "#4477aa", "#66ccee", "#ee6677", "#228833", "#aa3377"]))
    mk = {"LogisticRegression": "o", "SVM": "s", "CatBoost": "^"}
    fig, ax = plt.subplots(figsize=(8, 5.6))
    for _, r in summ.iterrows():
        ax.errorbar(r.abs_spd_mean, r.auc_roc_mean, xerr=r.abs_spd_std, yerr=r.auc_roc_std, fmt=mk[r.model],
                    color=col[r.config], ms=8, capsize=2, alpha=.9)
    for c in cfgs:
        ax.plot([], [], "o", color=col[c], label=c)
    for k, v in mk.items():
        ax.plot([], [], v, color="gray", label=k)
    ax.set_xlabel("|statistical parity difference| (lower = fairer)"); ax.set_ylabel("ROC AUC (higher = better)")
    ax.set_title("COMPAS: utility vs fairness, mean ± sd over 5 seeds\n(GaussianCopula generator, CPU)", fontsize=10)
    ax.legend(fontsize=8, ncol=2); ax.grid(alpha=.3); fig.tight_layout(); fig.savefig(OUT / "fairness_vs_utility_pareto.png", dpi=140); plt.close(fig)
    fig, axs = plt.subplots(1, 3, figsize=(14, 4.2), sharey=False)
    for ax, (met, t) in zip(axs, [("abs_spd", "|SPD|"), ("equal_opportunity_difference", "EOD (AA − Caucasian TPR)"), ("auc_roc", "ROC AUC")]):
        w = 0.13
        for i, c in enumerate(cfgs):
            s = summ[summ.config == c].set_index("model").loc[list(mk)]
            ax.bar(np.arange(3) + (i - 2.5) * w, s[f"{met}_mean"], w, yerr=s[f"{met}_std"], color=col[c], label=c, capsize=2)
        ax.set_xticks(range(3)); ax.set_xticklabels(list(mk)); ax.set_title(t, fontsize=10); ax.grid(axis="y", alpha=.3)
        if met == "auc_roc":
            ax.set_ylim(0.6, 0.76)
    axs[0].axhline(0.08, ls="--", color="k", lw=1); axs[0].legend(fontsize=7)
    fig.suptitle("Fairness and utility per scenario and classifier (5 seeds)", fontsize=11)
    fig.tight_layout(); fig.savefig(OUT / "scenario_fairness_bars.png", dpi=140); plt.close(fig)
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.9))
    nm = {0: "African-American", 1: "Caucasian"}
    g = data.groupby([SENSITIVE, TARGET]).size().unstack()
    g.index = [nm[i] for i in g.index]; g.plot.bar(ax=axs[0], color=["#4477aa", "#ee6677"], rot=0)
    axs[0].set_title("COMPAS strata (race × two-year recidivism)", fontsize=10); axs[0].legend(["no", "yes"], title="recid", fontsize=8)
    for v, c in nm.items():
        axs[1].hist(data[data.race == v].priors_count.clip(upper=20), bins=21, alpha=.55, label=c, density=True)
    axs[1].set_title("priors_count by race (clipped at 20)", fontsize=10); axs[1].legend(fontsize=8)
    pr = df[df.model == "LogisticRegression"].groupby("config").statistical_parity_difference.mean().reindex(cfgs)
    axs[2].barh(pr.index, pr.values, color=[col[c] for c in cfgs]); axs[2].axvline(0, color="k", lw=1)
    axs[2].set_title("LogReg SPD = P(ŷ=1|AA) − P(ŷ=1|Cauc)", fontsize=10)
    fig.suptitle("Real data: ProPublica COMPAS two-year recidivism (n=%d)" % len(data), fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "compas_data_view.png", dpi=130); plt.close(fig)
    rc = pd.read_csv(locate("reference_comparison.csv"))
    fig, axs = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax, (a, b, t) in zip(axs, [("auc_roc_up", "auc_roc", "ROC AUC"), ("statistical_parity_difference_up", "statistical_parity_difference", "SPD")]):
        for c in cfgs:
            s = rc[rc.config == c]; ax.scatter(s[a], s[b], color=col[c], s=18, label=c)
        lo, hi = min(rc[a].min(), rc[b].min()), max(rc[a].max(), rc[b].max())
        ax.plot([lo, hi], [lo, hi], "k--", lw=1); ax.set_xlabel(f"upstream {t}"); ax.set_ylabel(f"this run {t}"); ax.grid(alpha=.3)
    axs[0].legend(fontsize=7); fig.suptitle("Agreement with upstream compas_results.csv (LogReg + SVM, 5 seeds)", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "upstream_agreement.png", dpi=130); plt.close(fig)
    names = ["validation_report.json", "splits_manifest.json", "metrics_summary.csv", "metrics_all_seeds.csv",
             "reference_comparison.csv"] + [f"metrics_{k.replace('-', '_')}.json" for k in BRANCHES]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as t:
        for n in names:
            t.add(locate(n), arcname=n)
        for p in sorted(OUT.glob("*.png")):
            t.add(p, arcname=p.name)
    print("rendered", flush=True)


if __name__ == "__main__":
    a = sys.argv[1]
    {"prepare": prepare, "aggregate": aggregate, "render": render}.get(a, lambda: branch(a.removeprefix("branch-")))()
