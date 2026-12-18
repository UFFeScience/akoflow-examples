# Calzone: calibration metrics, subgroup audit and prevalence shift for probabilistic classifiers (JOSS 2025)

Hub version: `akoflow://hub/publications/40edcf10-3bee-4d28-bc6d-72c3ac6df601/versions/1` · Public page: [hub.akoflow.com](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1407-calzone-calibration-audit?version=1)

## 1. Overview

A classifier is *calibrated* when its predicted probabilities match observed frequencies: among cases scored 0.8, about 80% should be positive. `calzone` (Fan et al., JOSS 2025, U.S. FDA) collects the standard calibration tools in one package: reliability diagrams, Expected and Maximum Calibration Error (ECE/MCE, equal-width and equal-count bins), Hosmer-Lemeshow, Spiegelhalter's Z test, Cox calibration slope/intercept, Loess ICI, bootstrap confidence intervals, subgroup analysis and prevalence adjustment. This workflow runs those tools on the example data bundled with calzone and checks that they separate a well-calibrated model from a miscalibrated one.

![Reliability diagrams](assets/reliability_comparison.png)

After one shared preparation step, four **independent parallel branches** run on the same inputs:

| Branch | What it does |
|---|---|
| `branch-well` | all metrics + 500 bootstrap resamples on `simulated_welldata.csv` |
| `branch-mis` | same on `simulated_misdata.csv` |
| `branch-subgroup` | per-subgroup metrics on `simulated_data_subgroup.csv` |
| `branch-prevalence-tests` | prevalence-adjustment sweep, synthetic 3-class check and upstream `pytest` |

**Key result:** all 12 pre-declared criteria pass. ECE-H is 0.012 for the well-calibrated data and 0.081 for the miscalibrated data (95% CI lower bound 0.073, far above 0.012); the well-calibrated model has Cox slope 0.994 and Spiegelhalter p = 0.71, while the miscalibrated one gives p < 1e-15. The subgroup audit finds subgroup B poorly calibrated (Cox slope 0.51) while A is fine (0.99).

## 2. Provenance and credits

