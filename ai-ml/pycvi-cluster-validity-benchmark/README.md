# PyCVI internal Cluster Validity Indices on concentric circles and UCR time series

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1393-pycvi-cluster-validity-benchmark?version=1) · `akoflow://hub/publications/cc6638bf-ba9d-4b56-ad5b-0d9d8bb04278/versions/1`

## 1. Overview

Clustering groups data without labels, so someone has to pick the number of groups `k`. **Internal Cluster Validity Indices (CVIs)** are scores that try to pick `k` using only the data. This workflow tests how well 12 of them (plus the Inertia and Diameter baselines) find the true `k`, using [PyCVI](https://github.com/nglm/pycvi):

- **Static, non-convex data**: `zelnik1`, three concentric rings (`k_true = 3`), clustered with **KMeans** and with **single-linkage agglomerative** clustering.
- **Time series**: UCR `Trace` (four classes, 99 series of length 275), clustered with **TimeSeriesKMeans using the Move-Split-Merge (MSM) elastic distance** and with plain **Euclidean KMeans**.

The true clustering quality is measured with the **Variation of Information (VI)** against the known labels (0 = identical partitions). All data are **real, public benchmark data** packaged in PyCVI; no synthetic data is used. The page shows the VI curves, the `k` picked by every CVI in every scenario, the clusterings themselves and the measured 1-slot timeline; all tables are downloadable CSV files.

## 2. Provenance and credits

Natacha Galmiche, “PyCVI: A Python package for internal Cluster Validity Indices, compatible with time-series data,” *Journal of Open Source Software* 9(102): 6841, 2024. DOI [10.21105/joss.06841](https://doi.org/10.21105/joss.06841). Software archive: [10.5281/zenodo.13838192](https://doi.org/10.5281/zenodo.13838192). Code: [nglm/pycvi](https://github.com/nglm/pycvi) at commit `01a78ae6a47763097d14445f33e9e14021cfe66b` (includes the December 2026 Silhouette and Davies-Bouldin fixes made after PyPI `0.0.13`). Reference: `examples/full_example/full_example.py` and `output-full_example.txt`.

Data: `pycvi/datasets/Barton/zelnik1_*.csv` (from the Barton clustering benchmark, `deric/clustering-benchmark`) and `pycvi/datasets/UCR/Trace_*.csv` (UCR Time Series Classification Archive, Dau et al., 2018). SHA-256 values are recorded at runtime in [`results/dataset_manifest.json`](results/dataset_manifest.json) (for example `zelnik1_data.csv` `896ea70b…7b74`, `Trace_data.csv` `366a8a86…6396`).

What was adapted: `random_state=42` is passed to KMeans and TimeSeriesKMeans (the upstream script sets none); data are standardised with `StandardScaler`; `k` = 0 to 9; MSM uses `window = 0.2`, as upstream.

Licenses and terms:

- Code and packaged datasets: MIT (`LICENSE.txt`, © 2023 Natacha Galmiche).
- Upstream data archives: the Barton and UCR archives ship **no standalone SPDX license file** inside `pycvi/datasets/`; they are widely used for research and are redistributed here only as packaged in the MIT-licensed PyCVI. This is a declared provenance limitation.
- Paper: CC BY 4.0. Figures and tables here were produced by this workflow.

Issue: [UFFeScience/akoflow-community-explorer#1393](https://github.com/UFFeScience/akoflow-community-explorer/issues/1393).

## 3. Workflow

Six activities; the four scenario branches are independent:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare-datasets` | none | Loads `zelnik1` and `Trace` from PyCVI, checks shapes, labels and finiteness, writes hashes. |
| `eval-barton-kmeans` | `prepare-datasets` | KMeans on `zelnik1`, k = 0..9, VI and all CVIs. |
| `eval-barton-agglomerative` | `prepare-datasets` | Single-linkage agglomerative clustering on `zelnik1`. |
| `eval-ucr-tskmeans-msm` | `prepare-datasets` | aeon TimeSeriesKMeans (MSM, window 0.2) on `Trace`, CVIs with `ts_dist=True`. |
| `eval-ucr-kmeans-euclidean` | `prepare-datasets` | Euclidean KMeans on `Trace`. |
| `aggregate-and-validate` | the four branches | Builds `cvi_summary.csv`, `vi_curves.csv`, the figures, checks the pre-declared criteria and bundles the results. |

The issue proposed separate aggregate and validate steps; they are merged into one activity here. Each activity runs with one CPU and a 960 MiB limit, offline, single-threaded (`OMP_NUM_THREADS=1`, `NUMBA_NUM_THREADS=1`), without Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/cc6638bf-ba9d-4b56-ad5b-0d9d8bb04278/versions/1`. The image is rebuilt from the embedded recipe: digest-pinned `python:3.11-slim-bookworm`, `numpy` 2.2.6, `scipy` 1.17.1, `scikit-learn` 1.9.1, `pandas` 3.1.2, `numba` 0.68.1, `llvmlite` 0.50.0, `aeon` 1.7.0, `matplotlib` 3.10.8 and PyCVI from the pinned commit archive (checked by SHA-256).

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 to 4 logical CPUs and about 1 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Inputs: `zelnik1`, 299 points in 2-D, 3 classes (61 / 139 / 99); `Trace`, 99 univariate series of length 275, 4 classes (25 / 21 / 22 / 31).

Outputs: [`results/`](results/) holds `cvi_summary.csv` (scenario, CVI, selected `k`, correct, VI at the selected `k`, seconds, error), `vi_curves.csv`, `scenario_*.json` (all CVI values per `k`), `dataset_manifest.json`, `validation_report.json` and the execution tables. Everything is also inside `outputs/results-bundle.tar.gz` (the archive produced by the run). Figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-pycvi-one-slot-v1` with 6 of 6 activities completed and a makespan of 2,086 s. This is the published reference run.

VI against the truth ([`results/vi_curves.csv`](results/vi_curves.csv)), compared with the upstream reference output:

| Scenario | VI observed | VI reference |
| --- | --- | --- |
| zelnik1 + KMeans, k = 3 | 2.517 | 2.523 |
| zelnik1 + single linkage, k = 3 | **0.000** | 0.000 |
| Trace + TimeSeriesKMeans MSM, k = 2 / k = 4 | 0.986 / 1.952 | 0.9863 / 1.9524 |
| Trace + Euclidean KMeans, k = 2 / k = 4 | 0.986 / 1.952 | 0.9863 / 1.9524 |

Criteria fixed before execution ([`results/validation_report.json`](results/validation_report.json)):

| Criterion | Result | Observed |
| --- | --- | --- |
| C1: single linkage VI(3) ≤ 0.01 and KMeans VI(3) ≥ 1.50 | **passed** | 0.000 vs 2.517 |
| C2: ≥ 10 of 12 core CVIs miss k = 3 on the rings with single linkage | **passed** | 12 of 12 miss |
| C3: Trace, finite VI in [0, 4], ≥ 10 of 12 CVIs valid or `SelectionError`, VI(2) ≤ 1.20 | **passed** | both branches: 12 of 12, VI(2) = 0.986 |
| C4: all files present, `passed: true`, no missing CVI entries | **passed** | 11 files, 0 missing entries |
| C5: 1-slot vs 2-slot makespan | **not measured** | only the 1-slot reference run was executed |

Observations:

- The paper's main point is reproduced: single linkage recovers the rings exactly (VI = 0), yet **none** of the 12 centroid-based CVIs picks `k = 3`; Hartigan, GapStatistic and ScoreFunction pick 1, Silhouette, SDbw and Dunn pick 2, CH, MB and XB* pick 8, SD, XB and DB pick 9.
- With KMeans on the rings every CVI is also wrong, but there KMeans itself cannot separate the rings (VI = 2.52 at `k = 3`).
- On `Trace`, most CVIs pick `k = 2`, which is also where VI is lowest (0.986); only SD and Diameter pick the true `k = 4` with MSM. GapStatistic raised a `SelectionError` in both time-series branches and SDbw in the Euclidean branch (all CVI values infinite), matching the kind of errors in the upstream output.
- MSM and Euclidean KMeans gave identical VI at `k = 2` and `k = 4` here, as in the reference output; they differ at other `k`.

Resources: on one slot the branches ran one after another. The MSM branch dominated: **1,943 s**, against the issue's estimate of about 136 s (single-threaded on one 960 MiB slot; the CVI computations with `ts_dist=True` took 24 to 443 s each, on top of 627 s of clustering). The other branches took 7 to 22 s. CPU seconds are estimates from Docker samples taken about every 10 s; observed peak memory per activity was 35 to 556 MiB (sampled, not true peaks; the two short single-sample branches show a CPU estimate of 0, which means too few samples, not zero work). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope and limitations: two datasets, one seed, one run. 2-slot or larger runs were **not measured**, so no parallel speedup is reported (with one 1,943 s branch, the possible speedup is small anyway). Determinism across repeated runs was not measured.

## 7. Images and walkthrough

![VI curves and k selected by each CVI](assets/fig_vi_comparison.png)

Left: VI against the truth for each `k` and scenario (lower is better). Right: the `k` picked by each CVI; ✓ marks the true `k`, blank cells are `SelectionError`.

![zelnik1 with single-linkage agglomerative clustering](assets/fig_barton_agglomerative.png)

The rings recovered exactly by single linkage, with the CVI choices that still miss `k = 3`.

![zelnik1 with KMeans](assets/fig_barton_kmeans.png)

KMeans cuts the rings into wedges; VI stays high for every `k`.

![Trace with TimeSeriesKMeans MSM](assets/fig_ucr_tskmeans_msm.png)

UCR `Trace` series clustered with the MSM elastic distance.

![Trace with Euclidean KMeans](assets/fig_ucr_kmeans_euclidean.png)

The same series clustered with Euclidean KMeans.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG with four independent branches, and the measured 1-slot timeline, dominated by the MSM branch. All figures come from the measured run; none is illustrative.
