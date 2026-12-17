# Probabilistic multi-criteria ranking with ProMCDA: rank acceptability, uncertainty sweep and symmetric null

Hub: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1350-promcda-rank-acceptability?version=1) · `akoflow://hub/publications/774112f5-ede3-4653-91c1-163408674a25/versions/1`

## 1. Overview

Multi-criteria decision analysis ranks options that are good on some criteria and poor on others. When the inputs are uncertain, one ranking hides how often it would change. `ProMCDA` draws the inputs many times and scores every draw. This workflow turns those scores into **rank acceptability**: the probability that each option takes each rank. It asks:

1. Does a clearly best option stay first, and a clearly worst option stay last, when inputs vary by 5%?
2. How does the ranking degrade as the uncertainty grows to 50%, under two aggregation rules?
3. When six options are statistically identical, does each one take each rank equally often?

All decision data are **synthetic**. The options and their values do not describe real technologies.

**Outcome:** every scientific limit fixed in the issue was met. The 1-slot versus 2-slot comparison was **not measured**, and the one-CPU limit was not enforced. The run also exposed a **column-labelling error in ProMCDA 1.0.8**: 9 of 13 result columns carry the wrong method name in one mode (section 6).

![Rank probabilities at low and high uncertainty](assets/fig_rank_acceptability.png)

## 2. Provenance and credits

