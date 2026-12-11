# Ripser loop persistence under noise with 128 parallel activities

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-90-ripser-circle-disk-noise?version=1) · `akoflow://hub/publications/e943e97c-1355-4e0f-b463-438e9159b9eb/versions/1`

## 1. Overview

Persistent homology tracks holes in a point cloud as the connection radius grows. A noisy circle has one long-lived loop (an H1 interval); a filled disk has none, only short-lived loops created by sampling noise. This workflow measures how clearly the longest H1 interval separates the two shapes when the points are perturbed by Gaussian noise of standard deviation σ = 0, 0.025, 0.05 and 0.10, by computing persistence for 128 paired random subsamples of 512 points per shape and noise level with Ripser.

All data are synthetic: two parent clouds of 4,096 points (a unit circle and a unit disk) drawn from a fixed random stream. You can see example subsamples, the longest-loop lifetimes against noise, the paired circle-minus-disk gap, and the measured one-slot and two-slot timelines. All result tables are downloadable.

## 2. Provenance and credits

Software: Ulrich Bauer, [Ripser](https://github.com/Ripser/ripser) v1.2.1 at commit `eacd8ce28682b53227ac62c3a807686d8b5d0e1c` (MIT), U. Bauer, *Ripser: efficient computation of Vietoris–Rips persistence barcodes*, Journal of Applied and Computational Topology 5 (2021), [doi:10.1007/s41468-021-00071-5](https://doi.org/10.1007/s41468-021-00071-5). Motivation: F. Chazal, B. Fasy, F. Lecci, B. Michel, A. Rinaldo and L. Wasserman, *Subsampling Methods for Persistent Homology*, ICML 2015 ([paper](https://proceedings.mlr.press/v37/chazal15.html)); the circle/disk comparison is a new synthetic experiment, not a reproduction of that paper. The cross-check uses [GUDHI](https://gudhi.inria.fr/) 3.13.0. NumPy 2.4.6 and Matplotlib 3.11.2 are pinned.

The image compiles `ripser.cpp` from the pinned commit, with its SHA-256 (`922263c8…df4169a`) checked during the build. **One build-time change:** Ripser prints interval endpoints with 6 significant digits, which cannot show the square control's √2 to 1e-6, so the build adds `std::setprecision(9)` to `main` (which round-trips the single-precision values Ripser computes with). The patched file's SHA-256 is recorded in the image at `/opt/ripser-patched-sha256.txt`; no algorithm is changed. Ripser works in single precision (`float`), so all lifetimes carry about 1e-7 relative rounding.

Issue: [UFFeScience/akoflow-community-explorer#90](https://github.com/UFFeScience/akoflow-community-explorer/issues/90).

## 3. Workflow

132 activities: one preparation, 128 persistence activities, one control activity and two reduction steps.

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare` | none | Draws the parent clouds and the subsample manifest from `SeedSequence(90)` streams and records their hashes. |
| `ph-<shape>-s<k>-b<NN>` (128) | `prepare` | One shape (circle or disk) × one noise level (k = 0 to 3) × one of 16 batches of eight subsamples. Builds the Euclidean distance matrix of each 512-point subsample, runs Ripser with homology up to dimension 1 and no distance threshold, and records the longest finite H1 lifetime (0 if no positive-length interval exists), interval counts and a digest of the H1 diagram. |
| `controls` | `prepare` | Unit square (expected H0 intervals [0,1] three times and one H1 interval [1, √2]), a collinear set (no positive H1), rotation-and-translation invariance on three subsamples, and an independent GUDHI check. |
| `reduce` | all above | Checks that all 1,024 shape/noise/subsample keys appear once, summarises paired differences, and recomputes eight subsamples in a different order. |
| `report` | all above | Draws the figures and re-emits every result in one archive, because intermediate workspaces are released after use. |

Each activity uses one CPU, a 960 MiB limit and one thread, and has no network access or Hub credentials at run time.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/e943e97c-1355-4e0f-b463-438e9159b9eb/versions/1`. The image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)): digest-pinned `python:3.11-slim-bookworm`, g++ from Debian (removed after compiling), the Ripser source files fetched from GitHub at the pinned commit, and pinned Python wheels; network access is needed at that step.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit and `AKOFLOW_PROFILE=two-slot` for the 2-slot plan. Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). The code is [`source/study.py`](source/study.py).

## 5. Inputs and outputs

