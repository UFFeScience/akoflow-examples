# Sentinel: fail-fast signal validation and CPU anomaly detection for enterprise log telemetry (JOSS 2026)

Hub version: `akoflow://hub/publications/d9590e5f-b076-4757-9818-95a801199309/versions/1` · Public page: [hub.akoflow.com](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1408-sentinel-signal-validation-anomaly?version=1)

## 1. Overview

Before spending effort on an anomaly detector, it pays to ask whether a log stream carries any usable signal at all. `sentinel` (Vergara Álvarez et al., JOSS 2026, Bancolombia) packages that *fail-fast* idea: an Explorer that checks volume, missingness, variance, outlier share and label correlation, followed by rolling-window feature generation, an `IsolationForestDetector` and a streaming chunk simulation. This workflow runs those modules on CPU on **synthetic** enterprise-log scenarios and checks the claims stated before execution.

![Synthetic log metrics with injected incidents and detected anomalies](assets/anomaly_detection_timeseries.png)

After one shared preparation step, four **independent parallel branches** run on the same inputs:

| Branch | What it does |
|---|---|
| `branch-signal-validation` | `SignalDiagnostics` summary, `quality_report(Thresholds.relaxed())` and `predictive_power()` on a signal-rich and a degraded dataset |
| `branch-rolling-transformation` | `RollingAggregator` (mean, std, max; windows 5 and 15) over a 2,000-minute event log |
| `branch-anomaly-detection` | `IsolationForestDetector` contamination sweep {0.03, 0.05, 0.08} on the 2-D benchmark (3 data seeds) and on the event log |
| `branch-streaming-tests` | the `StreamingSimulation` preprocessing and detector driven chunk by chunk (50 rows), plus the upstream `pytest` suite |

**Key result:** 8 of 11 checks pass. The fail-fast stage works as intended: the signal-rich data passes all 10 relaxed checks (recall 1.0 for both features) and the degraded data fails 8 of 10. Two pre-declared detection criteria are **not met**: on the upstream benchmark the detector reaches F1 = 0.667 at contamination 0.05 (target ≥ 0.85), and `predict_proba` gives *lower* values to outliers (0.496) than to inliers (0.548). The ranking diagnostic explains why: `predict_proba` has ROC AUC 0.014 while `-decision_function` has 0.986, so in this commit `predict_proba` behaves like a probability of being **normal**, opposite to its docstring.

## 2. Provenance and credits

