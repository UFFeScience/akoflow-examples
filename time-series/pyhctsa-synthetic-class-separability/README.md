# Highly comparative time-series features, five-class synthetic separability and shuffled-label null with pyhctsa

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1387-pyhctsa-class-separability) · `akoflow://hub/publications/5d1c0c07-1410-416c-99ca-d937d9e320fa/versions/1`

## 1. Overview

`pyhctsa` computes thousands of interpretable features from a single time series (autocorrelation, entropy, spectral, distribution, symbolic and many more), so that series from different processes can be compared in one feature space. This workflow checks whether such features separate **synthetic** series of five known classes (white noise, AR(1) with φ = 0.9, random walk, sine plus noise, logistic map at r = 3.9; 20 series per class, 500 samples each) and whether that separability disappears when class labels are shuffled. A logistic-regression classifier (added by this workflow; it is not part of pyhctsa) is scored by stratified 5-fold cross-validation.

**Main findings.** All five pre-declared checks pass: cross-validated accuracy is 0.98 with the real labels against 0.20 on average (maximum 0.31) with shuffled labels, 97.2% of the feature values are finite, and re-extracting 10 series reproduces every feature within 1e-8. **Important deviation:** I used a **2,919-feature subset** of the 6,406 default features, because the full set took 118 s per series on the 1-CPU, 960 MiB slot in a pilot (about 3 hours for 100 series). Results therefore describe the subset, not the full default set.

## 2. Provenance and credits

