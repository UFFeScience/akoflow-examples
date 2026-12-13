# Network shortest paths and K-function clustering tests with spaghetti on a synthetic street lattice

Hub v1: [public workflow and run](HUB_URL) · `HUB_URI`

## 1. Overview

Point patterns on streets (crashes, shops, incidents) must be analysed with distances measured along the network, not in a straight line. This workflow uses the PySAL `spaghetti` package on a 10 × 10 orthogonal street lattice with 100 m edges and asks three questions:

1. Do network shortest-path distances match the analytical Manhattan distance, and are they never shorter than the straight-line distance (circuity ≥ 1)?
2. Does the global network K-function, with a 99-permutation Monte Carlo envelope, flag tightly and moderately clustered patterns?
3. Does a pure complete-spatial-randomness (CSR) pattern stay inside the envelope?

All data are generated inside the workflow with seed 42. They are **synthetic**, not real street data. Result: questions 1 and 2 are answered as expected; question 3 is **not met** (see section 6). The page shows the network, the K-function curves and the circuity distribution, plus per-activity CPU and memory CSV files.

## 2. Provenance and credits

James Gaboardi, Sergio Rey and Stefanie Lumnitz, “spaghetti: spatial network analysis in PySAL,” *Journal of Open Source Software* 6(62), 2826 (2021), [doi:10.21105/joss.02826](https://doi.org/10.21105/joss.02826). Code: [pysal/spaghetti](https://github.com/pysal/spaghetti), release 1.7.6, BSD-3-Clause, per the source issue.

What was adapted: the workflow calls `spaghetti.Network`, `snapobservations`, `allneighbordistances` and `GlobalAutoK` on a generated lattice and point patterns. This is a method adaptation for the catalog, not a reproduction of a published table. Synthetic data and figures are produced by this workflow and carry no third-party data terms. Source issue: [UFFeScience/akoflow-community-explorer#1361](https://github.com/UFFeScience/akoflow-community-explorer/issues/1361).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Builds the lattice edges and three 60-point patterns (tight, moderate, CSR), with checksums and package versions. |
| `distances` | `generate` | All-pairs network distances between the 100 nodes; compares with Manhattan distance; computes circuity. |
| `kfunction` | `generate` | Global network K-function with 99 permutations for the tight and moderate patterns. |
| `csr-null` | `generate` | Same K-function test for the CSR pattern plus symmetry and diagonal checks. |
| `aggregate` | the three branches | Evaluates seven pre-declared checks and writes the validation report. |
| `render` | all upstream results | Draws the three figures and packs every result table in one archive. |

`distances`, `kfunction` and `csr-null` are independent and could run concurrently; in the published 1-slot run they ran one after the other. Each activity uses one CPU and a 960 MiB limit; none has network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `HUB_URI`. The image is rebuilt from the embedded recipe: `python:3.11-slim-bookworm` pinned by digest, with `spaghetti` 1.7.6, `numpy` 2.4.6, `geopandas` 1.2.1, `shapely` 2.2.0, `libpysal` 4.14.1, `scipy` 1.17.1 and `matplotlib` 3.11.2.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 logical CPU and about 1 GiB of free memory.

## 5. Inputs and outputs

Inputs: a synthetic 10 × 10 node lattice (180 edges of 100 m) and three patterns of 60 points each, seed 42. Copies and checksums: [`results/lattice-edges.csv`](results/lattice-edges.csv), [`results/patterns.csv`](results/patterns.csv), [`results/datasets.csv`](results/datasets.csv).

Outputs: [`results/`](results/) holds the CSV tables and `validation-report.json`; `outputs/results-bundle.tar.gz` is the archive produced by the run; the figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-spaghetti-one-slot-v1`: 6 of 6 activities completed, makespan 120.7 s. **Only one slot was run; 2+ slot scaling and repeated runs were not measured**, so no speedup or reproducibility-across-runs claim is made.

Scientific checks (6 of 7 passed, [`results/validation.csv`](results/validation.csv)):

| Check | Result |
| --- | --- |
| Exact network distance vs Manhattan | max error 0 m, asymmetry 0 m, diagonal 0 m — passed |
| Circuity ≥ 1 | min 1.000, mean 1.259, max 1.414 (√2) over 9,900 pairs — passed |
| Tight pattern above 95% envelope on ≥ 50% of 20 steps | 95% of steps — passed |
| Peak excess, tight > moderate | 6,747.5 vs 5,102.5 — passed |
| CSR inside the envelope on ≥ 90% of steps | **only 20% of steps inside; 80% above the upper envelope — NOT met** |
| CSR distance matrix symmetric | passed |
| All 180 K values finite | passed |

The unmet criterion is a scientific outcome, not an operational failure; all activities completed. The tight and moderate patterns exceed the envelope at the same rate (95%), so on these data the test does not separate the moderate pattern from CSR by exceedance fraction; only the peak excess ranks them. We did not investigate the cause. One possible explanation, unverified, is that the CSR pattern and the envelope are not drawn from the same sampling model (for example, points sampled uniformly in the plane and snapped to the nearest edge versus the envelope's uniform sampling along edges), which would bias the observed curve upward. Treat the K-function clustering results as exploratory.

Resources: Docker samples about every 10 s, so most activities have a single sample. CPU seconds are estimates from those samples and a single sample means 0 (too short to estimate); `aggregate` has no memory sample (shown as “not collected”). `generate` averaged 0.31 cores with an observed memory of 127 MiB; the other activities observed 35 to 47 MiB. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv). Gaps between activities include container preparation.

Scope: synthetic data, one lattice, 60 points per pattern, one run.

## 7. Images and walkthrough

![Synthetic street lattice and the three point patterns](assets/network-and-patterns.png)

The 10 × 10 lattice with the tight, moderate and CSR patterns. All points are synthetic.

![Network K-function with Monte Carlo CSR envelope](assets/k-function-envelopes.png)

Observed K(r) against the 95% envelope from 99 permutations. Tight and moderate patterns sit above it; the CSR pattern also sits above it at most steps, which is the unmet criterion.

![Circuity of network distances](assets/circuity-distribution.png)

Network versus Euclidean distance for a subsample of node pairs, and the circuity histogram (minimum 1, maximum √2). All figures come from the measured run.
