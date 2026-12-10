# Urban segregation indices, permutation inference and decomposition with PySAL segregation

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1189-segregation-pysal?version=1) · `akoflow://hub/publications/c83f5d2c-0aaf-401a-89fd-13abb5411710/versions/1`

## 1. Overview

Residential segregation measures how unevenly two or more population groups are spread across the tracts of a city. This workflow computes four standard indices on synthetic 10 × 10 city grids, tests whether the clustered grid is more segregated than chance, splits a small change in segregation into a spatial and an attribute part, and checks a perfectly uniform city as a null case.

Everything is generated inside the workflow with a fixed seed. The grids are **synthetic**, not census data, and no real city is depicted. You can see the three grid layouts as maps, the permutation null distribution and its convergence, the decomposition chart and the measured one-slot and two-slot timelines. Results and grids are downloadable.

## 2. Provenance and credits

Renan X. Cortes, Elijah Knaap and Sergio J. Rey, “segregation: Segregation Analysis, Inference, and Decomposition in Python,” *Journal of Open Source Software* 11(125), 11126 (2026), [doi:10.21105/joss.11126](https://doi.org/10.21105/joss.11126). Upstream project: [pysal/segregation](https://github.com/pysal/segregation), release [2.6.0 on PyPI](https://pypi.org/project/segregation/2.6.0/).

What was adapted: the workflow calls the package's own index, `SingleValueTest` and `DecomposeSegregation` functions on newly generated synthetic grids. The paper's census-tract examples are not reproduced; this is a method adaptation for the catalog.

Licenses and terms: `segregation` is BSD-3-Clause (as recorded in the source issue); the paper is CC BY 4.0. The synthetic grids are produced by this workflow and carry no third-party data terms. The workflow also installs GeoPandas, libpysal, NumPy, pandas, SciPy, Shapely, joblib and Matplotlib at pinned versions during image preparation under their own licenses.

Issue: [UFFeScience/akoflow-community-explorer#1189](https://github.com/UFFeScience/akoflow-community-explorer/issues/1189).

## 3. Workflow

Six activities form three independent branches after grid generation:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes four synthetic 10 × 10 tract grids (clustered, gradient, shifted, uniform) as CSV and GeoJSON with checksums. |
| `indices` | `generate` | Computes Dissimilarity (D), Spatial Dissimilarity (SD), Isolation (xPx) and multi-group Information Theory (H) for the clustered, gradient and shifted grids. |
| `inference` | `generate` | Runs the permutation test for D on the clustered grid with 100, 250 and 500 permutations, and the Shapley decomposition of the change between the clustered and shifted grids. |
| `null-control` | `generate` | Computes the indices and the permutation test on the uniform grid. |
| `aggregate` | the three branches | Evaluates the ten pre-declared checks and writes the validation report. |
| `render` | all upstream results | Draws the figures and re-emits every result in one archive, because intermediate workspaces are released after use. |

Files move between activities through the AkôFlow execution workspace. `indices`, `inference` and `null-control` are independent and can run concurrently. Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/c83f5d2c-0aaf-401a-89fd-13abb5411710/versions/1`. The image is rebuilt from the embedded recipe: Python 3.12 on a digest-pinned `python:3.12-slim-bookworm` with the pinned packages listed in [`source/Dockerfile`](source/Dockerfile). Use the 1-slot plan as the reference and the 2-slot plan to place `inference` and `null-control` on a second slot.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit and `AKOFLOW_PROFILE=two-slot` for the 2-slot plan. Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 4 logical CPUs and about 1 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Inputs: four synthetic 10 × 10 grids with 1,000 residents per tract (seed 20261209). The clustered grid splits the city in two halves, with the focal group (50,000 residents) concentrated in the left half; the gradient grid varies the group share smoothly from one side to the other (30,112); the shifted grid is the clustered split rotated to run along the other axis (50,004); the uniform grid has the same share in every tract (30,000). Copies and checksums: [`inputs-synthetic/`](inputs-synthetic/), [`results/datasets.csv`](results/datasets.csv).

Outputs: [`results/`](results/) holds the indices, the permutation results, the decomposition, the null-control results and the validation report; `outputs/results-bundle.tar.gz` is the archive produced by the run; the figures are in [`assets/`](assets/) and `outputs/`. [`results/determinism.csv`](results/determinism.csv) compares result checksums between the two independent runs.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-segregation-one-slot-r5` (6 of 6 activities completed, makespan 100.7 s) and `community-segregation-two-slot-r5` (6 of 6 completed, makespan 81.2 s). The 1-slot run is the reference and the published one. Earlier iterations were development runs: two failed on a YAML `null` argument and on a missing grid in the rendering input, and were fixed before r5.

Scientific checks ([`results/validation.json`](results/validation.json)): **9 of 10 pre-declared checks passed; one was not met.**

| Result | Value |
| --- | --- |
| D, clustered / gradient / shifted | 0.8037 / 0.1962 / 0.8024 |
| SD, clustered / gradient | 0.7293 / 0.1686 |
| xPx, clustered / gradient | 0.8231 / 0.3313 |
| H, clustered / gradient | 0.3083 / 0.0166 |
| Permutation test on clustered D (100 / 250 / 500 permutations) | one-sided upper p = 0.0099 / 0.0040 / 0.0020, observed D 0.8037 against a null mean of about 0.025 |
| Monte Carlo SE of the null mean (100 / 250 / 500) | 1.96e-4 / 1.20e-4 / 8.6e-5 (decreasing) |
| Decomposition, clustered → shifted | change in D −0.00124 = spatial −0.000006 + attribute 0.001246 (identity holds on the absolute difference) |
| Uniform grid | D = 0 and H = 0 exactly; xPx = 0.30 |

**Check not met:** the uniform-grid check required the library's reported `p_value` to be at least 0.10. The library returned `p_value = 0.0` for the uniform grid. The observed D of 0 lies below the null mean of 0.027 because D has an upward bias for small tract populations, so the two-tailed value the library reports flags it. The one-sided upper-tail p for the uniform grid is 1.0, which supports no excess segregation. This is a statistical property of the test on this grid, not an operational failure, and the check stays recorded as not met. The same two-tailed `p_value` of 0.0 also appears for the clustered grid, so it does not by itself distinguish the two cases; the one-sided values above are the informative ones.

Parallel execution: in the 2-slot run, `inference` (11.2 to 32.0 s) and `indices` (12.4 to 21.3 s) overlapped for 8.9 s. `null-control` ran after `inference` on the second slot and did not overlap `indices`. The makespan was 81.2 s versus 100.7 s with one slot, a ratio of 1.24 from a single run of each, and it includes container preparation gaps between activities, so it describes this host and workload only. The result files are identical in both runs (12 of 12 checksums match).

Resources: `inference` and `null-control` averaged about 1.0 CPU core and an observed peak of about 198 MiB. Docker samples every ~10 s, so short activities have a single sample, CPU seconds are estimates and memory peaks are observed values, not true peaks; a CPU estimate of 0 for a single sample means too short to estimate. `aggregate` recorded no memory sample (“not collected”). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope: synthetic 10 × 10 grids with 1,000 residents per tract and one run per profile. The numbers show the behavior of these indices on these layouts and are not estimates for any real city.

## 7. Images and walkthrough

![Synthetic city grids: share of the focal group per tract](assets/urban-grid-choropleths.png)

The three synthetic 10 × 10 cities, one tract per cell, coloured by the focal group's share. The clustered city concentrates the group in its left half (D = 0.80), the gradient city varies it smoothly (D = 0.20) and the uniform city has the same share everywhere (D = 0). They are generated by the workflow and are not real maps.

![Permutation null distribution and Monte Carlo convergence](assets/permutation-convergence.png)

Left: the null distribution of D from 500 permutations of the clustered grid, with the observed D far to the right. Right: the Monte Carlo standard error of the null mean shrinks as permutations increase.

![Shapley decomposition of the change in D](assets/shapley-decomposition.png)

The small change in D between the clustered and shifted grids is almost entirely the attribute component; the spatial component is near zero.

![Workflow DAG and measured 1-slot and 2-slot timelines](assets/dag-and-slot-timeline.png)

The DAG and the measured timelines of the two daemon runs. All figures come from the measured runs; none is illustrative.
