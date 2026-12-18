# Category Encoders: leakage-free benchmark of 12 categorical encoders with a permuted-target control and a cardinality sweep (JOSS 2026)

Hub version: `akoflow://hub/publications/6261c29f-174b-4605-9b6c-6e31552f6699/versions/1` · Public page: [hub.akoflow.com](https://hub.akoflow.com/o/akoflow/issue-1413-category-encoders-leakage-benchmark?version=1)

## 1. Overview

Tabular models need categorical columns turned into numbers, and the choice of encoder changes accuracy, width of the feature matrix and the risk of leaking the target into the features. `category_encoders` (McGinnis et al., JOSS 2026) is the scikit-learn-contrib package that implements these transformers. This workflow runs **12 encoders from version 2.13.0** inside `sklearn.pipeline.Pipeline` (so supervised encoders are refitted on each training fold only) with `LogisticRegression` and `HistGradientBoostingClassifier`, under 5-fold stratified CV. All data are **synthetic**: 6,000 training rows with three categorical features (K = 5, 25 and a Zipf-distributed K = 150), two numeric covariates and a binary target drawn from known per-category log-odds (`seed=42`), plus a 1,500-row held-out split with ~5% unseen categories and 5% missing values.

![ROC-AUC vs. output dimensionality for 12 category_encoders](assets/fig1_auc_vs_dimensionality.png)

After the data-generation step, four **independent parallel branches** run:

| Branch | What it does |
|---|---|
| `unsupervised-encoders` | OneHot, Binary, Hashing (16 components), Ordinal × {LogisticRegression, HistGradientBoosting}, 5-fold CV |
| `supervised-encoders` | Target, CatBoost, WOE, LeaveOneOut, MEstimate × both models, 5-fold CV |
| `contrast-and-cardinality` | Helmert, Sum, BackwardDifference × both models, plus a K ∈ {10, 50, 150} sweep of OneHot vs. Binary vs. Target (columns and fit+transform time) |
| `leakage-and-determinism` | the 5 supervised encoders on a **permuted target** (negative control), unseen/missing robustness of all 12 encoders on the held-out split, and a dual-run bit-exact check |

**Key result:** all 8 pre-declared criteria pass. With `LogisticRegression`, the target-based encoders reach ROC-AUC 0.835–0.837, matching one-hot (0.833) with 5 columns instead of 182, and beating the ordinal baseline (0.655) by +0.18. On the permuted target every supervised encoder stays at chance (0.476–0.485), so fitting inside the Pipeline does not leak. One unplanned finding: `LeaveOneOutEncoder` + `HistGradientBoosting` collapses to AUC 0.667 with log-loss 3.77, while the same encoder with `LogisticRegression` scores 0.836.

## 2. Provenance and credits

- **Paper and code:** William D McGinnis, Chapman Siu, Andre Silva, Hanyu Huang, Jan Motl, Kaspar Paul Westenthanner, Jonathan Castaldo. *Category Encoders: a scikit-learn-contrib package of transformers for encoding categorical data.* Journal of Open Source Software 11(124), 10645 (2026), [doi:10.21105/joss.10645](https://doi.org/10.21105/joss.10645) (CC BY 4.0); archive [doi:10.5281/zenodo.22103255](https://doi.org/10.5281/zenodo.22103255). Code [scikit-learn-contrib/category_encoders](https://github.com/scikit-learn-contrib/category_encoders), BSD-3-Clause. The PyPI wheel `category_encoders-2.13.0-py3-none-any.whl` is checked against SHA-256 `9db0491e…c853d7` during the image build.
- **Data (all synthetic, CC0-1.0):** generated inside the workflow with NumPy (`seed=42`). True per-category log-odds are saved in [`results/true_effects.csv`](results/true_effects.csv); dataset hashes and counts of unseen/missing test rows are in [`results/dataset_meta.json`](results/dataset_meta.json).
- **Workflow implementation:** UFFeScience contributors, for [Community Explorer issue #1413](https://github.com/UFFeScience/akoflow-community-explorer/issues/1413). Hyperparameters, branch split, negative control and acceptance criteria are AkôFlow choices.

**Deviations:** the JOSS paper describes the library and has no benchmark table, so this is a method adaptation, not a reproduction of a published number. `GLMMEncoder` (needs `statsmodels`) is not included. `HashingEncoder` hashes all three categorical columns into 16 shared columns, so per-feature column counts do not apply to it. Missing values appear only in the held-out split; training data have none.

## 3. Workflow

Seven activities. Each runs in its own container from one image that the AkôFlow daemon builds from [`source/Dockerfile`](source/Dockerfile) (`source.type: build`). Base image `python:3.11-slim` pinned by digest; Python packages pinned in [`source/requirements.txt`](source/requirements.txt) (scikit-learn 1.6.1, pandas 3.1.2, numpy 2.4.6, matplotlib 3.11.2); the `category_encoders` wheel is installed with `--no-deps` after the hash check. All steps are in [`source/study.py`](source/study.py).

1. `generate-dataset`: writes `train.csv`, `test.csv`, the 5 stratified fold indices (`splits.json`), the permuted control target `y_perm` and the true effects.
2. `unsupervised-encoders`, `supervised-encoders`, `contrast-and-cardinality`, `leakage-and-determinism` (parallel; each depends only on step 1).
3. `aggregate-and-validate`: joins the branch tables into `benchmark_summary.csv` and evaluates the criteria (`validation_report.json`).
4. `generate-gallery`: draws the figures and writes `results-bundle.tar.gz`.

Each activity is limited to 1 CPU and 960 MiB, with BLAS/OpenMP threads set to 1. Every encoder uses `handle_unknown='value'` and `handle_missing='value'`; numeric features pass through; `LogisticRegression` is preceded by `StandardScaler`.

## 4. Run and import

[`register-build.sh`](register-build.sh) registers the build context. [`run.sh`](run.sh) registers the workflow and the plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). The image build needs Docker and internet access (PyPI); the run needs neither. Expect about 3.5 minutes on 1 slot once the image is built.

## 5. Inputs and outputs

- Inputs: [`results/train.csv`](results/train.csv), [`results/test.csv`](results/test.csv), [`results/splits.json`](results/splits.json) and [`results/true_effects.csv`](results/true_effects.csv), all generated by step 1. Nothing is downloaded at run time.
- [`results/metrics_unsupervised.csv`](results/metrics_unsupervised.csv), [`results/metrics_supervised.csv`](results/metrics_supervised.csv), [`results/metrics_contrast.csv`](results/metrics_contrast.csv): per encoder and model, mean/std ROC-AUC, log-loss, output columns (total and per categorical feature), mean fit and predict time.
- [`results/cardinality_scaling.csv`](results/cardinality_scaling.csv): columns and fit+transform time for K = 10, 50, 150.
- [`results/leakage_control.csv`](results/leakage_control.csv), [`results/unseen_missing_robustness.csv`](results/unseen_missing_robustness.csv), [`results/determinism.csv`](results/determinism.csv): the three control experiments.
- [`results/benchmark_summary.csv`](results/benchmark_summary.csv) and [`results/validation_report.json`](results/validation_report.json): one row per encoder × model, and the criteria with observed values.
- Measurements: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv), and every CPU/memory sample the daemon observed in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv).
- Artifacts: [`outputs/results-bundle.tar.gz`](outputs/results-bundle.tar.gz) and the figures in [`outputs/`](outputs/); gallery copies are in [`assets/`](assets/). Run evidence: [`evidence/`](evidence/).

