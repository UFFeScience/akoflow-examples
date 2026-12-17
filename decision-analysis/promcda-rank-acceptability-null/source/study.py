"""Rank acceptability with ProMCDA: baseline, uncertainty sweep and symmetric null. Synthetic data, seed 42 (fixed inside the package)."""
import csv
import json
import logging
import os
import resource
import sys
import tarfile
import time
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
ALTS = ["A1 dominant", "A2", "A3", "A4", "A5", "A6 dominated"]
SPEC = {
    "synthetic": True,
    "n_mc": 2000,
    "seed": 42,
    "criteria": ["efficiency", "reliability", "acceptance", "cost", "emissions"],
    "polarity": ["+", "+", "+", "-", "-"],
    "weights": [0.25, 0.20, 0.15, 0.25, 0.15],
    "uncertainty": "normal, standard deviation = sigma x mean",
    "baseline_sigma": 0.05,
    "sweep_sigma": [0.05, 0.15, 0.30, 0.50],
    "null_sigma": 0.15,
    "alternatives": ALTS,
    "means": [[90, 85, 80, 40, 30], [75, 60, 70, 70, 45], [65, 75, 55, 55, 70],
              [70, 65, 60, 60, 60], [55, 70, 65, 75, 50], [40, 40, 35, 95, 90]],
    "null_alternatives": [f"N{i}" for i in range(1, 7)],
    "null_means": [[65, 65, 60, 65, 60]] * 6,
    "criterion_settings": ["ws-minmax_01", "geom-minmax_no0"],
}
MAIN = SPEC["criterion_settings"]
NICE = {"ws-minmax_01": "weighted sum, min-max", "geom-minmax_no0": "geometric mean, min-max"}


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def spec():
    return json.loads(locate("decision_inputs.json").read_text())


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


def promcda(means, sigma, s, norm=None, aggs=("weighted_sum", "geometric")):
    """Per-draw ProMCDA scores: {setting: array (draws, alternatives)}, plus the normalized draws."""
    import pandas as pd
    from mcda.configuration.config import Config
    from mcda.mcda_with_robustness import MCDAWithRobustness
    from mcda.utils_for_parallelization import parallelize_aggregation, parallelize_normalization
    logging.getLogger().setLevel(logging.WARNING)
    config = Config({
        "input_matrix_path": "in-memory", "output_path": "unused", "polarity_for_each_indicator": s["polarity"],
        "sensitivity": {"sensitivity_on": "no", "normalization": norm or "minmax", "aggregation": "weighted_sum"},
        "robustness": {"robustness_on": "yes", "on_single_weights": "no", "on_all_weights": "no", "given_weights": s["weights"], "on_indicators": "yes"},
        "monte_carlo_sampling": {"monte_carlo_runs": s["n_mc"], "num_cores": 1, "marginal_distribution_for_each_indicator": ["normal"] * 5}})
    table = {}
    for j, c in enumerate(s["criteria"]):
        table[c + "_mean"] = [float(m[j]) for m in means]
        table[c + "_std"] = [float(m[j]) * sigma for m in means]
    draws = MCDAWithRobustness(config, pd.DataFrame(table)).create_n_randomly_sampled_matrices()
    normalized = parallelize_normalization(draws, s["polarity"], norm)
    scores = {}
    for agg in aggs:
        res = parallelize_aggregation([(s["weights"], d) for d in normalized], agg)
        for col in res[0].columns:
            scores[col] = np.array([r[col].to_numpy(dtype=float) for r in res])
    return scores, normalized


def acceptability(score):
    """P(alternative i has rank r), rank 1 = highest score; ties share the ranks they span. Also the number of draws with a tie."""
    n, k = score.shape
    p, ties = np.zeros((k, k)), 0
    for row in score:
        better = (row[None, :] > row[:, None]).sum(1)
        equal = (row[None, :] == row[:, None]).sum(1)
        ties += bool((equal > 1).any())
        for i in range(k):
            p[i, better[i]:better[i] + equal[i]] += 1 / equal[i]
    return p / n, ties


