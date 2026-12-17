# Implicit Association Test D-scores with implicitMeasures: six algorithms, error-rate sweep and zero-bias null

Hub: https://hub.akoflow.com/o/akoflow/community-explorer-issue-1356-implicitmeasures-iat-dscore-null?version=1 · `akoflow://hub/publications/91465dc9-3e3c-482c-a863-e94cf1599b93/versions/1`

## 1. Overview

The Implicit Association Test (IAT) measures how much slower people respond when two concepts are paired in an "incompatible" way. The standard summary is the D-score, and Greenwald and colleagues defined six variants (`d1` to `d6`) that differ in how error trials are penalised (built-in correction time, +2 SD of the block, or +600 ms) and whether fast trials below 400 ms are removed. This workflow runs all six algorithms of the R package `implicitMeasures` on synthetic participants whose true effect is known, and asks three questions:

1. With a known 150 ms incompatibility shift, do all six algorithms recover a positive D-score, agree with each other, and give a reliable score?
2. How do error rate (2 to 25 percent) and slow outliers (0 or 5 percent of trials) change the D-scores, and do the fixed (+600 ms) and SD-based (+2 SD) penalties diverge?
3. With no shift at all, are all six D-scores centred on zero?

**All trial data are synthetic** (seed `20202394`, 120 simulated participants per cohort). No human-subjects data are used. All pre-declared scientific criteria passed (section 6). The 2-slot comparison in the issue's operational criterion was not measured.

## 2. Provenance and credits

