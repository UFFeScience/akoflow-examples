# k-diagram: polar diagnostics of forecast-interval coverage, uncertainty drift and model skill (JOSS 2025)

Hub version: `akoflow://hub/publications/160a02e0-2204-4aee-9798-71c2aafb5dd6/versions/1` · Public page: [hub.akoflow.com](https://hub.akoflow.com/o/akoflow/issue-1414-kdiagram-forecast-uncertainty?version=1)

## 1. Overview

A probabilistic forecast gives a range, not only one number. A single error score such as RMSE cannot tell whether those ranges are honest: whether the 80% interval really contains the outcome 80% of the time, whether it widens sensibly with the horizon, and which model has the better trade-off between calibration and sharpness. `k-diagram` (Kouadio, JOSS 2025) draws these checks as polar diagnostics. This workflow runs **k-diagram 1.4.3** on CPU on three inputs: a **synthetic** 500-step series with a known Gaussian predictive distribution (`seed=42`), the package's synthetic multi-horizon generator (`make_uncertainty_data`, 2023–2027), and the **bundled `min_zhongshan.csv` land-subsidence sample** (898 locations, quantile forecasts for 2022–2026).

![Calibrated vs overconfident quantile forecasts (synthetic)](assets/forecast_intervals_overview.png)

After an input-preparation step, four **independent parallel branches** run:

| Branch | What it does |
|---|---|
| `coverage-calibration` | 80% coverage, mean width, pinball loss and PIT of a calibrated vs an overconfident model (interval scaled to 0.15×); `plot_coverage_diagnostic`, `plot_calibration_sharpness`, `plot_pit_histogram` |
| `uncertainty-drift` | mean 80% width per horizon (synthetic 2023–2027, Zhongshan 2022–2026), quantile crossings, Zhongshan coverage of observed 2022/2023 subsidence; `plot_uncertainty_drift`, `plot_horizon_metrics` |
| `model-comparison` | CRPS, RMSE, Pearson r and std ratio of a reference, a noisy and a biased model; `plot_crps_comparison`, `plot_taylor_diagram`, `plot_model_comparison` |
| `negative-control-determinism` | interval-shrinking sweep (1.0× to 0.05×) and a bit-exact recomputation from regenerated inputs |

**Key result:** 5 of the 6 evaluated criteria pass. The calibrated model covers 80.6% of outcomes with its 80% interval, synthetic interval width doubles from 2023 to 2027 (ratio 2.00, monotonic), the reference model beats the noisy one on CRPS (0.763 vs 1.465) and RMSE (1.24 vs 2.39), and reruns are bit-identical. The negative control is clearly detected by coverage (15.6%), but its mean pinball loss rises only **1.20×**, short of the pre-declared 1.5×: averaged over nine quantile levels, pinball loss is a weak alarm for overconfidence. The bundled Zhongshan sample has crossed quantiles (q0.1 > q0.9) at 5.8–8.8% of locations and its 80% intervals cover only 48% (2022) and 57% (2023) of observed subsidence.

## 2. Provenance and credits

- **Paper and code:** Kouao Laurent Kouadio. *k-diagram: Rethinking Forecasting Uncertainty via Polar-based Visualization.* Journal of Open Source Software 10(116), 8661 (2025), [doi:10.21105/joss.08661](https://doi.org/10.21105/joss.08661) (CC BY 4.0); archive [doi:10.5281/zenodo.17855722](https://doi.org/10.5281/zenodo.17855722). Code [earthai-tech/k-diagram](https://github.com/earthai-tech/k-diagram), Apache-2.0. The PyPI wheel `k_diagram-1.4.3-py3-none-any.whl` is checked against SHA-256 `dbf85dec…29739f` during the image build.
- **Data:** `min_zhongshan.csv` ships inside the k-diagram wheel (Apache-2.0) and is read offline with `load_zhongshan_subsidence(download_if_missing=False)`. The synthetic series and the `make_uncertainty_data` / `make_taylor_data` outputs are **SYNTHETIC** and generated in the workflow (`seed=42`); hashes are in [`results/inputs_manifest.json`](results/inputs_manifest.json).
- **Workflow implementation:** UFFeScience contributors, for [Community Explorer issue #1414](https://github.com/UFFeScience/akoflow-community-explorer/issues/1414). Models, thresholds, branch split and criteria are AkôFlow choices.

**Deviations:** the JOSS paper describes a plotting library and has no benchmark table, so this is a method adaptation, not a reproduction of a published number. Scalar metrics (coverage, width, pinball, CRPS as twice the mean pinball over the 9 levels 0.1–0.9, PIT from the quantile grid, RMSE) are computed with NumPy; k-diagram draws the figures. `plot_horizon_metrics` expects one row per horizon, so the drift table is transposed before plotting. The k-diagram CLI is not exercised.

## 3. Workflow

Seven activities. Each runs in its own container from one image that the AkôFlow daemon builds from [`source/Dockerfile`](source/Dockerfile) (`source.type: build`). Base image `python:3.11-slim` pinned by digest; Python packages pinned in [`source/requirements.txt`](source/requirements.txt) (numpy 2.4.6, pandas 3.1.2, scipy 1.17.1, matplotlib 3.11.2, seaborn 0.13.2, scikit-learn 1.9.1); the k-diagram wheel is installed with `--no-deps` after the hash check. All steps are in [`source/study.py`](source/study.py).

1. `prepare-forecast-inputs`: writes the synthetic series (truth `mu`, `sigma`, observed `y`, a noisy point forecast), the drift and Taylor generator outputs and the Zhongshan table.
2. `coverage-calibration`, `uncertainty-drift`, `model-comparison`, `negative-control-determinism` (parallel; each depends only on step 1).
3. `aggregate-and-validate`: writes `summary_metrics.csv` and evaluates the criteria (`validation_report.json`).
4. `generate-gallery`: draws the overview figure and writes `results-bundle.tar.gz`.

Each activity is limited to 1 CPU and 960 MiB, with BLAS/OpenMP threads set to 1.

## 4. Run and import

[`register-build.sh`](register-build.sh) registers the build context. [`run.sh`](run.sh) registers the workflow and the plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). The image build needs Docker and internet access (PyPI); the run needs neither. Expect under 2 minutes on 1 slot once the image is built.

## 5. Inputs and outputs

- Inputs: [`results/synthetic_series.csv`](results/synthetic_series.csv), [`results/drift_data.csv`](results/drift_data.csv), [`results/taylor_data.npz`](results/taylor_data.npz), [`results/zhongshan.csv`](results/zhongshan.csv), all written by step 1. Nothing is downloaded at run time.
- [`results/coverage_metrics.json`](results/coverage_metrics.json): calibrated vs overconfident coverage, width, pinball, CRPS, PIT KS distance.
- [`results/horizon_drift_table.csv`](results/horizon_drift_table.csv) and [`results/drift_metrics.json`](results/drift_metrics.json): width per horizon, crossing fraction, Zhongshan coverage.
- [`results/model_comparison_table.csv`](results/model_comparison_table.csv), [`results/taylor_generator_stats.json`](results/taylor_generator_stats.json): model skill.
- [`results/negative_control_sweep.csv`](results/negative_control_sweep.csv), [`results/control_metrics.json`](results/control_metrics.json): control and determinism.
- [`results/summary_metrics.csv`](results/summary_metrics.csv) and [`results/validation_report.json`](results/validation_report.json): all scalars and the criteria with observed values.
- Measurements: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv), and every CPU/memory sample the daemon observed in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv).
- Artifacts: [`outputs/results-bundle.tar.gz`](outputs/results-bundle.tar.gz) and the figures in [`outputs/`](outputs/); gallery copies are in [`assets/`](assets/). Run evidence: [`evidence/`](evidence/).

