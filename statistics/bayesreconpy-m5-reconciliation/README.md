# BayesReconPy probabilistic hierarchical reconciliation on M5 store CA_1

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1396-bayesreconpy-m5-reconciliation?version=1) · `akoflow://hub/publications/21f9e54c-9c09-48c5-ad02-4a25be8d6f32/versions/1`

## 1. Overview

Retail forecasts are made at many levels at once: the whole store, each category, each department and each of thousands of items. Forecasts made separately for each level do not add up (they are *incoherent*). **Forecast reconciliation** adjusts them so that item forecasts sum exactly to department, category and store forecasts, ideally while also making them more accurate.

This workflow benchmarks the probabilistic reconciliation methods of **BayesReconPy** on the real **M5 competition store `CA_1`** (one-step-ahead, `h = 1`): 11 upper series (store, 3 categories, 7 departments) with Gaussian base forecasts and **3,049 item-level series** with discrete count forecasts (PMFs). It compares five forecasts:

- **base**: the incoherent ADAM base forecasts as distributed with the package;
- **bottom-up**: item PMFs sampled independently and summed;
- **TD-cond**: top-down conditioning (`reconc_td_cond`, 10,000 samples);
- **Mix-cond**: mixed conditioning by importance sampling (`reconc_mix_cond`, 10,000 samples);
- **Gaussian**: closed-form Gaussian reconciliation (`reconc_gaussian`), with each item PMF replaced by its mean and variance.

For each one it measures hierarchical coherence, CRPS (a score for whole predictive distributions, lower is better), RMSE/MAE of the mean forecast against the observed sales, and wall-clock runtime. All data are **real**; no synthetic data is used.

## 2. Provenance and credits

