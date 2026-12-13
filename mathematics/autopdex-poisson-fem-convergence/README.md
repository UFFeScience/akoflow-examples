# AutoPDEx 2D Poisson finite elements: mesh convergence, diffusivity scaling and zero-source null

Hub v1: [public workflow and run](HUB_URL) · `HUB_URI`

## 1. Overview

AutoPDEx is a JAX-based finite element library with automatic differentiation. This workflow uses it on a manufactured 2D Poisson problem on the unit square with the exact solution sin(πx)·sin(πy) and asks three questions:

1. Does the L2 error fall at the expected second-order rate when the mesh is refined (8, 16, 32 elements per side)?
2. Does the solution scale exactly as 1/κ when the diffusivity κ changes (0.5, 1, 2, 4)?
3. Does a zero source give a zero solution?

All inputs are **synthetic** (a manufactured solution and structured meshes generated in the workflow). They are not measurements. All result tables are CSV files.

## 2. Provenance and credits

Tobias Bode, AutoPDEx (`autopdex==1.2.0` from PyPI), a JAX finite element library. The scientific source is the issue [UFFeScience/akoflow-community-explorer#1366](https://github.com/UFFeScience/akoflow-community-explorer/issues/1366).

What was adapted: a new batch script (`source/study.py`) drives the library on generated meshes. This is a method demonstration for catalog purposes, not a reproduction of a published table.

Licenses: AutoPDEx is AGPL-licensed (as recorded when the issue was selected; check the upstream repository for the current terms). The library is installed from PyPI during image preparation and is not redistributed here. The synthetic inputs carry no third-party data terms.

**Deviation from the issue:** the issue asked for P1 elements on triangles. This workflow uses **Q1 (bilinear) elements on structured quadrilateral meshes**. The convergence rate checked is therefore the Q1 rate, not a P1 triangle result.

## 3. Workflow

Six activities with three parallel branches after mesh generation:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare-meshes` | none | Builds structured quad meshes with 8, 16 and 32 elements per side. |
| `mesh-convergence` | `prepare-meshes` | Solves the Poisson problem on each mesh and computes the L2 error and observed order. |
| `diffusivity-sweep` | `prepare-meshes` | Solves with κ = 0.5, 1, 2, 4 on the 16×16 mesh and checks κ·max|u| is constant. |
| `zero-source-null` | `prepare-meshes` | Solves with a zero source and checks the solution is zero. |
| `aggregate-and-validate` | the three branches | Evaluates the pre-declared criteria and writes a validation report. |
| `render-gallery` | upstream results | Draws the figures and re-emits all result tables in one archive. |

All activities run with one CPU and a 960 MiB limit, without network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `HUB_URI`. The image is rebuilt from the embedded recipe: Python 3.12 on a digest-pinned `python:3.12-slim-bookworm`, `numpy` 2.5.5, `scipy` 1.18.1, `jax`/`jaxlib` 0.12.1, `flax` 0.12.12, `autopdex` 1.2.0, `meshio` 5.3.5 and `matplotlib` 3.11.2.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 logical CPU and about 1 GiB of free memory.

## 5. Inputs and outputs

Inputs: the configuration in [`inputs-synthetic/config.json`](inputs-synthetic/config.json) (domain [0,1]², Gauss-Legendre order 3 per direction, 64-bit floats). Outputs: [`results/`](results/) holds the CSV tables and `validation_report.json`; `outputs/results-bundle.tar.gz` is the archive produced by the run; figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-autopdex-one-slot-v3` (6 of 6 activities completed, makespan 115.8 s). Only 1 slot was measured; **2 or more slots were not measured**.

Scientific checks (all 4 passed, [`results/validation_report.json`](results/validation_report.json)):

| Check | Observed |
| --- | --- |
| L2 error decreases monotonically | 9.60e-3, 2.04e-3, 4.84e-4 (N = 8, 16, 32) |
| Order N=16 to 32 in [1.85, 2.15] | 2.07 (order 8 to 16: 2.24) |
| κ·max\|u\| relative spread ≤ 1e-8 | 0 (κ·max\|u\| = 1.00334 for every κ) |
| Zero-source max\|u\| ≤ 1e-12 | 0 |

Resources: sampled Docker statistics give an observed peak memory of 75 to 207 MiB per activity ([`results/activity-metrics.csv`](results/activity-metrics.csv)). Docker samples every ~10 s, so peaks are observed values, not true peaks; activities with a single sample show CPU seconds 0, meaning too short to estimate. All samples are in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv) and the timeline in [`results/activity-timeline.csv`](results/activity-timeline.csv). Solve times include JAX compilation ([`results/mesh_convergence.csv`](results/mesh_convergence.csv)).

Scope: one run, three meshes, Q1 elements, a smooth manufactured solution. The result does not generalise to other element types or problems.

## 7. Images and walkthrough

![L2 mesh convergence](assets/mesh_convergence.png)

L2 error against mesh size, with the observed second-order slope.

![Diffusivity scaling](assets/diffusivity_scaling.png)

κ·max|u| against κ; the constant value shows the exact 1/κ scaling.

![Poisson solution on the 32x32 mesh](assets/poisson_solution_N32.png)

Computed solution on the finest mesh. All figures come from the measured run.
