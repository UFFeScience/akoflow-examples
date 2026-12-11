# Multi-fidelity benchmark correlation, adjustable-fidelity sweep and zero-discrepancy null with MF2

Hub v1: [public workflow and run](HUB_URL) · `HUB_URI`

## 1. Overview

`mf2` is a Python collection of analytical multi-fidelity benchmark functions, each with a high-fidelity and a cheaper low-fidelity version. This workflow asks three questions: (A) how well does the low fidelity track the high fidelity on five standard functions (Forrester, Currin, Bohachevsky, Park91A, Borehole)? (B) how do correlation and RMSE change when the fidelity parameter A of three adjustable functions (Branin, Paciorek, Hartmann3) is swept over 0, 0.25, 0.5, 0.75, 1? (C) does comparing the high fidelity with itself give exactly zero discrepancy? All data are **synthetic**: 2,000 uniform samples per function (seed 42) over each function's native domain.

**Main findings.** Three of the four pre-declared checks are met. The low fidelity is only moderately correlated with the high fidelity on Forrester (Pearson r 0.75, R² −0.79) and Bohachevsky (r 0.87, R² −0.19), and almost perfectly correlated on Borehole (r ≈ 1 but RMSE 18.4, a scale error), Currin (r 0.997) and Park91A (r 0.994). The adjustable sweep is monotone in RMSE for Branin and Paciorek but **not for Hartmann3**, whose RMSE is smallest at A = 0.25 (0.353) and larger at both A = 0 (1.31) and A = 1 (1.27), so the sweep criterion (C2) is **not met** as pre-declared. The null control is exact (RMSE 0).

## 2. Provenance and credits

Sander van Rijn and Sebastian Schmitt, “MF2: A Collection of Multi-Fidelity Benchmark Functions in Python,” *Journal of Open Source Software* 5(52), 2049 (2020), [doi:10.21105/joss.02049](https://doi.org/10.21105/joss.02049). Software: [sjvrijn/mf2](https://github.com/sjvrijn/mf2), version 2022.6.0 (GPL-3.0), installed from the PyPI wheel (SHA-256 `54b2364c…a3bc`, checked at build time); the issue also cites commit `6516c2d8…`, which I did not compare with the wheel. This is a **method adaptation**, not a reproduction of a figure of the paper.

Image: digest-pinned `python:3.11-slim-bookworm` with mf2 2022.6.0, numpy 2.4.6, scipy 1.17.1 and matplotlib 3.11.2 (full freeze in `/opt/pip-freeze.txt` in the image). Tables and figures are generated here under CC-BY-4.0; workflow scripts MIT; the use of the GPL-3.0 library is unmodified.

Issue: [UFFeScience/akoflow-community-explorer#1364](https://github.com/UFFeScience/akoflow-community-explorer/issues/1364).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Draws the 2,000 synthetic samples per function (seed 42) in the native bounds and writes the domain table. |
| `standard` | `generate` | Evaluates high and low fidelity of the five standard functions; Pearson, Spearman, R², RMSE and max abs error. |
| `adjustable` | `generate` | Same metrics for adjustable Branin, Paciorek and Hartmann3 at A = 0, 0.25, 0.5, 0.75, 1. |
| `nullctl` | `generate` | Compares the high fidelity with a second, independent evaluation of itself on all eight functions, and scans the sweep for exact-match fidelity values. |
| `aggregate` | `generate` and the three branches | Evaluates the pre-declared checks and recomputes the standard table to test determinism. |
| `render` | all upstream results | Draws the figures and re-emits all result files in one archive. |

`standard`, `adjustable` and `nullctl` are independent branches. Each activity has 1 CPU, a 960 MiB limit, one thread and no network access. (The activity is called `nullctl` because a bare `null` is parsed as YAML null.)

Deviations from the issue text: `adjustable_forrester` does not exist in mf2 2022.6.0, so adjustable Hartmann3 is the third adjustable function; the null control is a self-comparison plus a scan of the swept A values for an exact match (found for Paciorek at A = 0).

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `HUB_URI`; the image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)), which downloads mf2 and its dependencies from PyPI at build time. From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight (`AKOFLOW_SUBMIT=1` submits). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Needs Docker, about 1 GiB of memory and about 1 GiB of disk.

## 5. Inputs and outputs

No inputs to download; the samples are generated. Outputs in [`results/`](results/): `standard_suite_metrics.csv`, `adjustable_sweep_metrics.csv`, `null_control_metrics.csv`, `exact_match_limit_scan.csv`, `domain-spec.csv`, `generator.json` and `validation_report.json`. `outputs/results-bundle.tar.gz` is the archive produced by the run; figures are in [`assets/`](assets/).

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-mf2-one-slot-r1`: 6 of 6 activities completed, makespan 66.1 s. **Only one slot was measured; runs with 2 or more slots were not made**, so there is no speedup result and the issue's 2-slot criterion was not evaluated.

| Check | Result |
| --- | --- |
| C1 Standard suite finite, non-zero variance, \|r\| ≤ 1, RMSE > 0 | **met.** r: Forrester 0.746, Currin 0.997, Bohachevsky 0.866, Park91A 0.994, Borehole 1.000; RMSE 6.08, 0.216, 18.5, 0.879, 18.4. |
| C2 Adjustable sweep finite and RMSE(A) monotone | **not met (Hartmann3).** Branin RMSE 33.6 → 100.9 and Paciorek 0 → 5.84 increase monotonically; Hartmann3 RMSE 1.31, 0.353, 0.549, 1.03, 1.27 has an interior minimum at A = 0.25. This is a scientific result of the pre-declared criterion, not an operational failure. |
| C3 Zero-discrepancy null: RMSE, max abs error, \|r − 1\| ≤ 1e-12 | **met.** RMSE and max abs error are exactly 0; \|r − 1\| ≤ 2.2e-16. |
| C4 Recomputed standard table identical; artifacts non-empty | met. |

Supplementary: the Pearson correlation of adjustable Branin falls from 0.991 (A = 0) to −0.923 (A = 1), changing sign near A = 0.5, and Paciorek at A = 0 is an exact match (RMSE 0, r = 1). R² of the low fidelity as a predictor of the high fidelity is negative for Forrester, Bohachevsky and Branin (A ≥ 0.25), i.e. worse than predicting the mean.

Resources: every activity ran 2.9 to 5.6 s and got a single CPU/memory sample, so the CPU-seconds estimate is 0 (too short) and observed memory (21 to 34 MiB) is a sample, not a peak. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Limitations: one run with one sample set; no 2-slot or larger run; a 2,000-sample design rather than a space-filling one; the wheel was not compared with the cited git commit; the C2 monotonicity wording was operationalised as monotone in either direction.

## 7. Images and walkthrough

![Parity plots](assets/fig1_multifidelity_parity.png)

Low versus high fidelity on the five standard functions (synthetic samples); the dashed line is identity.

![Adjustable-fidelity sweep](assets/fig2_adjustable_fidelity_sweep.png)

Pearson r (left) and RMSE (right) against the fidelity parameter A for three adjustable functions; Hartmann3 shows the non-monotone RMSE.

![Null control](assets/fig3_null_control_check.png)

Maximum absolute difference of the high fidelity with itself (floored at 1e-17 for the log axis; limit 1e-12).

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured timeline of the single daemon run. All figures come from the measured run.