Ottavia Epifania, Pasquale Anselmi and Egidio Robusto, "Implicit measures with reproducible results: The implicitMeasures package," *Journal of Open Source Software* 5(52), 2394 (2020), [doi:10.21105/joss.02394](https://doi.org/10.21105/joss.02394). Code: [OttaviaE/implicitMeasures](https://github.com/OttaviaE/implicitMeasures), CRAN package `implicitMeasures`, licence MIT. The D-score algorithms are from Greenwald, Nosek and Banaji (2003), *Journal of Personality and Social Psychology* 85(2), 197–216.

**Version deviation.** The issue names `implicitMeasures` 1.0.0. The image uses **0.2.1**, the version in the CRAN snapshot fixed by the pinned base image (`rocker/r-ver:4.4.1` pinned by digest). `jsonlite` is 1.8.9. Results apply to 0.2.1 only.

**Definitions used.** In this package version, `IAT_rel()` returns the correlation between the practice-block and test-block D-scores. This is the "split-half reliability" in criterion C1; its Spearman–Brown corrected value is reported as information only. D is positive when the `MappingB` (incompatible) blocks are slower.

What was adapted: a new batch script ([source/study.R](source/study.R)) simulates ex-Gaussian trial latencies and calls the public `clean_iat()`, `compute_iat()` and `IAT_rel()` functions. This is a method demonstration, not a reproduction of a table in the paper. Issue: [UFFeScience/akoflow-community-explorer#1356](https://github.com/UFFeScience/akoflow-community-explorer/issues/1356).

## 3. Workflow

Six activities, three independent branches after `generate-cohorts`:

- `generate-cohorts`: simulates the baseline cohort, the 8-cohort error/outlier grid and the null cohort.
- `score-baseline`, `error-outlier-sweep`, `null-control`: the three scientific branches.
- `aggregate-and-validate`: evaluates the acceptance criteria.
- `render-gallery`: draws the figures and a results bundle.

The image is rebuilt from the recipe in [source/](source/) (`source.type: build`, base image pinned by digest). Workflow file: [workflow.yaml](workflow.yaml). Each activity is limited to 1 CPU and 960 MiB.

![DAG and measured timeline](assets/dag-and-slot-timeline.png)

In the one-slot reference run the branches ran one after another, so no overlap was measured.

## 4. Run and import

Import the run from the Hub link above into AkôFlow, or resubmit with [run.sh](run.sh) using [plan-one-slot.yaml](plan-one-slot.yaml) (1 slot, reference). `AKOFLOW_API_TOKEN` must be set in the environment; it is never stored in this repository.

**Not measured:** a 2-slot (or larger) run was not performed. The issue's operational criterion "2-slot wall-clock below the 1-slot sum" is therefore not evaluated, no parallel speedup is claimed, and the independence of the three branches is a property of the DAG only.

## 5. Inputs and outputs

Inputs: [inputs-synthetic/](inputs-synthetic/) (`config.json`: 120 participants, 4 blocks × 40 trials, shift 150 ms with between-person SD 120 ms, error correction time 300 ms, 2 percent fast anticipations, slow outliers +1 to 3 s, grids p_err = 0.02, 0.08, 0.16, 0.25 and p_out = 0, 0.05). Outputs: [results/](results/) (CSV and JSON tables), `outputs/` (figures and `results-bundle.tar.gz`, attached to the Hub run), [evidence/](evidence/) (run records and build registration).

Key tables: [baseline_summary.csv](results/baseline_summary.csv), [baseline_correlations.csv](results/baseline_correlations.csv), [baseline_dscores.csv](results/baseline_dscores.csv), [error_outlier_sweep.csv](results/error_outlier_sweep.csv), [null_control.csv](results/null_control.csv), [validation_report.json](results/validation_report.json).

## 6. Measured results

Criteria were fixed in the issue before execution and posted with their operational definitions. Run `community-implicitmeasures-one-slot-v1`, 6 of 6 activities completed:

| Criterion | Observed | Tolerance | Result |
|---|---|---|---|
| C1a baseline mean D, all six algorithms | 0.394 (d4) to 0.482 (d2) | in [0.35, 0.85] | pass |
| C1b Pearson r(d3, d4) | 0.995 | ≥ 0.95 | pass |
| C1c Pearson r(d5, d6) | 0.994 | ≥ 0.95 | pass |
| C1d lowest practice–test reliability | 0.74 (d3, d4; up to 0.82 for d2) | ≥ 0.70 | pass |
| C2a fixed vs SD penalty divergence at p_err = 0.25 | 0.086 (0.015 at p_err = 0.02) | ≥ 0.03 | pass |
| C2b all 48 sweep means positive | minimum 0.250 | > 0 | pass |
| C3a null, max abs(mean D) / SE | 0.57 | ≤ 3 | pass |
| C3b null, max abs(mean D) | 0.0086 | ≤ 0.08 | pass |
| C3c null, smallest t-test p | 0.57 | > 0.05 | pass |
| C4 operational: 2-slot faster than 1-slot sum | not measured | — | not evaluated |

Scientific reading:
- The six algorithms agree closely (all pairwise r ≥ 0.970). Removing fast trials (d2, d5, d6) gives slightly larger D-scores, because the 2 percent anticipations add noise without effect.
- The +600 ms penalty (d4, d6) shrinks D as errors increase: at p_err = 0.25 it is 0.441 (d4) against 0.510 (d3). The 600 ms penalty adds the same latency in both mappings, so it dilutes the standardised difference.
- **Slow outliers matter more than errors.** With 5 percent slow trials, mean D across the error grid drops from 0.44–0.62 to 0.25–0.32 for every algorithm. The 10 s cut-off in the package does not remove outliers of 1 to 3 s, which inflate the pooled SD. This is an observation in synthetic data, not a pre-declared criterion.
- Under the null, all six 95 percent intervals contain zero.

Determinism: the full computation was repeated locally in fresh containers with the same seed; all 8 scientific tables are byte-identical to the daemon run ([determinism.csv](results/determinism.csv)).

Operational measurements (one daemon run, reference):

| Profile | Makespan | Slots used |
|---|---|---|
| 1 slot (reference) | 147.2 s | 1 |
| 2 slots | not measured | — |

Resource sampling: the daemon recorded 2 samples for `generate-cohorts` (10.2 CPU seconds estimated, about 1.0 cores, peak 155.2 MiB) and 4 for `error-outlier-sweep` (31.7 CPU seconds, about 1.0 cores, peak 154.8 MiB). Activities with a single sample have no usable CPU value and are written as `not collected`. All samples are in [cpu-memory-series.csv](results/cpu-memory-series.csv), per-activity values in [activity-metrics.csv](results/activity-metrics.csv) and timings in [activity-timeline.csv](results/activity-timeline.csv).

Limitations: synthetic ex-Gaussian latencies without learning or fatigue effects; `implicitMeasures` 0.2.1 instead of 1.0.0; reliability is the package's practice–test correlation, not an odd–even split; one cohort per grid cell (no repetitions); no 2-slot run; the SC-IAT track from the issue's open question was not included.

## 7. Images and walkthrough

![D-score algorithm comparison](assets/dscore_algorithm_comparison.png)

![Error-rate sensitivity](assets/error_rate_sensitivity.png)

![Null control forest plot](assets/null_control_forest.png)

Reading the figures: the first shows the distribution of participant D-scores for each algorithm in the synthetic baseline cohort and the correlation between algorithms; the second shows mean D against error rate without and with 5 percent slow outliers; the third shows the null-cohort means with 95 percent intervals (dotted lines at ±0.08) and the mean correct latency per IAT block in the synthetic baseline, where the `MappingB` blocks are about 150 ms slower.