Flaminia Catalli and Matteo Spada, “ProMCDA: A Python package for Probabilistic Multi-Criteria Decision Analysis,” *Journal of Open Source Software* 10(105), 6190 (2025), [doi:10.21105/joss.06190](https://doi.org/10.21105/joss.06190). Code: [ProMCDA](https://github.com/wetransform-os/ProMCDA), version 1.0.8 from PyPI.

This is a **method adaptation**, not a reproduction of a published table or figure. The decision matrix, the sweep, the null and the criteria come from the source issue and this workflow. ProMCDA does the sampling, normalization and aggregation. It saves mean scores and their ranks, so the per-draw ranks, rank probabilities and entropy are computed by this workflow.

Licenses: ProMCDA is EPL-2.0. The synthetic inputs, results and figures generated here are released under CC0-1.0 / CC-BY-4.0 compatible terms, as declared in the issue.

Issue: [UFFeScience/akoflow-community-explorer#1350](https://github.com/UFFeScience/akoflow-community-explorer/issues/1350).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare` | none | Writes the decision matrices, weights, uncertainty levels and settings. |
| `baseline-ranks` | `prepare` | Draws 2,000 matrices at σ = 0.05, scores them with all 13 supported combinations, checks the column labels and repeats the two main settings. |
| `uncertainty-sweep` | `prepare` | Repeats the two main settings at σ = 0.05, 0.15, 0.30 and 0.50. |
| `symmetric-null` | `prepare` | Scores six identically distributed options. |
| `aggregate` | the three branches | Evaluates the criteria and writes the validation report. |
| `render` | all upstream results | Draws the figures and re-emits the result tables in one archive. |

`baseline-ranks`, `uncertainty-sweep` and `symmetric-null` are independent branches. Each activity declares a limit of one CPU and 960 MiB; the CPU limit was not enforced in this run (section 6).

![DAG and measured timeline](assets/dag-and-slot-timeline.png)

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/774112f5-ede3-4653-91c1-163408674a25/versions/1`. The image is rebuilt from the embedded recipe: `python:3.11-slim-bookworm` pinned by digest, with every Python package pinned in [`requirements.txt`](source/requirements.txt).

ProMCDA's `setup.py` lists only the top-level package and leaves out its subpackages. The recipe therefore downloads the source archive, verifies its SHA-256 (`dec1ae0d…905e5750`) and puts the source tree on `PYTHONPATH`; see [`fetch_promcda.py`](source/fetch_promcda.py). The package code is not modified. `kaleido` is not installed, so ProMCDA's own plot export is not available in this image.

From a checkout with the AkôFlow daemon API available, run [`register-build.sh`](register-build.sh), then [`run.sh`](run.sh), which registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, at least 1 logical CPU (4 were used here), 960 MiB of memory, and network access for the image build only.

## 5. Inputs and outputs

Synthetic mean values, stored with all settings in [`decision_inputs.json`](inputs-synthetic/decision_inputs.json). Units are arbitrary.

| Option | Efficiency (+) | Reliability (+) | Acceptance (+) | Cost (-) | Emissions (-) |
| --- | --- | --- | --- | --- | --- |
| A1, best on every criterion | 90 | 85 | 80 | 40 | 30 |
| A2 | 75 | 60 | 70 | 70 | 45 |
| A3 | 65 | 75 | 55 | 55 | 70 |
| A4 | 70 | 65 | 60 | 60 | 60 |
| A5 | 55 | 70 | 65 | 75 | 50 |
| A6, worst on every criterion | 40 | 40 | 35 | 95 | 90 |
| Null, all six options | 65 | 65 | 60 | 65 | 60 |
| **Weight** | 0.25 | 0.20 | 0.15 | 0.25 | 0.15 |

Each value is drawn from a normal distribution with standard deviation σ times its mean. The null uses σ = 0.15. Each condition has 2,000 draws with seed 42.

Outputs: [`results/`](results/) holds [`branch_a_baseline_ranks.csv`](results/branch_a_baseline_ranks.csv), [`branch_b_uncertainty_sweep.csv`](results/branch_b_uncertainty_sweep.csv), [`branch_c_null_ranks.csv`](results/branch_c_null_ranks.csv), [`deterministic_scores.csv`](results/deterministic_scores.csv), [`all_methods_label_check.csv`](results/all_methods_label_check.csv), [`summary_metrics.csv`](results/summary_metrics.csv) and [`validation_report.json`](results/validation_report.json). Resource tables: [`activity-metrics.csv`](results/activity-metrics.csv), [`cpu-memory-series.csv`](results/cpu-memory-series.csv) and [`activity-timeline.csv`](results/activity-timeline.csv). Figures are in [`assets/`](assets/) and `outputs/`.

![Rank-1 probability and entropy against uncertainty](assets/fig_uncertainty_sensitivity.png)
![Rank probabilities for six identical options](assets/fig_symmetric_null_matrix.png)

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-promcda-one-slot-v1`: 6 of 6 activities completed, makespan 280.5 s on one slot. **Two or more slots were not measured**, so no speedup is claimed.

| Criterion | Limit | Weighted sum | Geometric mean | Result |
| --- | --- | --- | --- | --- |
| Best option: P(rank 1), σ = 0.05 | at least 0.85 | 1.000 | 1.000 | **Pass** |
| Worst option: P(rank 6), σ = 0.05 | at least 0.85 | 1.000 | 1.000 | **Pass** |
| Rank probabilities sum to 1, all tables | within 1e-6 | within 2.2e-16 | within 2.2e-16 | **Pass** |
| Best option: P(rank 1) at σ = 0.05, 0.15, 0.30, 0.50 | no rise above 0.02 | 1.000, 0.996, 0.838, 0.612 | 1.000, 0.991, 0.797, 0.575 | **Pass** |
| Mean rank entropy, σ = 0.05 to 0.50 | higher at 0.50 | 0.84 to 2.10 bits | 0.80 to 2.14 bits | **Pass** |
| Null: P(rank 1) of every option | 0.1267 to 0.2067 | 0.1535 to 0.1755 | 0.1545 to 0.1725 | **Pass** |
| Outputs present and finite | all | all | all | **Pass** |
| Same tables with 1 and 2 slots | identical | not measured | not measured | **Not measured** |

Both settings use min-max normalization. Repeating them inside the run gave identical scores. All scientific tables also match an earlier container test byte for byte.

What the numbers show:

- **The middle of the ranking is uncertain even at σ = 0.05.** A2 scores second at the mean values, yet takes rank 2 in only 62% of draws with the weighted sum and 55% with the geometric mean.
- **The aggregation rule changes the order.** At the mean values, A3 and A4 are third and fourth with the weighted sum (0.5790 and 0.5785, almost equal) and swap places with the geometric mean. Ranking by the mean score over the draws, which is what ProMCDA reports, puts A4 third under both rules.
- **A dominant option is not safe at high uncertainty.** At σ = 0.50, A1 loses first place in 39% to 43% of draws.
- **Method names are wrong in ProMCDA's combined mode.** With uncertain indicators and all methods requested at once, the score columns are produced in one order and named in another. For example, the column named `ws-minmax_01` holds the `standardized` scores. Nine of 13 columns are affected; see [`all_methods_label_check.csv`](results/all_methods_label_check.csv). The check compares the first draw. In the source, this mode corresponds to `sensitivity_on: yes` with `on_indicators: yes`. Requesting one aggregation method at a time gives correct names, and this workflow does that, so its results are not affected.

Resources: **the declared limit of one CPU was not enforced in this run.** ProMCDA starts one process per host CPU (4 here), and `baseline-ranks` averaged 3.48 cores, `uncertainty-sweep` 3.26 and `symmetric-null` 1.97, estimated from 9, 8 and 3 Docker samples. The run therefore used one AkôFlow slot but not one CPU. In an earlier container test with a real one-CPU limit, the same three stages took 295 s, 234 s and 60 s, against 92 s, 82 s and 22 s here. The highest observed memory was 527.4 MiB, in `baseline-ranks`. The other activities have one sample each, too few to estimate CPU use, so their 0.000 values do not mean that no CPU was used. Missing memory readings are marked `not collected`.

## 7. Limitations and reuse

- One synthetic matrix with one best and one worst option by design, so passing the baseline limits is expected. The numbers do not apply to real decisions.
- The seed is hard-coded in ProMCDA, so all σ levels share the same random numbers and the results come from one seed. With 2,000 draws, the standard error of a probability near 1/6 is about 0.008.
- Weights are fixed and criteria are drawn independently. Uncertain weights and correlated criteria were not tested.
- Normal draws can be negative at high σ. ProMCDA then rescales that criterion to 0 to 1 across all draws. This does not change min-max results, but it could change results with `target` normalization.
- The issue asked for one thread per slot. ProMCDA 1.0.8 ignores its own `num_cores` setting and uses every CPU it sees, so run times depend on the host.
- One run on one slot; no 2-slot run or repeated timing.
- To reuse, edit the settings at the top of [`source/study.py`](source/study.py) and bump the workflow version.