def entropy(p):
    q = np.where(p > 0, p, 1)
    return -(p * np.log2(q)).sum(1)


def rank_rows(setting, sigma, names, score):
    p, ties = acceptability(score)
    h, mean = entropy(p), score.mean(0)
    order = (-mean).argsort().argsort() + 1
    return [{"setting": setting, "sigma": sigma, "alternative": names[i], **{f"p_rank_{r + 1}": p[i, r] for r in range(len(names))},
             "entropy_bits": h[i], "mean_score": mean[i], "std_score": score[:, i].std(ddof=1), "rank_of_mean_score": int(order[i]),
             "draws_with_ties": ties} for i in range(len(names))]


def prepare():
    t0 = time.time()
    assert abs(sum(SPEC["weights"]) - 1) < 1e-12
    (OUT / "decision_inputs.json").write_text(json.dumps(SPEC, indent=1) + "\n")
    finish("prepare", t0)


def baseline():
    t0 = time.time()
    s = spec()
    import pandas as pd
    from mcda.configuration.config import Config  # noqa: F401  (import check)
    from mcda.utility_functions.aggregation import Aggregation
    from mcda.utility_functions.normalization import Normalization
    from mcda.utils_for_parallelization import parallelize_aggregation
    aggs = ("weighted_sum", "geometric", "harmonic", "minimum")
    scores, normalized = promcda(s["means"], s["baseline_sigma"], s, None, aggs)
    rows = [r for k in sorted(scores, key=lambda k: (k not in MAIN, k)) for r in rank_rows(k, s["baseline_sigma"], s["alternatives"], scores[k])]
    write_csv("branch_a_baseline_ranks.csv", rows)
    # deterministic scoring at the mean values
    norm = Normalization(pd.DataFrame(s["means"], dtype=float), s["polarity"])
    agg = Aggregation(s["weights"])
    det = {"ws-minmax_01": np.asarray(agg.weighted_sum(norm.minmax((0, 1))), float), "geom-minmax_no0": np.asarray(agg.geometric(norm.minmax((0.1, 1))), float)}
    write_csv("deterministic_scores.csv", [{"setting": k, "alternative": a, "score": v[i], "rank": int((v > v[i]).sum()) + 1}
                                           for k, v in det.items() for i, a in enumerate(s["alternatives"])])
    # does the all-methods call label its columns correctly?
    joint = parallelize_aggregation([(s["weights"], normalized[0])], None)[0]
    label = []
    for col in joint.columns:
        v = joint[col].to_numpy(dtype=float)
        match = [k for k in scores if np.allclose(scores[k][0], v, rtol=1e-12, atol=1e-12)]
        label.append({"column_label_from_all_methods_call": col, "actual_content": "|".join(match), "label_correct": match == [col]})
    write_csv("all_methods_label_check.csv", label)
    again, _ = promcda(s["means"], s["baseline_sigma"], s, "minmax")
    finish("baseline", t0, repeat_identical=all(np.array_equal(again[k], scores[k]) for k in MAIN), cpu_count=os.cpu_count())


def sweep():
    t0 = time.time()
    s = spec()
    rows = []
    for sigma in s["sweep_sigma"]:
        scores, _ = promcda(s["means"], sigma, s, "minmax")
        for k in MAIN:
            rows += rank_rows(k, sigma, s["alternatives"], scores[k])
    write_csv("branch_b_uncertainty_sweep.csv", rows)
    finish("sweep", t0)


def null():
    t0 = time.time()
    s = spec()
    scores, _ = promcda(s["null_means"], s["null_sigma"], s, "minmax")
    write_csv("branch_c_null_ranks.csv", [r for k in MAIN for r in rank_rows(k, s["null_sigma"], s["null_alternatives"], scores[k])])
    finish("null", t0)


def matrix(rows):
    return np.array([[float(r[f"p_rank_{i}"]) for i in range(1, 7)] for r in rows])