- **Paper and code:** José Manuel Vergara Álvarez, Nicolás Laverde Manotas, Juan Pablo Aguilar Calle, Jeisson Vicente Niño Castillo, Julián David Muñoz Pertuz, Daniel Monsalve Muñoz, Sebastián Osorio Agudelo (Bancolombia, Medellín, Colombia). *Sentinel: Signal Validation and Anomaly Detection for Enterprise Log Data.* Journal of Open Source Software (2026), [doi:10.21105/joss.11275](https://doi.org/10.21105/joss.11275) (CC BY 4.0). Code [bancolombia/sentinel](https://github.com/bancolombia/sentinel) at commit `300214cb322673c04ac72bceeec88882f8dc7c0c` (tag v1.0.2), Apache-2.0, downloaded during the image build with a SHA-256 check.
- **Data (all synthetic, CC0):** generated inside the workflow with `numpy.random.RandomState(42)`; no enterprise logs are used. The signal-rich set (n = 500, 20 injected CPU/memory anomalies) and the 2-D benchmark (200 N(0,1) inliers + 10 N(6, 0.3) outliers) copy the upstream `examples/explorer_quick_check.py` and `examples/detector_comparison.py`. The degraded set (constant CPU with ~60 % missing values, near-constant memory with ~50 % missing, label unrelated to the features) and the 2,000-minute event log (daily cycle plus five 12-minute incidents in CPU, memory, latency and error count) are AkôFlow additions. SHA-256 in [`results/manifest.json`](results/manifest.json).
- **Workflow implementation:** UFFeScience contributors, for [Community Explorer issue #1408](https://github.com/UFFeScience/akoflow-community-explorer/issues/1408). Branch split and acceptance criteria are AkôFlow choices.

**Deviations:** the paper's production results on seven proprietary Bancolombia log sources are not reproducible here and are not claimed. The optional `[deep]` (PyTorch) and `rrcf` detectors are not installed, so their three test files are skipped. `StreamingSimulation.run()` uses GUI threads and real-time sleeps, so the streaming branch calls the same `preprocess` and `AnomalyDetector` steps from `process_stream` in a plain loop (no threads, no plotting). `plotly` is installed only because `sentinel.simulation` imports it.

## 3. Workflow

Seven activities, each in its own container from one image built by the AkôFlow daemon from [`source/Dockerfile`](source/Dockerfile) (`source.type: build`, base `python:3.11-slim` pinned by digest, packages pinned in [`source/requirements.txt`](source/requirements.txt)). All steps are in [`source/study.py`](source/study.py).

1. `prepare`: writes the four synthetic datasets and their hashes.
2. `branch-signal-validation`, `branch-rolling-transformation`, `branch-anomaly-detection`, `branch-streaming-tests` (parallel, each depends only on `prepare`).
3. `aggregate`: joins the branch outputs and draws the figures.
4. `validate`: evaluates the criteria, checks determinism and writes `results-bundle.tar.gz`.

Each activity is limited to 1 CPU and 960 MiB, with BLAS/OpenMP threads set to 1.

## 4. Run and import

[`register-build.sh`](register-build.sh) registers the build context; [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Needs Docker and internet during the image build (PyPI, GitHub); none while running. Expect about 2.5 minutes on 1 slot after the image is built.

## 5. Inputs and outputs

- Inputs: the synthetic datasets listed in [`results/manifest.json`](results/manifest.json).
- [`results/signal_validation_metrics.json`](results/signal_validation_metrics.json): summary statistics, every quality check with value and threshold, predictive power.
- [`results/rolling_features_summary.csv`](results/rolling_features_summary.csv): new columns, warm-up rows, NaN and Inf counts per window.
- [`results/detector_metrics.csv`](results/detector_metrics.csv), [`results/anomaly_scores.csv`](results/anomaly_scores.csv), [`results/event_log_scores.csv`](results/event_log_scores.csv): precision, recall, F1, ROC AUC and per-point probabilities.
- [`results/streaming_results.json`](results/streaming_results.json), [`results/streaming_chunks.csv`](results/streaming_chunks.csv), [`results/streaming_scores.csv`](results/streaming_scores.csv), [`results/pytest.log`](results/pytest.log).
- [`results/validation_report.json`](results/validation_report.json) and [`results/metrics_summary.csv`](results/metrics_summary.csv): criteria with observed values.
- Measurements: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv), and every CPU/memory sample the daemon observed in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv) (missing values written as `not collected`).
- Artifacts: [`outputs/results-bundle.tar.gz`](outputs/results-bundle.tar.gz) and the figures in [`outputs/`](outputs/); gallery copies in [`assets/`](assets/). Run evidence: [`evidence/`](evidence/).

## 6. Measured results

AkôFlow run `community-sentinel-one-slot-r1`: 7 of 7 activities completed on 1 slot, makespan 153 s as reported by the daemon (this includes per-activity container start-up).

| Activity | Runtime (s) | Samples | Peak observed memory (MiB) |
|---|---:|---:|---:|
| prepare | 9.0 | 1 | 14.5 |
| branch-signal-validation | 6.0 | 1 | 46.0 |
| branch-rolling-transformation | 3.6 | 1 | 46.2 |
| branch-anomaly-detection | 11.8 | 2 | 49.4 |
| branch-streaming-tests | 21.5 | 2 | 121.9 |
| aggregate | 9.1 | 1 | 15.5 |
| validate | 2.0 | 1 | 43.8 |

Only `branch-streaming-tests` ran long enough for the daemon to estimate CPU use (10.1 CPU-seconds, 1.0 core on average). The other activities show a CPU estimate of 0 in `activity-metrics.csv` because they finished between samples; read those CPU values as not measured, not as zero load.

Acceptance criteria (declared on the issue before the run):

| Criterion | Threshold | Observed | Result |
|---|---|---|---|
| C1a signal-rich predictive power | recall ≥ 0.80, both features | cpu 1.0, memory 1.0 | pass |
| C1b signal-rich relaxed quality report | all checks pass | 10/10 | pass |
| C1c degraded fails ≥ 1 relaxed check | ≥ 1 | 8 of 10 fail (missingness, variance, outlier share, correlation) | pass |
| C2a benchmark F1 (seed 42, c = 0.05) | ≥ 0.85 | 0.667 (precision 0.636, recall 0.70) | **not met** |
| C2b mean outlier proba > inlier proba + 0.25 | yes | 0.496 vs 0.548 | **not met** |
| D1 (diagnostic, added after the local test) `predict_proba` ranks outliers higher | ROC AUC > 0.5 | 0.014 (`-decision_function`: 0.986) | **not met** |
| C3a rolling features finite, expected columns | 12 columns, 0 Inf, 0 NaN after warm-up | windows 5 and 15: 12 columns, 0 Inf, 0 NaN | pass |
| C3b streaming processes all chunks | 40 chunks, valid flags | 40/40 (38 scored after the 120-row warm-up), 5/5 incidents flagged | pass |
| C4 upstream unit tests | exit 0 | 22 passed, 1 skipped | pass |
| C5 determinism | ≤ 1e-10 | 0.0, identical streaming flags | pass |
| C6 2-slot speedup | ≥ 1.25x | not measured | not evaluated |
| C7 output completeness | all non-empty | yes | pass |

![Fail-fast quality report](assets/signal_validation_comparison.png)

What this shows:

- **The fail-fast gate separates the two regimes cleanly.** Quality score 1.00 for the signal-rich data versus 0.20 for the degraded data; on its non-missing rows the degraded data has recall 0.0 for both features.
- **The detector finds the incidents, but the benchmark target is not reached.** On the event log every incident minute is flagged at c = 0.03 (F1 = 1.0); higher contamination only adds false alarms (F1 0.75 and 0.55). On the tight 10-point outlier cluster of the upstream benchmark, F1 stays between 0.59 and 0.76 across three data seeds and three contamination values, because the cluster partly masks itself and the contamination value sets how many points are flagged.
- **`predict_proba` is inverted at this commit.** It maps `decision_function` through a sigmoid without flipping the sign, so outliers get values just below 0.5 and inliers just above. Ranking by `-decision_function` gives ROC AUC 0.986 to 0.995. Even after flipping, the probabilities stay within about 0.05 of 0.5, so a 0.25 gap (C2b) would still not be reached. This is a scientific finding about the library, not an operational failure.
- **The streaming detector over-flags.** Trained on only the first 120 rows, it flags 668 of 1,900 scored rows (60 true, 608 false), although it catches all 5 incidents.
- **Scaling not measured.** Only the 1-slot reference run was made; 2+ slots were not measured, so C6 is not evaluated.

## 7. Images and walkthrough

Synthetic event log with injected incidents and flagged points (top of this page) and the fail-fast quality report (section 6). Contamination sweep on the benchmark (band = min/max over 3 data seeds) and on the event log:

![Contamination sensitivity](assets/contamination_sensitivity.png)

Benchmark points coloured by `predict_proba`; flagged points circled. Note that the outlier cluster at (6, 6) has the lowest values:

![Benchmark scatter](assets/benchmark_scatter.png)

Workflow DAG and the measured 1-slot timeline:

![DAG and slot timeline](assets/dag-and-slot-timeline.png)
