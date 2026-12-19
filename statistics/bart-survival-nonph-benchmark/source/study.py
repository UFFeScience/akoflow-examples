"""BART-Survival (SurvBART, bart-survival 0.2.5, Apache-2.0) vs Cox PH and Kaplan-Meier under
proportional and non-proportional Weibull hazards (AkoFlow Community Explorer #1423; slice of
Tiegs, Raykin & Rochlin, JOSS 2025, doi:10.21105/joss.07213).

All data are SYNTHETIC: Weibull survival times from bart_survival.simulation.simulate_survival,
scenarios complex_1 (PH) and complex_3 (Non-PH) of the companion suite twj8CDC/bart_survival_paper (MIT),
N_train=300, N_test=150, exponential random censoring plus end of study at t=180, K=10 intervals of width 18.
"""
import hashlib, json, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings("ignore")
SEED, PERM_SEED, NTR, NTE, EOS, TS = 42, 42, 300, 150, 180, 18
# Scenario definitions copied verbatim from the companion validation suite
# twj8CDC/bart_survival_paper@32c1d0e (MIT), src/config/scenarios.py: complex_1 (PH) and complex_3 (Non-PH).
DGP = {
    "ph": {"x_vars": 9, "VAR_CLASS": [2] * 9, "VAR_PROB": [0.5] * 9,
           "scale": "np.exp(3 + 0.1*(x_mat[:,0] + x_mat[:,1] + x_mat[:,2] + x_mat[:,3] + x_mat[:,4] + x_mat[:,5]) + x_mat[:,6])",
           "shape": "2", "cens_scale": 3.5, "label": "complex_1: proportional hazards (Weibull shape 2)"},
    "nonph": {"x_vars": 10, "VAR_CLASS": [2, 2, 1, 1, 1, 1, 1, 1, 1, 1], "VAR_PROB": [0.5, 0.5] + [None] * 8,
              "scale": "50 + 100*x_mat[:,0] - 100*x_mat[:,1]*x_mat[:,0] + 10*x_mat[:,2] + 20*np.power(x_mat[:,3],2) + 20 * x_mat[:,3] * x_mat[:,4]",
              "shape": "1 + 2*x_mat[:,0] + 1*x_mat[:,1]*x_mat[:,0] + .1*x_mat[:,1]*np.power(x_mat[:,4],2)",
              "cens_scale": 2.5, "label": "complex_3: non-proportional hazards (shape 1 + 2x0 + x0x1 + 0.1x1x4^2)"},
}
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(name, obj): (OUT / name).write_text(json.dumps(obj, indent=1, default=float))
def load(name): return json.loads((OUT / name).read_text())
def peak_mib(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def savefig(fig, name):
    import matplotlib.pyplot as plt
    fig.savefig(OUT / name, dpi=150, bbox_inches="tight"); plt.close(fig)


def gen(kind, rng, n):
    from bart_survival.simulation import get_x_matrix, simulate_survival
    d = DGP[kind]
    x = get_x_matrix(N=n, x_vars=d["x_vars"], VAR_CLASS=d["VAR_CLASS"], VAR_PROB=d["VAR_PROB"], rng=rng)
    ev, _, _ = simulate_survival(x, scale_f=d["scale"], shape_f=d["shape"], eos=EOS,
                                 cens_scale=d["cens_scale"], time_scale=TS, rng=rng)
    # ground truth on the full K=10 grid (t = 18, 36, ..., 180) regardless of the sample's last observed time
    _, sc = simulate_survival(x, scale_f=d["scale"], shape_f=d["shape"], eos=EOS, time_scale=TS, true_only=True)
    assert sc["sv_true"].shape[1] == EOS // TS
    return x, ev["t_event"].ravel().astype(float), ev["status"].ravel().astype(int), sc["sv_true"]


def act_generate():
    man = {"synthetic": True, "generator": "bart_survival.simulation.simulate_survival (Weibull)",
           "n_train": NTR, "n_test": NTE, "source": "twj8CDC/bart_survival_paper@32c1d0e80a484ae0b3c6085e6effe3fe0b531c2f src/config/scenarios.py (MIT)",
           "end_of_study": EOS, "time_scale": TS, "intervals": EOS // TS, "seed": SEED, "dgp": {}}
    for i, kind in enumerate(DGP):
        rng = np.random.default_rng(SEED + i)
        xtr, ttr, etr, _ = gen(kind, rng, NTR)
        xte, tte, ete, ste = gen(kind, rng, NTE)
        np.savez(OUT / f"data_{kind}.npz", xtr=xtr, ttr=ttr, etr=etr, xte=xte, tte=tte, ete=ete, ste=ste)
        man["dgp"][kind] = {**DGP[kind], "censoring_train": float(1 - etr.mean()), "censoring_test": float(1 - ete.mean()),
                            "true_survival_grid": list(range(TS, EOS + 1, TS)), "sha256": sha(OUT / f"data_{kind}.npz")}
    dump("dataset_manifest.json", man); print(json.dumps(man, indent=1))


def data(kind):
    z = np.load(OUT / f"data_{kind}.npz")
    return {k: z[k] for k in z.files}


def grid(): return np.arange(TS, EOS + 1, TS, dtype=float)


def fit_bart(x, t, e, seed=SEED):
    from bart_survival import SurvBART
    m = SurvBART.preset_fast(cores=1)
    t0 = time.perf_counter()
    m.fit_survival(x, t, e, time_scale=TS, progressbar=False, random_seed=seed)
    fit_s = time.perf_counter() - t0
    pr = m.predict_survival(x_te_holder[0], times=grid(), return_quantiles=True)
    return m, pr, fit_s


x_te_holder = [None]


def cindex(t, e, risk):
    from lifelines.utils import concordance_index
    return float(concordance_index(t, -risk, e))


def ibs(S, t, e, ttr, etr):
    """IPCW integrated Brier score over the K-interval grid (censoring KM fitted on train)."""
    from lifelines import KaplanMeierFitter
    G = KaplanMeierFitter().fit(ttr, 1 - etr)
    g = lambda s: np.clip(G.survival_function_at_times(np.atleast_1d(s)).to_numpy(), 1e-3, None)
    gt = g(t); bs = []
    for j, s in enumerate(grid()):
        died = (t <= s) & (e == 1); alive = t > s
        val = np.where(died, S[:, j] ** 2 / gt, 0.0) + np.where(alive, (1 - S[:, j]) ** 2 / g(s)[0], 0.0)
        bs.append(float(val.mean()))
    return float(np.trapezoid(bs, grid()) / (grid()[-1] - grid()[0])), bs


def evaluate(S, d, lower=None, upper=None):
    risk = (1 - S).sum(1)
    r = {"rmse": float(np.sqrt(np.mean((S - d["ste"]) ** 2))), "c_index": cindex(d["tte"], d["ete"], risk)}
    r["ibs"], r["brier_by_time"] = ibs(S, d["tte"], d["ete"], d["ttr"], d["etr"])
    if lower is not None:
        r["ci95_coverage"] = float(np.mean((d["ste"] >= lower) & (d["ste"] <= upper)))
        r["ci95_mean_width"] = float(np.mean(upper - lower))
    return r


def baselines(d):
    from lifelines import CoxPHFitter, KaplanMeierFitter
    import pandas as pd
    FEAT = [f"x{i}" for i in range(d["xtr"].shape[1])]
    df = pd.DataFrame(d["xtr"], columns=FEAT); df["T"] = d["ttr"]; df["E"] = d["etr"]
    cph = CoxPHFitter().fit(df, "T", "E")
    Sc = cph.predict_survival_function(pd.DataFrame(d["xte"], columns=FEAT), times=grid()).to_numpy().T
    km = KaplanMeierFitter().fit(d["ttr"], d["etr"])
    Sk = np.tile(km.survival_function_at_times(grid()).to_numpy(), (len(d["xte"]), 1))
    return Sc, Sk, {k: float(v) for k, v in cph.params_.items()}


def act_benchmark(kind):
    d = data(kind); x_te_holder[0] = d["xte"]
    Sc, Sk, coefs = baselines(d)
    m, pr, fit_s = fit_bart(d["xtr"], d["ttr"], d["etr"])
    res = {"dgp": kind, "survbart": {**evaluate(pr["mean"], d, pr["lower"], pr["upper"]), "fit_seconds": round(fit_s, 2)},
           "cox_ph": {**evaluate(Sc, d), "coefficients": coefs}, "kaplan_meier": evaluate(Sk, d),
           "config": {"preset": "preset_fast", "trees": m.trees, "draws": m.draws, "tune": m.tune, "chains": m.chains,
                      "thin": m.thin, "cores": 1, "random_seed": SEED}, "peak_rss_mib": peak_mib()}
    np.savez(OUT / f"curves_{kind}.npz", bart=pr["mean"], lower=pr["lower"], upper=pr["upper"], cox=Sc, km=Sk, true=d["ste"])
    dump(f"benchmark_{kind}.json", res); print(json.dumps({k: v for k, v in res.items()}, indent=1, default=float))


def act_negative():
    d = data("nonph"); x_te_holder[0] = d["xte"]
    perm = np.random.default_rng(PERM_SEED).permutation(NTR)
    m, pr, fit_s = fit_bart(d["xtr"], d["ttr"][perm], d["etr"][perm])
    r = {"permutation_seed": PERM_SEED, "survbart": {**evaluate(pr["mean"], d, pr["lower"], pr["upper"]),
         "fit_seconds": round(fit_s, 2)}, "peak_rss_mib": peak_mib()}
    np.savez(OUT / "curves_negative.npz", bart=pr["mean"])
    dump("negative_control.json", r); print(json.dumps(r, indent=1, default=float))


def act_determinism():
    d = data("nonph"); x_te_holder[0] = d["xte"]
    runs = []
    for _ in range(2):
        m, pr, fit_s = fit_bart(d["xtr"], d["ttr"], d["etr"], seed=SEED); runs.append((pr, fit_s))
    a, b = runs[0][0]["mean"], runs[1][0]["mean"]
    sv = runs[0][0]["sv"]
    diffs = np.diff(np.concatenate([np.ones(sv.shape[:2] + (1,)), sv], axis=2), axis=2)
    r = {"max_abs_diff_mean_curves": float(np.max(np.abs(a - b))),
         "sha256_run1": hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest(),
         "sha256_run2": hashlib.sha256(np.ascontiguousarray(b).tobytes()).hexdigest(),
         "draw_curves_checked": int(sv.shape[0] * sv.shape[1]),
         "max_survival_value": float(sv.max()), "min_survival_value": float(sv.min()),
         "max_positive_step": float(diffs.max()), "monotone_all_draws": bool(diffs.max() <= 1e-12 and sv.max() <= 1.0 and sv.min() >= 0.0),
         "fit_seconds": [round(x[1], 2) for x in runs], "peak_rss_mib": peak_mib()}
    dump("determinism.json", r); print(json.dumps(r, indent=1))


def act_aggregate():
    ph, nph, neg, det = load("benchmark_ph.json"), load("benchmark_nonph.json"), load("negative_control.json"), load("determinism.json")
    c = []
    def add(i, desc, ok, obs): c.append({"id": i, "criterion": desc, "passed": bool(ok), "observed": obs})
    b, x, k = ph["survbart"], ph["cox_ph"], ph["kaplan_meier"]
    add("C1a", "PH: Cox and SurvBART C-index >= 0.70", b["c_index"] >= .70 and x["c_index"] >= .70, f"SurvBART {b['c_index']:.3f}, Cox {x['c_index']:.3f}")
    add("C1b", "PH: Cox and SurvBART survival RMSE <= 0.12", b["rmse"] <= .12 and x["rmse"] <= .12, f"SurvBART {b['rmse']:.4f}, Cox {x['rmse']:.4f}")
    add("C1c", "PH: both beat Kaplan-Meier on RMSE", b["rmse"] < k["rmse"] and x["rmse"] < k["rmse"], f"KM {k['rmse']:.4f}")
    b, x = nph["survbart"], nph["cox_ph"]
    add("C2a", "Non-PH: RMSE_SurvBART <= RMSE_Cox - 0.02", b["rmse"] <= x["rmse"] - .02, f"SurvBART {b['rmse']:.4f}, Cox {x['rmse']:.4f}, gap {x['rmse'] - b['rmse']:.4f}")
    add("C2b", "Non-PH: SurvBART C-index >= 0.68", b["c_index"] >= .68, f"{b['c_index']:.3f}")
    add("C2c", "Non-PH: SurvBART 95% CI coverage in [0.80, 0.99]", .80 <= b["ci95_coverage"] <= .99, f"{b['ci95_coverage']:.3f}")
    n = neg["survbart"]
    add("C3a", "Permuted outcome: SurvBART C-index in [0.42, 0.58]", .42 <= n["c_index"] <= .58, f"{n['c_index']:.3f}")
    add("C3b", "Permuted outcome: RMSE worse than unpermuted Non-PH", n["rmse"] > b["rmse"], f"{n['rmse']:.4f} vs {b['rmse']:.4f}")
    add("C4a", "Same seed twice: max |diff| of mean curves <= 1e-6", det["max_abs_diff_mean_curves"] <= 1e-6, f"{det['max_abs_diff_mean_curves']:.3g}")
    add("C4b", "All posterior survival curves in [0,1] and non-increasing", det["monotone_all_draws"], f"{det['draw_curves_checked']} draw-curves, max step {det['max_positive_step']:.3g}")
    rows = []
    for name, r in (("ph", ph), ("nonph", nph)):
        for mdl in ("survbart", "cox_ph", "kaplan_meier"):
            rows.append({"dgp": name, "model": mdl, **{q: r[mdl].get(q) for q in ("rmse", "c_index", "ibs", "ci95_coverage")}})
    rows.append({"dgp": "nonph-permuted", "model": "survbart", **{q: n.get(q) for q in ("rmse", "c_index", "ibs", "ci95_coverage")}})
    import csv
    with open(OUT / "metrics_summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader()
        for r in rows: w.writerow({q: ("not applicable" if v is None else v) for q, v in r.items()})
    v = {"criteria": c, "passed": sum(x["passed"] for x in c), "total": len(c), "synthetic_data": True}
    dump("validation.json", v); print(json.dumps(v, indent=1))


def act_gallery():
    import matplotlib.pyplot as plt
    v = load("validation.json"); man = load("dataset_manifest.json")
    t = grid(); cols = {"bart": "C0", "cox": "C3", "km": "C7"}
    for kind in DGP:
        z = np.load(OUT / f"curves_{kind}.npz"); d = data(kind)
        idx = [int(np.argmin(d["xte"][:, 0])), int(np.argmax(d["xte"][:, 0])), int(np.argmin(d["xte"][:, 2] - d["xte"][:, 3])), int(np.argmax(d["xte"][:, 2] - d["xte"][:, 3]))]
        fig, ax = plt.subplots(1, 4, figsize=(14, 3.6), sharey=True)
        for a, i in zip(ax, idx):
            a.plot(t, z["true"][i], "k-", lw=2, label="true S(t|x)")
            a.plot(t, z["bart"][i], color=cols["bart"], marker="o", ms=3, label="SurvBART mean")
            a.fill_between(t, z["lower"][i], z["upper"][i], color=cols["bart"], alpha=.2, label="SurvBART 95% CI")
            a.plot(t, z["cox"][i], color=cols["cox"], ls="--", label="Cox PH")
            a.plot(t, z["km"][i], color=cols["km"], ls=":", label="Kaplan-Meier")
            a.set(title=f"test subject {i} (x0={int(d['xte'][i, 0])})", xlabel="time"); a.set_ylim(-.02, 1.02)
        ax[0].set_ylabel("survival probability"); ax[0].legend(fontsize=7)
        fig.suptitle(f"SYNTHETIC {DGP[kind]['label']}: predicted vs true survival"); savefig(fig, f"survival_curves_{kind}.png")
    ph, nph, neg = load("benchmark_ph.json"), load("benchmark_nonph.json"), load("negative_control.json")
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    labels = ["SurvBART", "Cox PH", "Kaplan-Meier"]; keys = ["survbart", "cox_ph", "kaplan_meier"]; xs = np.arange(3); w = .38
    for a, met, title in zip(ax, ("rmse", "c_index", "ibs"), ("survival-curve RMSE (lower better)", "Harrell C-index (higher better)", "integrated Brier score (lower better)")):
        a.bar(xs - w / 2, [ph[k][met] for k in keys], w, label="PH DGP"); a.bar(xs + w / 2, [nph[k][met] for k in keys], w, label="Non-PH DGP")
        a.axhline(neg["survbart"][met], color="k", ls=":", label="SurvBART, permuted outcome")
        a.set_xticks(xs, labels, fontsize=8); a.set_title(title, fontsize=9)
    ax[1].axhline(.5, color="grey", lw=.8); ax[0].legend(fontsize=7)
    fig.suptitle("SYNTHETIC benchmark, held-out test set (N=150)"); savefig(fig, "metrics_comparison.png")
    z = np.load(OUT / "curves_nonph.npz"); d = data("nonph")
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    for a, key, name in ((ax[0], "bart", "SurvBART"), (ax[1], "cox", "Cox PH")):
        for g, c in ((0, "C1"), (1, "C2")):
            m = d["xte"][:, 0] == g
            a.plot(t, z["true"][m].mean(0), color=c, lw=2, label=f"true, x0={g}")
            a.plot(t, z[key][m].mean(0), color=c, ls="--", marker="o", ms=3, label=f"{name}, x0={g}")
        a.set(title=f"{name}: group-mean survival, Non-PH DGP", xlabel="time", ylabel="S(t)"); a.legend(fontsize=7)
    savefig(fig, "nonph_group_survival.png")
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(t, ph["survbart"]["brier_by_time"], "o-", label="SurvBART PH"); ax.plot(t, ph["cox_ph"]["brier_by_time"], "s--", label="Cox PH, PH DGP")
    ax.plot(t, nph["survbart"]["brier_by_time"], "o-", label="SurvBART Non-PH"); ax.plot(t, nph["cox_ph"]["brier_by_time"], "s--", label="Cox PH, Non-PH DGP")
    ax.plot(t, nph["kaplan_meier"]["brier_by_time"], ":", color="grey", label="Kaplan-Meier, Non-PH")
    ax.set(xlabel="time", ylabel="IPCW Brier score", title="Time-dependent Brier score (SYNTHETIC)"); ax.legend(fontsize=7)
    savefig(fig, "brier_by_time.png")
    figs = sorted(x.name for x in OUT.glob("*.png"))
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for f in sorted(OUT.iterdir()):
            if f.name != "results-bundle.tar.gz": tf.add(f, arcname=f"results/{f.name}")
    dump("gallery_meta.json", {"figures": figs, "bundle_sha256": sha(OUT / "results-bundle.tar.gz"), "peak_rss_mib": peak_mib(),
                               "censoring": {k: man["dgp"][k]["censoring_train"] for k in DGP}})
    print(json.dumps(v["criteria"], indent=1))


ACTS = {"generate-data": act_generate, "ph-benchmark": lambda: act_benchmark("ph"),
        "nonph-benchmark": lambda: act_benchmark("nonph"), "negative-control": act_negative,
        "determinism-invariants": act_determinism, "aggregate-and-validate": act_aggregate, "render-gallery": act_gallery}

if __name__ == "__main__":
    ACTS[sys.argv[1]]()
