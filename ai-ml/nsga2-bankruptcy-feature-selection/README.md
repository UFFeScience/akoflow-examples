# NSGA-II multi-objective feature selection for corporate bankruptcy prediction

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1390-nsga2-bankruptcy-feature-selection?version=1) · `akoflow://hub/publications/56a70ec7-d793-4311-b37e-01b2613bf949/versions/1`

## 1. Overview

Bankruptcy models on accounting data use many financial ratios, and most of them are redundant. A **wrapper feature selector** tries feature subsets, trains a model on each and keeps the subsets that predict well. This workflow uses **NSGA-II**, a multi-objective genetic algorithm, to search for subsets that are both **accurate** (high Gini, where Gini = 2 × ROC-AUC − 1) and **small** (few features, so a person can read the model). It then compares the NSGA-II subset with three single-objective selectors and with all features:

- Selectors: **NSGA-II** (pymoo), **Boruta**, **L1-Lasso** and **RFE** (11 features), plus the **All-Features** baseline.
- Judges: **LightGBM**, **Random Forest**, **Logistic Regression** and **MLP**, each trained on every subset (20 evaluations on a held-out 20% test split).
- For the best NSGA-II model: SHAP explanations, a precision-recall curve, a threshold sweep from 0.1 to 0.9 and the confusion matrix at the best-F1 threshold.

Data: the **real, public** Taiwanese Company Bankruptcy Prediction dataset (6,819 companies, 95 ratios, 3.23% bankrupt). No synthetic data is used. The page shows the Pareto front, the selector comparison, SHAP plots, the operating curve and the measured 1-slot timeline; all result tables are downloadable CSV files.

## 2. Provenance and credits