## 6. Measured results

AkôFlow run `community-kdiag-one-slot-r1`: 7 of 7 activities completed on 1 slot. The daemon reports a makespan of 95 s, which includes per-activity container start-up.

| Activity | Runtime (s) | Samples | CPU-seconds (estimate) | Peak observed memory (MiB) |
|---|---:|---:|---:|---:|
| prepare-forecast-inputs | 6.4 | 1 | not collected | 22.2 |
| coverage-calibration | 6.5 | 1 | not collected | 52.9 |
| uncertainty-drift | 6.6 | 1 | not collected | 52.3 |
| model-comparison | 6.3 | 1 | not collected | 52.3 |
| negative-control-determinism | 3.4 | 1 | not collected | 47.9 |
| aggregate-and-validate | 3.6 | 1 | not collected | 52.1 |
| generate-gallery | 4.9 | 1 | not collected | 52.2 |

Every activity finished within one daemon sampling interval, so no CPU interval exists and CPU is marked `not collected`.

Acceptance criteria (declared on the issue before the run):

| Criterion | Threshold | Observed | Result |
|---|---|---|---|
| C1 calibrated coverage | 80% interval coverage in [0.75, 0.85], 0 NaN/Inf | 0.806, 0 non-finite | pass |
| C2 negative control | coverage < 0.40 and pinball ≥ 1.5× calibrated | coverage 0.156; pinball 0.456 vs 0.382 = **1.20×** | **fail** |
| C3 uncertainty drift | monotonic, width2027/width2023 ≥ 1.50 | 3.99 → 8.00, ratio 2.00 | pass |
| C4 model ranking | CRPS and RMSE of reference < noisy | CRPS 0.763 < 1.465; RMSE 1.24 < 2.39 | pass |
| C5 determinism | max_abs_diff = 0.0 | 0.0 | pass |
| C6 artifacts | ≥ 6 PNG, each > 10 KB | 9 PNG, smallest 138 KB | pass |
| C7 2-slot speedup ≥ 1.25× | — | 2+ slots not measured (1-slot reference run only) | not evaluated |