## 6. Measured results

AkôFlow run `community-catenc-one-slot-r1`: 7 of 7 activities completed on 1 slot. The daemon reports a makespan of 209 s, which includes per-activity container start-up.

| Activity | Runtime (s) | Samples | CPU-seconds (estimate) | Peak observed memory (MiB) |
|---|---:|---:|---:|---:|
| generate-dataset | 10.3 | 1 | not collected | 17.0 |
| unsupervised-encoders | 27.9 | 3 | 21.5 | 143.6 |
| supervised-encoders | 21.4 | 2 | 10.8 | 108.6 |
| contrast-and-cardinality | 48.0 | 5 | 43.0 | 143.0 |
| leakage-and-determinism | 27.3 | 3 | 20.9 | 140.6 |
| aggregate-and-validate | 6.9 | 1 | not collected | 23.2 |
| generate-gallery | 9.6 | 1 | not collected | 48.1 |

Activities with a single daemon sample have no CPU interval, so their CPU estimate is marked `not collected`.

Acceptance criteria (declared on the issue before the run):

| Criterion | Threshold | Observed | Result |
|---|---|---|---|
| C1 Target + LR | AUC ≥ 0.80 and ≥ Ordinal + 0.05 | 0.8370 (Ordinal 0.6548, +0.182) | pass |
| C1 CatBoost + LR | AUC ≥ 0.80 and ≥ Ordinal + 0.05 | 0.8354 (+0.181) | pass |
| C2a supervised width on `cat_high` (K=150) | exactly 1 column | 1 for all 5 | pass |
| C2b Binary width on `cat_high` | ceil(log2(151)) = 8 | 8 | pass |
| C2c OneHot width on `cat_high` | ≥ 100 | 150 (150 categories seen) | pass |
| C3 permuted-target control | AUC in [0.46, 0.54] | 0.476 (LeaveOneOut) to 0.485 (MEstimate) | pass |
| C4 held-out unseen + missing | 0 NaN, 0 Inf, all 12 encoders | 0 NaN, 0 Inf | pass |
| C5 determinism | max_abs_diff = 0.0 | 0.0 on matrices, AUC and log-loss | pass |
| 2-slot speedup ≥ 1.25× | — | 2+ slots not measured (1-slot reference run only) | not evaluated |

