# xr_fresh: pixel-wise time-series features, temporal gap interpolation and Kernel PCA on gridded rasters (JOSS 2025)

Hub version: `akoflow://hub/publications/66377d50-e1ff-4172-811d-8f2186e02c95/versions/1` · Public page: [hub.akoflow.com](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1406-xr-fresh-gridded-features?version=1)

## 1. Overview

Satellite and climate products come as stacks of rasters over time: every pixel is a short time series. `xr_fresh` (Mann, JOSS 2025) brings three tools to these stacks through `xarray`/`geowombat`: **tsfresh-style feature extraction per pixel** (minimum, sum, energy, quantiles, change statistics), **per-pixel temporal interpolation** of missing values (linear, nearest, cubic), and **Kernel PCA** that compresses a stack into a few components. This workflow reproduces those three capabilities on CPU, checks each one against an independent reference, and runs the package's own unit tests.

![Pixel-wise feature maps](assets/fig_feature_maps.png)

After one shared preparation step, four **independent parallel branches** run on the same inputs:

| Branch | What it does | Checked against |
|---|---|---|
| `branch-features` | 9 xr_fresh features on the RadT rasters and on a synthetic stack | NumPy/SciPy closed-form values |
| `branch-interpolation` | linear, nearest and cubic gap filling | ground truth of the synthetic stack |
| `branch-kpca` | RBF Kernel PCA with 3 components | shape, grid and finiteness |
| `branch-tests` | upstream `pytest` suite plus a second feature/interpolation pass | byte-level determinism |

**Key result:** all pre-declared criteria pass. Features match the NumPy reference to at most 2.1e-6 absolute error; interpolation keeps observed values exactly (≤ 8.9e-16), fills every gap, and recovers a linear ramp with MAE 2.7e-8; Kernel PCA gives three finite 64×64 bands; the 37 upstream tests pass; a repeated run is byte-identical.

## 2. Provenance and credits