def pick(rows, setting, sigma=None):
    return [r for r in rows if r["setting"] == setting and (sigma is None or float(r["sigma"]) == sigma)]


def aggregate():
    t0 = time.time()
    s = spec()
    a, b, c = (read_csv(n) for n in ("branch_a_baseline_ranks.csv", "branch_b_uncertainty_sweep.csv", "branch_c_null_ranks.csv"))
    stage = json.loads(locate("stage-baseline.json").read_text())
    labels = read_csv("all_methods_label_check.csv")
    summary, worst = [], 0.0
    for branch, rows in (("baseline", a), ("sweep", b), ("null", c)):
        for k in dict.fromkeys(r["setting"] for r in rows):
            for sg in dict.fromkeys(float(r["sigma"]) for r in rows):
                g = pick(rows, k, sg)
                p = matrix(g)
                dev = max(abs(p.sum(0) - 1).max(), abs(p.sum(1) - 1).max())
                worst = max(worst, dev)
                summary.append({"branch": branch, "setting": k, "sigma": sg, "p_rank1_first_alternative": p[0, 0], "p_rank6_last_alternative": p[-1, -1],
                                "mean_entropy_bits": np.mean([float(r["entropy_bits"]) for r in g]), "min_p_rank1": p[:, 0].min(), "max_p_rank1": p[:, 0].max(),
                                "max_sum_deviation": dev, "draws_with_ties": int(g[0]["draws_with_ties"])})
    write_csv("summary_metrics.csv", summary)
    c1, c2, c3 = {}, {}, {}
    for k in MAIN:
        p = matrix(pick(a, k))
        c1[k] = {"p_dominant_rank1": p[0, 0], "p_dominated_rank6": p[5, 5], "passed": bool(p[0, 0] >= 0.85 and p[5, 5] >= 0.85)}
        g = [r for r in summary if r["branch"] == "sweep" and r["setting"] == k]
        p1, h = [r["p_rank1_first_alternative"] for r in g], [r["mean_entropy_bits"] for r in g]
        c2[k] = {"p_dominant_rank1": p1, "mean_entropy_bits": h, "non_increasing_within_0.02": all(y <= x + 0.02 for x, y in zip(p1, p1[1:])),
                 "entropy_higher_at_0.50_than_0.05": h[-1] > h[0], "entropy_rises_at_every_step": all(y > x for x, y in zip(h, h[1:]))}
        c2[k]["passed"] = c2[k]["non_increasing_within_0.02"] and c2[k]["entropy_higher_at_0.50_than_0.05"]
        q = matrix(pick(c, k))
        c3[k] = {"p_rank1": q[:, 0].tolist(), "all_cells_min": q.min(), "all_cells_max": q.max(), "passed": bool(((q[:, 0] >= 0.1267) & (q[:, 0] <= 0.2067)).all())}
    finite = all(np.isfinite(float(v)) for rows in (a, b, c, summary) for r in rows for key, v in r.items() if key not in ("setting", "alternative", "branch"))
    both = lambda d: all(v["passed"] for v in d.values())
    report = {"synthetic_data": True,
              "criterion_1_baseline": {"passed": both(c1), **c1},
              "criterion_1b_doubly_stochastic": {"passed": bool(worst <= 1e-6), "largest_deviation_all_branches": worst},
              "criterion_2_uncertainty_sweep": {"passed": both(c2), **c2},
              "criterion_3_symmetric_null": {"passed": both(c3), **c3},
              "criterion_4_operational": {"finite_outputs": finite, "in_run_repeat_identical": stage["repeat_identical"], "one_vs_two_slots": "not measured"},
              "label_check_not_a_criterion": {"columns": len(labels), "mislabelled": [r for r in labels if r["label_correct"] != "True"]}}
    (OUT / "validation_report.json").write_text(json.dumps(report, indent=1, allow_nan=False, default=lambda v: v.item()) + "\n")
    print(json.dumps(report, default=lambda v: v.item()))
    finish("aggregate", t0)


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t0 = time.time()
    s = spec()
    a, b, c = (read_csv(n) for n in ("branch_a_baseline_ranks.csv", "branch_b_uncertainty_sweep.csv", "branch_c_null_ranks.csv"))
    shades = plt.get_cmap("viridis")(np.linspace(0.05, 0.95, 6))
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.6), sharex=True, sharey=True, constrained_layout=True)
    for i, (sg, src) in enumerate(((s["baseline_sigma"], a), (s["sweep_sigma"][-1], b))):
        for j, k in enumerate(MAIN):
            p, left, ax = matrix(pick(src, k, sg)), np.zeros(6), axes[i, j]
            for r in range(6):
                ax.barh(range(6), p[:, r], left=left, color=shades[r], edgecolor="white", lw=0.5, label=f"rank {r + 1}")
                left += p[:, r]
            ax.set_yticks(range(6), s["alternatives"])
            ax.set_title(f"{NICE[k]}, σ = {sg}")
            ax.set_xlim(0, 1)
    axes[0, 0].invert_yaxis()
    for ax in axes[1]:
        ax.set_xlabel("probability")
    fig.legend(*axes[0, 0].get_legend_handles_labels(), ncol=6, loc="outside lower center")
    fig.savefig(OUT / "fig_rank_acceptability.png", dpi=140)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), constrained_layout=True)
    m = [r for r in read_csv("summary_metrics.csv") if r["branch"] == "sweep"]
    for k, col, mk in zip(MAIN, ("#4477aa", "#ee6677"), "os"):
        g = [r for r in m if r["setting"] == k]
        x = [float(r["sigma"]) for r in g]
        axes[0].plot(x, [float(r["p_rank1_first_alternative"]) for r in g], mk + "-", color=col, label=NICE[k])
        axes[1].plot(x, [float(r["mean_entropy_bits"]) for r in g], mk + "-", color=col, label=NICE[k])
    axes[0].axhline(1 / 6, color="grey", ls="--", lw=1, label="pure chance, 1/6")
    axes[1].axhline(np.log2(6), color="grey", ls="--", lw=1, label="maximum, log2(6)")
    axes[0].set(title="Dominant alternative keeps rank 1", ylabel="P(rank 1)", ylim=(0, 1.05))
    axes[1].set(title="Rank entropy, mean over alternatives", ylabel="bits", ylim=(0, 2.8))
    for ax in axes:
        ax.set_xlabel("uncertainty σ (standard deviation / mean)")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=9)
    fig.savefig(OUT / "fig_uncertainty_sensitivity.png", dpi=140)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 5), constrained_layout=True)
    for ax, k in zip(axes, MAIN):
        p = matrix(pick(c, k))
        im = ax.imshow(p, cmap="RdBu_r", vmin=1 / 6 - 0.04, vmax=1 / 6 + 0.04)
        for i in range(6):
            for j in range(6):
                ax.text(j, i, f"{p[i, j]:.3f}", ha="center", va="center", fontsize=9)
        ax.set_xticks(range(6), range(1, 7))
        ax.set_yticks(range(6), s["null_alternatives"])
        ax.set(xlabel="rank", title=NICE[k])
    fig.colorbar(im, ax=axes, label="probability (centre 1/6, range ±0.04)")
    fig.suptitle("Symmetric null: six identically distributed alternatives")
    fig.savefig(OUT / "fig_symmetric_null_matrix.png", dpi=140)
    plt.close(fig)

    names = ["decision_inputs.json", "branch_a_baseline_ranks.csv", "deterministic_scores.csv", "all_methods_label_check.csv", "branch_b_uncertainty_sweep.csv",
             "branch_c_null_ranks.csv", "summary_metrics.csv", "validation_report.json"] + [f"stage-{k}.json" for k in ("prepare", "baseline", "sweep", "null", "aggregate")]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:
        for name in names:
            tar.add(locate(name), arcname=name)
    finish("render", t0)


if __name__ == "__main__":
    {"prepare": prepare, "baseline": baseline, "sweep": sweep, "symmetric-null": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