Ederlei Rodrigo dos Reis, Alessandra Aparecida Paulino and Marcelo Keese Albertini, “A Multi-objective Evolutionary Wrapper to Balance Predictive Power and Cognitive Load in Financial Domains,” *XXXVI Brazilian Conference on Intelligent Systems (BRACIS 2026)*, LNCS, pp. 143–158, SBC / Springer. DOI [10.1007/978-3-032-39892-5_10](https://doi.org/10.1007/978-3-032-39892-5_10). Code: [e-reis/bracis2026](https://github.com/e-reis/bracis2026) at commit `07069b9dd816d99fb95f8d655c496d5b72e618a9`.

Dataset: Deron Liang, Chia-Chi Lu, Chih-Fong Tsai and Guan-An Shih, “Financial ratios and corporate governance indicators in bankruptcy prediction: A comprehensive study,” *European Journal of Operational Research* 252(2), 2016; [UCI Machine Learning Repository #572](https://archive.ics.uci.edu/dataset/572/taiwanese+bankruptcy+prediction).

What was adapted: the notebook was rewritten as one standalone script ([`source/study.py`](source/study.py)) without the missing `../utils` helper and without PyTorch. The NSGA-II budget is reduced (population 24, 20 generations, 479 distinct subsets evaluated) so it fits one CPU; the subset is picked with a fixed rule (the smallest subset on the front whose validation Gini is within 0.01 of the best). RFE uses a fixed 11 features so its branch is independent. Class imbalance is handled with `class_weight='balanced'` in all learners. This is a reproduction of one paper slice, not of the full 10-dataset study.

Licenses and terms:

- Code: Apache-2.0 (e-reis/bracis2026).
- Data: UCI #572, CC BY 4.0, fetched in the image build from the pinned commit and checked by SHA-256 `67bf2e7c…fa14d8`.
- Figures and tables were produced by this workflow.

Issue: [UFFeScience/akoflow-community-explorer#1390](https://github.com/UFFeScience/akoflow-community-explorer/issues/1390).

## 3. Workflow

Seven activities; the four selector branches are independent:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare-dataset` | none | Checks the SHA-256, drops the constant `Net Income Flag`, makes a stratified 80/20 split (seed 42) and scales on train only. |
| `select-nsga2` | `prepare-dataset` | NSGA-II over feature masks, minimising (1 − validation Gini, feature count) with LightGBM; writes the Pareto front. |
| `select-boruta` | `prepare-dataset` | BorutaPy with a balanced Random Forest (max depth 5, 50 iterations). |
| `select-lasso` | `prepare-dataset` | L1 logistic regression (C = 0.1); keeps non-zero coefficients. |
| `select-rfe` | `prepare-dataset` | Recursive feature elimination to 11 features. |
| `evaluate-judges` | all of the above | Trains 4 classifiers on 5 feature sets and scores them on the test split. |
| `calibrate-and-report` | `prepare-dataset`, `select-nsga2`, `evaluate-judges` | SHAP, PR curve, threshold sweep, confusion matrix, figures, criteria check and one archive with every result (intermediate workspaces are released after use). |

Each activity runs with one CPU and a 960 MiB limit, offline, single-threaded (`OMP_NUM_THREADS=1`), without Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/56a70ec7-d793-4311-b37e-01b2613bf949/versions/1`. The image is rebuilt from the embedded recipe: digest-pinned `python:3.11-slim-bookworm`, `numpy` 1.26.4, `pandas` 2.2.3, `scikit-learn` 1.5.2, `matplotlib` 3.8.4, `lightgbm` 4.5.0, `pymoo` 0.6.1.3, `Boruta` 0.4.3, `shap` 0.46.0; the dataset is downloaded once during the build and checked by hash.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 to 4 logical CPUs and about 1 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Input: `data.csv` (11,456,101 bytes, 6,819 rows, 0 missing values, 94 active features after dropping one constant column). Split: 5,455 train / 1,364 test, bankrupt share 3.23% in both.

Outputs: [`results/`](results/) holds `data_integrity.json`, `pareto_front.csv`, `selected_*.json` (one per selector), `judge_results.csv` (20 rows), `feature_overlap.json`, `threshold_sweep.csv`, `validation_report.json` and the execution tables. `outputs/results-bundle.tar.gz` is the archive produced by the run. Figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-nsga2-one-slot-v1` with 7 of 7 activities completed and a makespan of 1,093 s. This is the published reference run.

Test-set Gini by feature set and classifier ([`results/judge_results.csv`](results/judge_results.csv)):

| Feature set | Features | LightGBM | Random Forest | Logistic Regression | MLP |
| --- | --- | --- | --- | --- | --- |
| All-Features | 94 | 0.901 | 0.900 | 0.207 | 0.309 |
| **NSGA-II** | **21** | **0.904** | 0.901 | 0.471 | 0.736 |
| Boruta | 47 | 0.876 | **0.902** | 0.586 | 0.658 |
| L1-Lasso | 53 | 0.890 | 0.871 | **0.865** | 0.606 |
| RFE | 11 | 0.853 | 0.888 | 0.167 | **0.804** |

Criteria fixed before execution ([`results/validation_report.json`](results/validation_report.json)):

| Criterion | Result | Observed |
| --- | --- | --- |
| C1: SHA-256 match, 6,819 rows, 0 missing, 94 features, minority 3.22% ± 0.15% in both splits | **passed** | all match; minority 3.23% / 3.23% |
| C2: NSGA-II subset ≤ 19 features, best Gini ≥ 0.80, ≥ 92% of best All-Features Gini | **not met** | 21 features (77.7% reduction); Gini 0.904 (LightGBM) = 100.3% of 0.901 |
| C3: 20 finite judge rows in [0, 1], 9 thresholds, best F1 > 0.30 with TP > 0 | **passed** | best F1 0.466 at threshold 0.8 (TP 17, FP 12, FN 27) |
| C4: all figures and tables present and non-empty, SHAP computed | **passed** | 6 figures; SHAP ok |
| C5: 1-slot vs 2-slot equivalence and speedup | **not measured** | only the 1-slot reference run was executed |

Observations: the NSGA-II subset keeps all of the predictive power of the full feature set (LightGBM Gini 0.904 vs 0.901, paper 0.873) with 21 of 94 features. C2 fails only on size: the fixed knee rule picked 21 features, while the same front has subsets of 19 (validation Gini 0.894), 15 (0.882) and 14 (0.861) features. With the reduced search budget the front does not reach the paper's 11 features. NSGA-II and RFE subsets share only 2 features, and Lasso and RFE share none, so the selectors find different but similarly predictive ratios. The best-F1 threshold is 0.8, not the paper's ~0.6; at 0.6 F1 is 0.427. C2 is a scientific result on one seed and one search budget, not an operational failure; the thresholds were not retuned.

Resources: on one slot the branches ran one after another. Boruta was the slowest activity (459 s), then NSGA-II (281 s) and RFE (118 s); Lasso took 30 s. CPU seconds are estimates from Docker samples taken about every 10 s; observed peak memory per activity was 90 to 181 MiB (sampled, not true peaks). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope and limitations: one dataset of the paper's ten, one seed, a reduced NSGA-II budget, one run. 2-slot or larger runs were **not measured**, so no parallel speedup or cross-schedule determinism is reported.

## 7. Images and walkthrough

![NSGA-II Pareto front](assets/pareto_frontier.png)

The NSGA-II Pareto front: validation Gini against feature count. The marked point is the selected 21-feature subset.

![Selector comparison](assets/selector_comparison.png)

Test-set Gini for the five feature sets and four classifiers. Tree models stay near 0.9 on every subset; linear and MLP judges depend strongly on which features they get.

![SHAP summary](assets/shap_summary.png)

SHAP summary for the NSGA-II LightGBM model: the ratios that move the bankruptcy score the most.

![SHAP dependence of the top feature](assets/shap_dependence_top1.png)

How the top feature's value changes its contribution to the score.

![Precision-recall curve](assets/pr_curve.png)

Precision-recall curve on the test split; with 44 bankrupt firms among 1,364, precision drops fast as recall grows.

![Confusion matrix at the best-F1 threshold](assets/confusion_matrix_optimal.png)

Confusion matrix at threshold 0.8 (best F1).

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG with four independent selector branches, and the measured timeline of the 1-slot reference run. All figures come from the measured run; none is illustrative.