Anubhab Biswas, Lorenzo Nespoli, Dario Azzimonti, Lorenzo Zambon, Nicolò Rubattu and Giorgio Corani (2025). “BayesReconPy: A Python package for forecast reconciliation.” *Journal of Open Source Software* 10(111), 8336. DOI [10.21105/joss.08336](https://doi.org/10.21105/joss.08336). SUPSI, Lugano, Switzerland. The M5 CA_1 benchmark follows Zambon et al., “Probabilistic reconciliation of mixed-type hierarchical time series,” UAI 2024.

Code: [supsi-dacd-isaac/BayesReconPy](https://github.com/supsi-dacd-isaac/BayesReconPy) at commit `4dc89792c8ef5c230ff7905c16974dcad98a6149`; the workflow installs `bayesreconpy==0.5.2` from PyPI. License: the repository `LICENSE.md` states **LGPL-3.0**, while `pyproject.toml`/PyPI state MIT; this workflow follows the stricter LGPL-3.0 terms (unmodified library, used as a dependency, with attribution).

Data: `data/M5_CA1_basefc.pkl` from the same commit (76,377,329 bytes, SHA-256 `b9ee320c531e1efadf46facac7a3dc5aa7dee547116f132cb5bfe19e372b3975`), base forecasts originally distributed with the CRAN package `bayesRecon`. The file is downloaded and hash-checked during the image build and is **not re-hosted** here.

Adaptations, all declared:

- The `bayesreconpy` 0.5.2 wheel's top-level import path fails (`ImportError: estimate_cov_matrix`), so the workflow imports the package's own legacy modules (`bayesreconpy.reconc_td_cond`, `reconc_mix_cond`, `reconc_gaussian`, `shrink_cov`).
- The upper covariance is the Schäfer–Strimmer shrinkage estimate from the 1,941 in-sample residuals, as in the package example.
- Item PMFs sum to 1 within 3e-16; they are renormalised because `reconc_mix_cond` rejects them otherwise. One item PMF is stored as a scalar and is read as a one-point PMF.
- BUIS (`reconc_buis`) was not run; `Mix-cond` is the importance-sampling method of this benchmark.

Issue: [UFFeScience/akoflow-community-explorer#1396](https://github.com/UFFeScience/akoflow-community-explorer/issues/1396).

## 3. Workflow

Seven activities; the four method branches are independent:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `fetch-validate` | none | Checks the SHA-256 of the pickle baked into the image, the shape of `A` (11 × 3,049) and the PMFs, and measures the base incoherence. |
| `baseline-bu` | `fetch-validate` | Scores the base forecasts (Gaussian CRPS for upper series, PMF CRPS for items) and the bottom-up forecast (10,000 samples, seed 42). |
| `td-cond` | `fetch-validate` | `reconc_td_cond`, 10,000 samples, seed 42, run twice to check determinism. |
| `mix-cond` | `fetch-validate` | `reconc_mix_cond`, 10,000 samples, seed 42, on the full hierarchy. |
| `gaussian` | `fetch-validate` | `reconc_gaussian` on the joint mean and covariance (3,060 × 3,060). |
| `aggregate-validate` | all above | Builds `metrics_summary.csv`, `upper_level_metrics.csv` and `validation_report.json`. |
| `render` | `aggregate-validate` | Draws the figures and bundles all results. |

Each activity runs with one CPU and a 960 MiB limit, single-threaded (`OMP_NUM_THREADS=1`, `JAX_PLATFORMS=cpu`), without Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/21f9e54c-9c09-48c5-ad02-4a25be8d6f32/versions/1`. The image is rebuilt from the embedded recipe: digest-pinned `python:3.12-slim-bookworm`, `bayesreconpy==0.5.2` and every dependency pinned in [`source/requirements.txt`](source/requirements.txt) (CPU `jax`/`jaxlib` 0.12.1, NumPy 2.5.5, SciPy 1.18.1, matplotlib 3.11.2); [`source/fetch_data.py`](source/fetch_data.py) downloads and verifies the data.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, internet access during the image build, 1 to 4 logical CPUs and about 1 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Inputs: aggregation matrix `A` (11 × 3,049); for each upper series the base mean, standard deviation, observed value and 1,941 in-sample residuals; for each item a PMF over counts 0 … up to 10,631 and the observed value.

Outputs: [`results/`](results/) holds `metrics_summary.csv` (one row per method), `upper_level_metrics.csv` (mean, 90 % interval and CRPS for each upper series and method), `metrics_<method>.json`, `dataset_manifest.json`, `validation_report.json` and the execution tables. Figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-bayesrecon-one-slot-r2` with 7 of 7 activities completed and a makespan of 246 s on one slot. This is the published reference run. An earlier submission (`community-bayesrecon-one-slot-v1`) failed before any activity ran because the daemon's queue lease expired while the image was first being built; it is an operational failure, not a scientific one.

Accuracy and coherence ([`results/metrics_summary.csv`](results/metrics_summary.csv)); lower is better except where noted:

| Method | Coherence ‖A·E[b] − E[u]‖∞ | Mean CRPS, 11 upper | Mean CRPS, 3,049 items | RMSE upper | MAE upper | RMSE items | Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base (incoherent) | 241.7 | **105.98** | 0.6766 | 248.6 | **166.0** | 1.925 | n/a |
| bottom-up | 1.8e-12 | 178.25 | 0.6763 | 355.8 | 233.6 | 1.929 | 1.8 |
| TD-cond | 2.3e-12 | 106.07 | **0.6682** | **246.9** | **166.0** | **1.779** | 49.9 |
| Mix-cond | 2.7e-12 | 167.70 | 0.6751 | 305.1 | 201.4 | 1.881 | 4.1 |
| Gaussian | 0.0 | 163.90 | 0.8432 | 312.7 | 208.2 | 2.015 | 0.7 |

Runtime is the reconciliation call only, on one CPU. TD-cond kept 9,964 of 10,000 samples (99.6 %); Mix-cond's effective sample size was 2,876 of 10,000.

Criteria fixed before execution ([`results/validation_report.json`](results/validation_report.json)):

| Criterion | Result | Observed |
| --- | --- | --- |
| C1: reconciled coherence ≤ 1e-6, base > 1e-3 | **passed** | ≤ 2.7e-12 for all four methods; base 241.7 (store `CA_1`) |
| C2: TD-cond mean CRPS strictly below base | **not met** | 106.07 vs 105.98 on the 11 upper series (+0.09 %) |
| C2: TD-cond upper RMSE ≤ base, items non-negative | **passed** | 246.9 ≤ 248.6; minimum sampled item value 0 |
| C3: TD-cond repeated with seed 42 within 1e-9 | **passed** | maximum difference 0.0 |
| C4: 7 activities complete on 1 slot | **passed** | 7 of 7, 246 s |
| C4: 2-slot speedup ≥ 1.25× | **not measured** | only the 1-slot reference run was executed |
| C5: artifacts present and NaN-free | **passed** | all tables and figures present, no NaN |

Observations:

- **Reconciliation removes a large incoherence.** The base item forecasts sum to 242 units more than the store forecast; every reconciled method closes that gap to floating-point zero.
- **TD-cond is the best reconciled method** and matches the base forecasts on the upper levels (CRPS +0.09 %, RMSE −0.7 %) while improving the 3,049 item forecasts (CRPS −1.2 %, RMSE −7.6 %). The pre-declared strict CRPS improvement on the upper series is therefore **not met** by a small margin; we report it unchanged. TD-cond keeps the upper distributions almost as the base model gives them, which is its design.
- **Bottom-up, Mix-cond and Gaussian over-forecast** the upper levels on this day (see figure 1): upper CRPS 55–68 % worse than base. Summing 3,049 item forecasts that are each slightly high produces a large bias at store level.
- **The Gaussian approximation is not suitable for count data here:** it gives 11 items a negative mean (down to −18.2 units) and the worst item CRPS.
- This is one store and one forecast day (`h = 1`), as in the package example; the ranking may differ on other days. The upstream paper averages over many origins.

Resources: on one slot the activities ran one after another; TD-cond took 111 s (two reconciliation calls of about 50 s each, for the determinism check), Mix-cond 17 s, the others 2–12 s each. CPU and memory are sampled about every 10 s by Docker, so most short activities have only one or two samples and their CPU estimate of 0 means too few samples, not zero work; `aggregate-validate` has no memory sample (not collected). The highest sampled memory was 732 MiB (Mix-cond) and 423 MiB (TD-cond); a local test with the same 960 MiB limit measured a TD-cond peak of 652 MiB. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope and limitations: one store, one day, one seed, one run. 2-slot or larger runs were **not measured**, so no parallel speedup is reported. BUIS was not run. The library's main import path is broken in 0.5.2 (see section 2).

## 7. Images and walkthrough

![Upper-level forecasts relative to observed sales](assets/fig1_upper_forecasts_vs_actual.png)

Mean and 90 % interval of each method for the store, the 3 categories and the 7 departments, divided by the observed sales (dashed line = actual). TD-cond (red) stays close to the base forecasts (grey); bottom-up, Mix-cond and Gaussian are shifted upwards with narrower intervals.

![CRPS and RMSE by method](assets/fig2_crps_rmse_comparison.png)

Mean CRPS for the upper series and for the 3,049 items, and RMSE of the upper means. TD-cond is best or tied on all three; the Gaussian method is worst on items.

![Coherence and runtime](assets/fig3_coherence_and_runtime.png)

Left: incoherence on a log scale (dashed line = 1e-6 criterion); only the base forecasts are incoherent. Right: reconciliation runtime on one CPU.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG with four independent reconciliation branches, and the measured 1-slot timeline. All figures come from the measured run; none is illustrative.