- **Paper and code:** Michael L. Mann (The George Washington University). *xr_fresh: Automated Time Series Feature Extraction for Remote Sensing & Gridded Data.* Journal of Open Source Software (2025). Code [mmann1123/xr_fresh](https://github.com/mmann1123/xr_fresh) at commit `b260853d46981ceb2ceb1562cb2117cbcd33dd49`, MIT license, downloaded during the image build and checked by SHA-256.
- **Data (real):** the rasters bundled in the repository's `tests/data/` (MIT): four monthly mean temperature grids `RadT_tavg_2023{01,02,04,05}.tif` (1613×2313, EPSG:4326) and five `small_missing_*.tif` strips (1613×64) with gaps. SHA-256 of each file is in [`results/manifest.json`](results/manifest.json).
- **Data (synthetic):** a 12×64×64 stack generated in the workflow with `numpy.random.default_rng(42)`, in four vertical regions (constant, linear ramp, sinusoid, Gaussian noise), plus a masked copy with nodata at `(x+y) % 3 == 0` for t = 3, 6, 7. Labelled **synthetic** everywhere; CC0.
- **Workflow implementation:** UFFeScience contributors, for [Community Explorer issue #1406](https://github.com/UFFeScience/akoflow-community-explorer/issues/1406). The branch split and acceptance criteria are AkôFlow choices.

**Deviations:** CPU only; Kernel PCA runs on a 64×64 window of the RadT stack (offset row 0, col 2112) with `n_workers=1` to fit 960 MiB; the image uses pip wheels (GDAL via `rasterio`) instead of the conda-forge stack named in the plan; no GPU/JAX runs.

## 3. Workflow

Seven activities, each in its own container from one image built by the AkôFlow daemon from [`source/Dockerfile`](source/Dockerfile) (`source.type: build`, base `python:3.11-slim` pinned by digest, packages pinned in [`source/requirements.txt`](source/requirements.txt)). All steps are in [`source/study.py`](source/study.py).

1. `prepare`: copies the bundled rasters, records their metadata and hashes, and writes the synthetic stacks.
2. `branch-features`, `branch-interpolation`, `branch-kpca`, `branch-tests` (parallel, each depends only on `prepare`).
3. `validate`: evaluates criteria C1 to C5 and writes `validation_report.json`.
4. `render`: draws the figures and re-emits every result in `results-bundle.tar.gz`.

Each activity is limited to 1 CPU and 960 MiB, with BLAS/OpenMP/Numba threads set to 1.

## 4. Run and import

[`register-build.sh`](register-build.sh) registers the build context; [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Needs Docker and internet during the image build (PyPI, GitHub); none while running. Expect about 15 minutes on 1 slot after the image is built (the upstream test suite takes about 9 of them).

## 5. Inputs and outputs

- Inputs: bundled xr_fresh test rasters and the synthetic stack, listed in [`results/manifest.json`](results/manifest.json).
- [`results/feature_errors.csv`](results/feature_errors.csv) and [`results/features.json`](results/features.json): per-feature errors and grid checks.
- [`results/interpolation_metrics.csv`](results/interpolation_metrics.csv): gaps before/after, preservation error, MAE/RMSE per signal and method.
- [`results/kpca.json`](results/kpca.json), [`results/tests.json`](results/tests.json), [`results/validation_report.json`](results/validation_report.json), [`results/metrics_summary.csv`](results/metrics_summary.csv).
- Measurements: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv), and every CPU/memory sample the daemon observed in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv) (missing values written as `not collected`).
- Artifacts: [`outputs/results-bundle.tar.gz`](outputs/results-bundle.tar.gz) and the figures in [`outputs/`](outputs/); gallery copies in [`assets/`](assets/). Run evidence: [`evidence/`](evidence/).

## 6. Measured results

AkôFlow run `community-xrfresh-one-slot-r2`: 7 of 7 activities completed on 1 slot, makespan 912 s as reported by the daemon. (A first attempt, `r1`, did not finish and was resubmitted unchanged.)

| Activity | Runtime (s) | Samples | Peak observed memory (MiB) |
|---|---:|---:|---:|
| prepare | 12.3 | 1 | 20.2 |
| branch-features | 60.6 | 5 | 939.0 |
| branch-interpolation | 70.6 | 7 | 274.4 |
| branch-kpca | 68.4 | 7 | 1057.8 |
| branch-tests | 569.2 | 53 | 985.9 |
| validate | 4.0 | 1 | 17.2 |
| render | 11.7 | 1 | 41.2 |

Peak memory is the container value the daemon sampled (it includes page cache, so it can exceed the 960 MiB limit without an OOM kill).

Interpolation on the synthetic masked stack (4,098 missing values, all filled):

| Method | MAE ramp | MAE sinusoid | MAE noise | Observed values changed |
|---|---:|---:|---:|---:|
| linear | 2.7e-8 | 0.070 | 0.198 | 0.0 |
| nearest | 0.050 | 0.158 | 0.228 | 0.0 |
| cubic | 2.6e-8 | 0.0047 | 0.269 | 4.4e-16 |

On the real `small_missing` strips all 103,040 gaps were filled by every method (linear 2.5 s, nearest 11.2 s, cubic 33.0 s).

Acceptance criteria (declared on the issue before the run):

| Criterion | Threshold | Observed | Result |
|---|---|---|---|
| C1 synthetic features vs NumPy reference | max abs error ≤ 1e-5 | 2.1e-6 (abs_energy) | pass |
| C2 RadT features keep grid, all finite | 100% | 9/9 features, 100% finite | pass |
| C3a observed values preserved | ≤ 1e-5 | ≤ 8.9e-16 | pass |
| C3b gaps reduced | fewer missing | 4,098 → 0 and 103,040 → 0 | pass |
| C3c linear ramp MAE | ≤ 1e-4 | 2.7e-8 | pass |
| C4 Kernel PCA k = 3, (H, W) kept, finite | yes | 64×64×3, 100% finite | pass |
| C5 determinism between passes | ≤ 1e-6 | 0.0 (byte-identical) | pass |
| Upstream pytest | 0 failures | 37 passed | pass |
| C6 2-slot speedup | — | not measured | not evaluated |

What this shows:

- **Correct features.** The per-pixel statistics agree with a plain NumPy computation to float32 rounding.
- **Safe gap filling.** No observed value moves; linear and cubic recover smooth signals almost exactly, nearest leaves a step error (0.05 on the ramp), and nothing can recover pure noise.
- **Usable compression.** Kernel PCA turns 4 temperature months into 3 finite component maps on the original grid.
- **Scaling not measured.** Only the 1-slot reference run was made; 2+ slots were not measured, so C6 is not evaluated.

## 7. Images and walkthrough

Feature maps for the RadT rasters and the synthetic stack (top of this page). Gap filling on a real `small_missing` pixel series and on the synthetic stack:

![Interpolation comparison](assets/fig_interpolation_comparison.png)

Interpolation error per signal and method:

![Interpolation MAE](assets/fig_interpolation_mae.png)

Kernel PCA components (RadT window and synthetic stack):

![Kernel PCA components](assets/fig_kpca_components.png)

Workflow DAG and the measured 1-slot timeline:

![DAG and slot timeline](assets/dag-and-slot-timeline.png)