Model comparison (point forecast = q0.5):

| Model | CRPS | RMSE | Pearson r | Std ratio | 80% coverage |
|---|---:|---:|---:|---:|---:|
| reference | 0.763 | 1.241 | 0.873 | 0.861 | 0.806 |
| noisy | 1.465 | 2.386 | 0.651 | 1.200 | 0.798 |
| biased (+1.5) | 1.299 | 1.962 | 0.873 | 0.861 | 0.524 |

Interval-shrinking sweep (negative control):

| Interval scale | 1.0 | 0.75 | 0.5 | 0.3 | 0.15 | 0.05 |
|---|---:|---:|---:|---:|---:|---:|
| 80% coverage | 0.806 | 0.686 | 0.506 | 0.340 | 0.156 | 0.038 |
| mean pinball | 0.382 | 0.385 | 0.402 | 0.428 | 0.456 | 0.479 |

What this shows:

- **Coverage catches overconfidence, pinball barely does.** Shrinking the interval to 15% drops coverage from 0.81 to 0.16, while mean pinball over nine levels rises only 20% because the median quantile is unchanged and dominates. That is why C2 fails; the threshold was not tuned after the run.
- **The noisy model hides behind good coverage.** Its widened intervals still cover 79.8%, yet CRPS and RMSE are about twice the reference. The biased model has the reference's correlation and std ratio (same position on the Taylor diagram) but coverage falls to 52%: only interval diagnostics reveal a constant bias.
- **Drift is visible as concentric rings.** Synthetic widths grow by about 1.0 per year (2.00× over five horizons). In the Zhongshan sample, width rises from 13.3 (2022) to 17.9–19.2 (2023–2026, dataset units) and then plateaus.
- **The bundled real-world sample is not well calibrated.** Its 80% intervals contain only 48% (2022) and 57% (2023) of the observed subsidence, and 5.8–8.8% of locations have crossed quantiles; widths are measured on the sorted pair.
- **Deterministic.** A recomputation from regenerated inputs gives identical metrics (max_abs_diff 0.0).
- **Scaling not measured.** Only the 1-slot reference run was made, so the 2-slot speedup criterion was not evaluated.

## 7. Images and walkthrough

Calibrated vs overconfident 80% intervals on the synthetic series (top of this page).

Coverage diagnostic of the calibrated model (green inside the interval, red outside):

![Coverage diagnostic](assets/coverage_diagnostic.png)

Calibration vs sharpness: the overconfident model is sharper but far from calibrated:

![Calibration vs sharpness](assets/calibration_sharpness.png)

PIT histogram of the calibrated model (close to uniform):

![PIT histogram](assets/pit_histogram.png)

Synthetic uncertainty drift 2023–2027 and the horizon metrics:

![Uncertainty drift](assets/uncertainty_drift.png)

![Horizon metrics](assets/horizon_metrics.png)

Zhongshan subsidence interval drift 2022–2026 (bundled sample):

![Zhongshan uncertainty drift](assets/zhongshan_uncertainty_drift.png)

CRPS comparison, Taylor diagram and model-comparison radar:

![CRPS comparison](assets/crps_comparison.png)

![Taylor diagram](assets/taylor_diagram.png)

![Model comparison](assets/model_comparison.png)

Workflow DAG and the measured 1-slot timeline:

![DAG and slot timeline](assets/dag-and-slot-timeline.png)