Results, `LogisticRegression` / `HistGradientBoosting` 5-fold ROC-AUC and total output columns:

| Family | Encoder | AUC LR | AUC HGB | Columns |
|---|---|---:|---:|---:|
| unsupervised | OneHot | 0.833 | 0.814 | 182 |
| unsupervised | Binary | 0.740 | 0.801 | 18 |
| unsupervised | Hashing | 0.760 | 0.749 | 18 |
| unsupervised | Ordinal | 0.655 | 0.808 | 5 |
| supervised | Target | 0.837 | 0.819 | 5 |
| supervised | CatBoost | 0.835 | 0.820 | 5 |
| supervised | WOE | 0.837 | 0.821 | 5 |
| supervised | LeaveOneOut | 0.836 | **0.667** | 5 |
| supervised | MEstimate | 0.836 | 0.821 | 5 |
| contrast | Helmert | 0.833 | 0.815 | 179 |
| contrast | Sum | 0.833 | 0.814 | 179 |
| contrast | BackwardDifference | 0.836 | 0.808 | 179 |

What this shows:

- **Target-based encoders give one-hot accuracy at a fraction of the width.** With a linear model they match or slightly beat one-hot and the contrast codings (0.833–0.836) using 5 columns instead of 179–182. Binary and Hashing compress the width but lose 0.07–0.09 AUC with a linear model.
- **Ordinal codes only work with trees.** The arbitrary integer order is meaningless to `LogisticRegression` (0.655) but the gradient-boosted trees split it freely (0.808).
- **No leakage inside the Pipeline.** On the permuted target every supervised encoder scores at chance, inside the pre-declared band (Figure 3).
- **LeaveOneOut + trees overfits.** During training, LeaveOneOut encodes each row without its own label, which makes the training feature noisy and slightly anti-correlated with the target; the trees learn that pattern and it does not hold at prediction time. AUC drops to 0.667 and log-loss rises to 3.77. With a linear model the effect is negligible (0.836).
- **Width scales as expected.** At K = 10, 50, 150, OneHot gives 10, 50, 150 columns, Binary 4, 6, 8 and Target 1, 1, 1 (Figure 2). Fit+transform times are 14–23 ms and too short to separate the encoders at n = 6,000.
- **Robust and deterministic.** All 12 encoders map unseen and missing categories to finite values, and two seeded runs give bit-identical matrices and metrics. Scientific outputs of the daemon run are byte-identical to a local pilot; only timing columns differ.
- **Scaling not measured.** Only the 1-slot reference run was made, so the 2-slot speedup criterion was not evaluated.

## 7. Images and walkthrough

ROC-AUC against output dimensionality for both models (top of this page). Colors mark the encoder family.

Cardinality sweep: output columns (log scale) and fit+transform time for OneHot, Binary and Target encoders:

![Cardinality scaling](assets/fig2_cardinality_scaling.png)

Negative control: real-target vs. permuted-target ROC-AUC for the 5 supervised encoders, with the chance band:

![Target-leakage negative control](assets/fig3_leakage_negative_control.png)

The synthetic setting: Zipf long tail of `cat_high`, and the TargetEncoder value of each category against its true log-odds (rare categories shrink toward the prior):

![Zipf long tail and target encoding](assets/fig4_zipf_and_target_encoding.png)

Workflow DAG and the measured 1-slot timeline:

![DAG and slot timeline](assets/dag-and-slot-timeline.png)
