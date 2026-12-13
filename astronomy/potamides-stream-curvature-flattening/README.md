# Potamides stellar-stream curvature: track geometry, halo-flattening sweep and permuted-curvature null

Hub v1: [public workflow and run](HUB_URL) · `HUB_URI`

## 1. Overview

Potamides is a JAX toolkit that uses the curvature of a stellar-stream track to infer properties of the host galaxy's gravitational potential. This workflow asks three questions on a **synthetic** stream:

1. Can a sweep over halo flattening q1 (13 values, 0.6 to 1.2) recover the true value 0.9 used to generate the track?
2. Does the curvature of a circular arc of radius 10 kpc equal 1/R within 2%, with monotonic arc length?
3. Does a permuted-curvature null give a flat score profile?

All inputs are synthetic (a short orbit with 150 points and 0.05 kpc Gaussian noise, fixed seed). They are not observations. Two of the pre-declared scientific criteria were **not met** (section 6); this is a scientific result, not an operational failure: the run completed.

## 2. Provenance and credits

Sirui Wu, Nathaniel Starkman, Jacob Nibauer and Sarah Pearson, *Potamides: JAX tools for curvature-based inference from stellar streams*, JOSS 11(126), 10712, 2026, [doi:10.21105/joss.10712](https://doi.org/10.21105/joss.10712). Code: `potamides==1.0.2` from PyPI, repository [xggs-dev/potamides](https://github.com/xggs-dev/potamides). The scientific source is the issue [UFFeScience/akoflow-community-explorer#1384](https://github.com/UFFeScience/akoflow-community-explorer/issues/1384).

What was adapted: a new batch script (`source/study.py`) builds the synthetic track and applies the library; the scenario, grid and thresholds are an AkôFlow design, not a table from the paper.

Licenses: the code is MIT per the upstream README (the PyPI license field is empty; confirm the LICENSE file upstream). It is installed from PyPI at image build and not redistributed. The maintainers disclose partial LLM assistance in the code. No third-party data is used.

## 3. Workflow

Six activities with three parallel branches after track generation:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate-track` | none | Integrates a synthetic orbit, adds noise, writes the track. |
| `flattening-sweep` | `generate-track` | Scores curvature-acceleration alignment over 13 q1 values. |
| `circular-arc-geometry` | `generate-track` | Computes curvature and arc length of a circular arc (R = 10 kpc). |
| `curvature-permutation-null` | `generate-track` | Repeats the score profile with permuted curvature as a null. |
| `aggregate-and-validate` | the three branches | Evaluates the pre-declared criteria. |
| `render-gallery` | upstream results | Draws figures and re-emits all results in one archive. |

All activities run with one CPU and 960 MiB, without network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `HUB_URI`. The image is rebuilt from the embedded recipe: Python 3.12 on a digest-pinned `python:3.12-slim-bookworm`, `potamides` 1.0.2 and `matplotlib` 3.11.2 (CPU-only JAX as resolved by pip).

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 logical CPU, about 1 GiB of free memory. The first image build is long and may exceed the daemon deadline; resubmit with a new run id once the image is cached.

## 5. Inputs and outputs

Inputs: [`inputs-synthetic/config.json`](inputs-synthetic/config.json) (seed 20261213, true q1 0.9, 150 points, noise 0.05 kpc). Outputs: [`results/`](results/) holds the CSV tables and `validation_report.json`; `outputs/results-bundle.tar.gz` is the archive produced by the run; figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-potamides-one-slot-v2` (6 of 6 activities completed, makespan 145.0 s). An earlier submission failed on the daemon image deadline during the first build; the rerun used the cached image. Only 1 slot was measured; **2 or more slots were not measured**, so the identical-metrics-across-slots criterion is untested.

Scientific checks ([`results/validation_report.json`](results/validation_report.json)): 3 of 5 passed.

| Check | Observed | Result |
| --- | --- | --- |
| A: best q1 within 0.1 of true 0.9 | best angle-score q1 = 1.1 (error 0.2) | **not met** |
| B: curvature within 2% of 1/R | max relative error 3.7e-5 | met |
| B: arc length monotonic | total 31.4153 vs expected 31.4159 kpc | met |
| C: straight-track curvature ≤ 1e-3 of circle | max abs 6.5e-29 | met |
| C: permuted-null range ≤ 5% of branch A range | 0.030 vs 5% of 0.321 = 0.016 | **not met** |

Notes on the unmet criteria: the Potamides log-likelihood was constant over the grid (range 0.0, 13 finite points), so it gave no preference; the mean-angle score in [`results/flattening_sweep.csv`](results/flattening_sweep.csv) was used to pick the best q1 (1.1). The permuted null range (0.030) exceeds the declared threshold. The method as adapted here does not recover the flattening on this noisy synthetic track; no claim about the library on real streams follows.

Resources: sampled Docker statistics give an observed peak memory of 72 to 246 MiB per activity ([`results/activity-metrics.csv`](results/activity-metrics.csv)). Docker samples every ~10 s, so peaks are observed values; activities with one sample show CPU seconds 0, meaning too short to estimate. All samples are in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), the timeline in [`results/activity-timeline.csv`](results/activity-timeline.csv).

## 7. Images and walkthrough

![Synthetic track and fitted spline](assets/track_and_spline.png)

Synthetic noisy track with the fitted spline (synthetic data).

![Curvature versus arc length](assets/curvature_vs_arclength.png)

Curvature along the track, from the run.

![Flattening score profile](assets/flattening_score.png)

Score against halo flattening q1 with the true value marked. All figures come from the measured run.