Joshua B. Moore and Ben D. Fulcher, “pyhctsa: A Python package for highly comparative time-series analysis,” *Journal of Open Source Software* 11(123) (2026), [doi:10.21105/joss.10581](https://doi.org/10.21105/joss.10581). Software: [DynamicsAndNeuralSystems/pyhctsa](https://github.com/DynamicsAndNeuralSystems/pyhctsa) 2.0.0 (GPL-3.0), installed as an unmodified dependency from the PyPI wheel (SHA-256 `db238f13…4c4a`, checked at build time). The licensing implications of redistributing a workflow bundle that depends on GPL-3.0 code were not resolved; this repository contains only workflow scripts and the unmodified module blocks of the package's configuration file. This is a **method adaptation**: no figure of the paper is reproduced and the paper's empirical dataset is not used.

Image: digest-pinned `python:3.11-slim-bookworm` with pyhctsa 2.0.0, scikit-learn 1.9.1, matplotlib 3.11.2 and their dependencies (full freeze in `/opt/pip-freeze.txt` in the image). Synthetic series, tables and figures: CC-BY-4.0 (the issue proposed CC0 for the series; either permits this use).

Issue: [UFFeScience/akoflow-community-explorer#1387](https://github.com/UFFeScience/akoflow-community-explorer/issues/1387).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Generates 100 series with `numpy.random.default_rng(42)` and stores the SHA-256 of the array from two generations. |
| `extract-stochastic` | `generate` | Features for white noise, AR(1) and random walk (60 series). |
| `extract-oscillatory` | `generate` | Features for sine plus noise and logistic map (40 series). |
| `extract-shuffled` | `generate` | Features for temporally shuffled copies of the AR(1) and logistic series (40 series, a structure-destroyed control), and a re-extraction of 10 series (2 per class) for the repeatability check. |
| `classify` | the three branches | Merges the 100 feature rows, runs 5-fold stratified cross-validation (standardized features, logistic regression, seed 42), 20 label shuffles, the repeatability comparison and the checks. |
| `render` | all upstream results | Draws figures and re-emits results in one archive. |

Each activity has 1 CPU, 960 MiB, one thread and no network access at run time. **Feature subset:** [`source/feature_subset.yaml`](source/feature_subset.yaml) copies, unchanged, 15 module blocks of the package's default `feature_config.yaml` (medical, extreme_events, criticality, information, entropy, distribution, scaling, symbolic, wavelet, hypothesis_tests, spectral, graph, physics, surrogates, changepoint). Left out as slow: model_fit (41 s per series in the pilot), nonlinearity (35 s), stationarity (15 s), correlation (11 s) and pre_process (8 s). Features that are not finite for some series (215 of 2,919) are listed in [`results/features-with-nonfinite-values.csv`](results/features-with-nonfinite-values.csv) and dropped only for the classifier, along with constant features (2,697 remained). Optional packages that pyhctsa may skip were not checked.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from `akoflow://hub/publications/5d1c0c07-1410-416c-99ca-d937d9e320fa/versions/1`; the image is rebuilt from [`source/Dockerfile`](source/Dockerfile), which downloads pyhctsa and dependencies from PyPI at build time (about 2 minutes on the reference host). [`run.sh`](run.sh) registers the workflow and plan and runs the preflight (`AKOFLOW_SUBMIT=1` submits). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Needs Docker, about 1 GiB of memory and about 2 GiB of disk.

## 5. Inputs and outputs

No downloads. The series are generated in `generate` (an intermediate `series.npz`, not retained; its SHA-256 and the generator parameters are in [`results/generator.json`](results/generator.json)). Outputs in [`results/`](results/): one feature table per branch (`features-*.csv`, 2,919 feature columns each), timing files, `classification-summary.csv`, `shuffled-null-accuracies.csv`, `repeatability-differing-features.csv` (empty: no differing feature) and `validation-report.json`. `outputs/results-bundle.tar.gz` is the run's archive; figures are in [`assets/`](assets/).

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-pyhctsa-one-slot-v2`: 6 of 6 activities completed, makespan 861.7 s. **Only one slot was measured; runs with 2 or more slots were not made**, so the 2-slot comparison and speedup of the issue were not evaluated.

| Check | Result |
| --- | --- |
| C1 generated array identical across two generations | **met.** SHA-256 `dc583883…a7ae` both times. |
| C2 100 rows; at least 90% of features finite | **met for the subset.** 100 rows; 97.2% of values finite; 215 of 2,919 features have a non-finite value for at least one series (listed). The criterion's 6,406 default features were not extracted. |
| C3 5-fold CV accuracy ≥ 0.90 | **met.** 0.980. |
| C4 mean accuracy under shuffled labels ≤ 0.35 | **met.** Mean 0.2035, range 0.12 to 0.31 (chance 0.20). |
| C5 re-extraction of 10 series equal within 1e-8 | **met.** No feature differs, so no feature had to be excluded as stochastic. |

Structure-destroyed control (reported, no threshold set): white noise against the original AR(1) series is separated with accuracy 1.00, white noise against the **shuffled** AR(1) series with accuracy 0.80, and the original logistic series against their shuffled copies with 1.00. So shuffling removes most but not all separability from AR(1): the shuffled series still differ from fresh white noise in some feature of the subset (for example through the sample distribution, since the AR(1) values are unchanged by shuffling); I did not investigate which. With 20 series per class these accuracies are coarse (steps of 0.025 to 0.05).

Resources: the three extraction activities took 191 to 291 s each at about 0.94 to 0.99 CPU cores (about 181 to 275 CPU seconds from 18 to 27 samples), with observed memory of 263 to 369 MiB; `classify` took 52 s at 1.0 core (146 MiB); `generate` and `render` ran 13 s and 10 s with one sample, so their CPU seconds read 0 (too short to estimate). Observed memory values are samples, not peaks. Pure extraction ran at about 4.2 to 4.6 s per series. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Limitations: one run, no 2-slot run; a 2,919-feature subset instead of the 6,406-feature default set; a deliberately easy 5-class task (passing it shows the pipeline works, not that the features are novel); one seed; the issue's open question on whether a classifier added to a feature library counts as an "AI pipeline" is left to the maintainers.

## 7. Images and walkthrough

![Feature-space embedding](assets/feature-embedding.png)

The 100 synthetic series projected on the first two principal components of the standardized features, colored by class.

![Feature heatmap](assets/feature-heatmap.png)

The 40 features with the highest ANOVA F-value, z-scored (clipped at ±3), series sorted by class.

![Accuracy against the shuffled-label null](assets/accuracy-vs-shuffled-null.png)

Left: cross-validated accuracy with real labels against the 20 shuffled-label runs (chance 0.20 and the 0.35 limit marked). Right: two-class accuracy for the structure-destroyed control.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured timeline of the single daemon run. All figures come from the measured run; the data are synthetic.