- **Paper and code:** Kwok Lung Fan, Gene Pennello, Qi Liu, Nicholas Petrick, Ravi K. Samala, Frank W. Samuelson, Yee Lam Elim Thompson, Qian Cao (U.S. Food and Drug Administration). *Calzone: A Python package for measuring calibration of probabilistic models for classification.* Journal of Open Source Software (2025). Code [DIDSR/calzone](https://github.com/DIDSR/calzone) at commit `861d48e7192c536c0ec14b724ae4a45135016025`, MIT license, downloaded during the image build.
- **Data (bundled, simulated by the authors, MIT):** `example_data/simulated_welldata.csv` (N = 5000, prevalence 0.496), `simulated_misdata.csv` (N = 5000), `simulated_data_subgroup.csv` (N = 10000, subgroups A and B). SHA-256 in [`results/manifest.json`](results/manifest.json).
- **Data (synthetic):** a 3-class set (N = 2000) generated in the workflow with `numpy.random.default_rng(42)`: labels drawn from softmax probabilities (calibrated by construction) and an overconfident copy (temperature 1/2.5). Labelled **synthetic**; CC0.
- **Workflow implementation:** UFFeScience contributors, for [Community Explorer issue #1407](https://github.com/UFFeScience/akoflow-community-explorer/issues/1407). Branch split and acceptance criteria are AkôFlow choices.

**Deviations:** CPU only; 500 bootstrap resamples (seed 42) instead of larger counts; the GUI and documentation folders of calzone are not installed; NumPy 2.1 is required because calzone at this commit uses `np.trapezoid`.

## 3. Workflow

Seven activities, each in its own container from one image built by the AkôFlow daemon from [`source/Dockerfile`](source/Dockerfile) (`source.type: build`, base `python:3.11-slim` pinned by digest, packages pinned in [`source/requirements.txt`](source/requirements.txt)). All steps are in [`source/study.py`](source/study.py).

1. `prepare`: copies the bundled CSVs, hashes them and writes the synthetic 3-class sets.
2. `branch-well`, `branch-mis`, `branch-subgroup`, `branch-prevalence-tests` (parallel, each depends only on `prepare`).
3. `aggregate`: joins the branch outputs and draws the figures.
4. `validate`: evaluates criteria C1 to C3, checks determinism and writes `results-bundle.tar.gz`.

Each activity is limited to 1 CPU, with BLAS/OpenMP threads set to 1.

## 4. Run and import

[`register-build.sh`](register-build.sh) registers the build context; [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Needs Docker and internet during the image build (PyPI, GitHub); none while running. Expect about 7 minutes on 1 slot after the image is built.

## 5. Inputs and outputs

- Inputs: calzone `example_data` and the synthetic 3-class sets, listed in [`results/manifest.json`](results/manifest.json).
- [`results/calibration_summary.csv`](results/calibration_summary.csv): point estimate and bootstrap 95% CI of every metric for both regimes.
- [`results/subgroup_metrics.csv`](results/subgroup_metrics.csv), [`results/prevalence_tests.json`](results/prevalence_tests.json), [`results/well.json`](results/well.json), [`results/mis.json`](results/mis.json), [`results/pytest.log`](results/pytest.log).
- [`results/validation_report.json`](results/validation_report.json) and [`results/metrics_summary.csv`](results/metrics_summary.csv): criteria with observed values.
- Measurements: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv), and every CPU/memory sample the daemon observed in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv) (missing values written as `not collected`).
- Artifacts: [`outputs/results-bundle.tar.gz`](outputs/results-bundle.tar.gz) and the figures in [`outputs/`](outputs/); gallery copies in [`assets/`](assets/). Run evidence: [`evidence/`](evidence/).

## 6. Measured results

AkôFlow run `community-calzone-one-slot-r1`: 7 of 7 activities completed on 1 slot, makespan 433 s as reported by the daemon.

| Activity | Runtime (s) | Samples | Peak observed memory (MiB) |
|---|---:|---:|---:|
| prepare | 1.6 | not collected | not collected |
| branch-well | 79.8 | 8 | 117.7 |
| branch-mis | 70.6 | 7 | 117.6 |
| branch-subgroup | 8.7 | 1 | 43.9 |
| branch-prevalence-tests | 162.2 | 15 | 118.2 |
| aggregate | 4.0 | 1 | 36.4 |
| validate | 1.3 | 1 | not collected |

Short activities finished before the daemon took a sample; those values are `not collected`, not zero.

Acceptance criteria (declared on the issue before the run):

| Criterion | Threshold | Observed | Result |
|---|---|---|---|
| C1a ECE well < ECE mis | both binnings | ECE-H 0.012 vs 0.081; ECE-C 0.009 vs 0.080 | pass |
| C1b MCE well < MCE mis | both binnings | MCE-H 0.048 vs 0.168; MCE-C 0.023 vs 0.158 | pass |
| C1c well Cox slope | [0.85, 1.15] | 0.994 | pass |
| C1d well Cox intercept | [-0.15, 0.15] | -0.045 | pass |
| C1e well Spiegelhalter p | > 0.05 | 0.707 | pass |
| C1f mis Spiegelhalter p | < 0.01 | 0.0 (below float precision) | pass |
| C1g mis ECE-H CI lower bound > well ECE-H | yes | 0.073 > 0.012 | pass |
| C2a subgroup metrics finite, ECE/MCE in [0,1] | 3 groups | 3/3 | pass |
| C2b prevalence-adjusted probabilities in [0,1] | 4 grid points | all finite, in [0,1] | pass |
| C2c mean adjusted probability monotone, ECE-H grows away from sample prevalence | yes | 0.749 → 0.633 → 0.500 → 0.367; ECE-H 0.253, 0.137, 0.011, 0.129 | pass |
| C3a upstream unit tests | exit 0 | 11 passed | pass |
| C3b determinism | ≤ 1e-10 | 0.0 | pass |
| C4 2-slot speedup | — | not measured | not evaluated |

![Bootstrap confidence intervals](assets/metric_ci_forest.png)

What this shows:

- **Clear separation.** Every metric ranks the miscalibrated model worse, and the bootstrap intervals do not overlap for ECE-H.
- **Subgroups hide problems.** Pooled data (Cox slope 0.67) looks moderately off, but the audit shows the issue is entirely in subgroup B (slope 0.51, ECE-H 0.077) while A is well calibrated (slope 0.99, ECE-H 0.012).
- **Prevalence matters.** Assuming the wrong source prevalence shifts the adjusted probabilities and raises ECE-H from 0.011 (at the sample prevalence 0.50) to 0.25 (at 0.10).
- **Scaling not measured.** Only the 1-slot reference run was made; 2+ slots were not measured, so C4 is not evaluated.

## 7. Images and walkthrough

Reliability diagrams for both regimes (top of this page) and bootstrap intervals (section 6). Subgroup calibration:

![Subgroup calibration](assets/subgroup_calibration.png)

ECE-H and mean adjusted probability across assumed source prevalence:

![Prevalence shift](assets/prevalence_shift_curve.png)

Workflow DAG and the measured 1-slot timeline:

![DAG and slot timeline](assets/dag-and-slot-timeline.png)