Inputs: 4,096-point parent clouds with matched angles (the disk uses radius √U at the same angles) and one Gaussian perturbation draw per point and coordinate scaled by σ, shared across shapes and noise levels; 128 index sets of 512 points without replacement, the same for both shapes and all levels. Configuration and manifest: [`inputs/scene-config.json`](inputs/scene-config.json), [`inputs/subsample-manifest.csv`](inputs/subsample-manifest.csv); the parent arrays are in [`inputs/parent-clouds.npz`](inputs/parent-clouds.npz). Filtration: Euclidean diameter (Vietoris–Rips), coefficients in F2, complete threshold.

Outputs: [`results/`](results/) holds the lifetimes of all 1,024 subsamples, diagram keys and digests, the paired summary, control results, validation report, per-activity timings and the determinism table; `outputs/results-bundle.tar.gz` carries the same files; the figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-ripser-one-slot-r1` (132 of 132 activities completed, makespan 2,883.3 s) and `community-ripser-two-slot-r1` (132 of 132 completed, makespan 1,861.0 s, ratio 1.55). The 1-slot run is the reference and the published one.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)): **all 7 pre-declared checks passed**, and 7 of 8 result files are byte-identical across the two runs (only the timing table differs; [`results/determinism.csv`](results/determinism.csv)):

- all 1,024 shape/noise/subsample keys appear exactly once;
- the unit square gives three finite H0 intervals ending at 1 and one H1 interval [1, 1.41421354] (√2 within 1e-6);
- the collinear control has no positive-length H1 interval;
- rotating by 0.7 rad and translating three subsamples leaves the longest lifetime unchanged (difference 0 in all three);
- GUDHI agrees with Ripser to within 7.2e-8 on four 48-point subsets;
- recomputing eight subsamples in reversed order gives identical lifetimes;
- all lifetimes are finite and non-negative.

| σ | Circle median | Disk median | Paired gap median | Gap 5–95% range | Circle longer |
| ---: | ---: | ---: | ---: | :--- | ---: |
| 0 | 1.655 | 0.128 | 1.526 | 1.476 to 1.562 | 128 of 128 |
| 0.025 | 1.567 | 0.130 | 1.435 | 1.385 to 1.477 | 128 of 128 |
| 0.05 | 1.464 | 0.130 | 1.334 | 1.280 to 1.379 | 128 of 128 |
| 0.10 | 1.260 | 0.127 | 1.129 | 1.058 to 1.185 | 128 of 128 |

The longest loop of the circle shrinks as noise grows (1.65 to 1.26) while the disk's longest loop stays near 0.13, so the gap narrows from 1.53 to 1.13 but never closes: in every one of the 128 paired subsamples at every noise level the circle's loop is longer. The decrease was observed, not imposed. These quantiles describe subsampling from two fixed parent clouds; they say nothing about variability between independent parent clouds, which would need a separate design.

**Unmet criteria, reported as results:** the issue asks to show actual overlap of at least eight persistence activities and to scale over 1, 4, 8 and 16 slots. Only 1 and 2 slots were measured (the host has 4 logical CPUs), and at most 2 persistence activities ran at once. **4, 8 and 16 slots were not measured.** The independent GUDHI check used 48-point subsets, not the 512-point subsamples, because a Rips complex with triangles on 512 points does not fit the 960 MiB limit.

Scaling: the two-slot run was 1.55 times faster than the one-slot run (1,861.0 s against 2,883.3 s). The persistence activities compute for 1,596 s in total in the one-slot run (6.6 to 24.1 s each), so the remaining time is container preparation and scheduling.

Resources: [`results/activity-metrics.csv`](results/activity-metrics.csv) and [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv) hold every observed sample. Observed peak memory was 92 MiB (one slot) and 94 MiB (two slots). Docker samples about every 10 s, so many activities have a single sample, CPU seconds are estimates and memory peaks are observed values, not true peaks. One activity per run has no memory sample and is marked “not collected”.

Scope: one pair of fixed parent clouds, one seed family, 512-point subsamples, four noise levels and one run per profile.

## 7. Images and walkthrough

![Longest H1 lifetime against noise](assets/h1-lifetime-vs-noise.png)

Left: the longest H1 lifetime of each of the 128 subsamples per shape and noise level. Middle: medians with 5–95% ranges. Right: the paired circle-minus-disk gap with its 5–95% range.

![Example subsamples](assets/example-subsamples.png)

Subsample 0 of the circle and the disk at σ = 0 and σ = 0.05, the point sets that Ripser receives. The data are synthetic.

![Workflow DAG and measured 1-slot and 2-slot timelines](assets/dag-and-slot-timeline.png)

The DAG and the measured timelines of the two daemon runs; the persistence activities are coloured by shape. The gaps between activities are container preparation.
