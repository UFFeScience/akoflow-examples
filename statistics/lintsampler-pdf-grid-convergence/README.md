# Sampling 2D densities with lintsampler: grid and tree fidelity, resolution sweep and uniform null

Hub: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1349-lintsampler-pdf-grid-convergence?version=1) · `akoflow://hub/publications/fcb12a2d-1019-447b-b5fd-9e20ce2665b2/versions/1`

## 1. Overview

`lintsampler` draws random samples from any density you can evaluate: it evaluates the density at the corners of cells, picks a cell by its mass, and samples the linear interpolant inside it. Cells can form a regular grid (`DensityGrid`) or an adaptive tree (`DensityTree`). This workflow asks:

1. Do 100,000 samples from a two-peak 2D density recover its mean, covariance and marginal distributions?
2. How does the error fall as the grid gets finer (16, 32, 64, 128 cells per axis) or the tree tolerance gets tighter, in 1D and 2D?
3. On a flat density, do the samplers invent structure that is not there?

All targets are analytic and **synthetic**, with seed `42`; no observational data are used. All scientific criteria fixed in the issue were met. The 1-slot versus 2-slot identity check was **not measured** (section 6).

![Target density, grid samples, tree samples and tree leaves](assets/fig_2d_mixture_sampling.png)

## 2. Provenance and credits

Aneesh P. Naik and Michael S. Petersen, “lintsampler: Easy random sampling via linear interpolation,” *Journal of Open Source Software* 9(102), 6906 (2024), [doi:10.21105/joss.06906](https://doi.org/10.21105/joss.06906). Code: [lintsampler](https://github.com/aneeshnaik/lintsampler), installed from PyPI as `lintsampler==1.0.1`.

This is a method adaptation, not a reproduction of a published table or figure. The targets, the sweep, the null and the criteria come from the source issue. The issue did not fix the 2D mixture parameters, the histogram bins or the tree settings; this workflow chose them and records them in [`benchmark_spec.json`](inputs-synthetic/benchmark_spec.json).

Licenses: `lintsampler` is MIT. The synthetic inputs, results and figures generated here are released under CC0-1.0 / CC-BY-4.0 compatible terms, as declared in the issue.

Issue: [UFFeScience/akoflow-community-explorer#1349](https://github.com/UFFeScience/akoflow-community-explorer/issues/1349).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare` | none | Writes the target densities, reference moments, seed and settings. |
| `mixture-2d` | `prepare` | Samples the 2D mixture with the 128 × 128 grid and the finest tree, computes moments and KS statistics, and repeats each draw to check bit-identity. |
| `resolution-sweep` | `prepare` | Samples the 1D and 2D mixtures at four grid sizes and four tree tolerances; measures L1 and KS errors and runtime. |
| `uniform-null` | `prepare` | Samples the flat density on [-2, 2]² with both samplers. |
| `aggregate` | the three branches | Evaluates the criteria and writes the summary and validation report. |
| `render` | all upstream results | Draws three figures and one animation, and re-emits the result tables in one archive. |

`mixture-2d`, `resolution-sweep` and `uniform-null` are independent branches. Each activity is limited to one CPU and 960 MiB.

![DAG and measured timeline](assets/dag-and-slot-timeline.png)

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/fcb12a2d-1019-447b-b5fd-9e20ce2665b2/versions/1`. The image is rebuilt from the embedded recipe: `python:3.11-slim-bookworm` pinned by digest, `lintsampler` 1.0.1, `numpy` 1.26.4, `scipy` 1.11.4, `matplotlib` 3.7.5.

From a checkout with the AkôFlow daemon API available, run `register-build.sh`, then [`run.sh`](run.sh), which registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml) and [`plan-two-slot.yaml`](plan-two-slot.yaml) (the 2-slot plan was not run). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 logical CPU, about 200 MiB of free memory, and network access for the image build only.

## 5. Inputs and outputs

Inputs, all generated in the first activity:

- **1D mixture** on [-5, 5]: 0.5 N(-1.5, 0.5²) + 0.5 N(1.5, 0.8²).
- **2D mixture** on [-5, 5]²: equal weights, means (-1.5, -1.0) and (1.5, 1.2), covariances [[0.6, 0.3], [0.3, 0.4]] and [[0.5, -0.25], [-0.25, 0.7]].
- **Uniform null** on [-2, 2]²: density 1/16.

Outputs: [`results/`](results/) holds the tables, including [`branch_a_2d_metrics.csv`](results/branch_a_2d_metrics.csv), [`branch_b_convergence.csv`](results/branch_b_convergence.csv), [`branch_c_null_metrics.csv`](results/branch_c_null_metrics.csv), [`summary_metrics.csv`](results/summary_metrics.csv) and [`validation_report.json`](results/validation_report.json). Resource tables: [`activity-metrics.csv`](results/activity-metrics.csv), [`cpu-memory-series.csv`](results/cpu-memory-series.csv) and [`activity-timeline.csv`](results/activity-timeline.csv). Figures are in [`assets/`](assets/) and `outputs/`.

![Error and runtime against resolution](assets/fig_resolution_convergence.png)
![Sampled density and error as the grid is refined](assets/resolution_animation.gif)
![Uniform null](assets/fig_uniform_null_check.png)

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-lintsampler-one-slot-v2`: 6 of 6 activities completed, makespan 97.6 s on one slot. About 45 s of that is activity runtime; the rest is preparation between activities. An earlier run, `-v1`, also completed; it was replaced because a figure title was cut off. **Two or more slots were not measured**, so no speedup is claimed.

| Criterion | Limit | Grid, 128 × 128 | Tree, 394 leaves | Result |
| --- | --- | --- | --- | --- |
| C1 Largest absolute error of the mean | 0.03 | 0.0054 | 0.0090 | **Pass** |
| C1 Relative covariance error (Frobenius) | 0.05 | 0.0028 | 0.0107 | **Pass** |
| C1 Largest marginal KS D | 0.015 | 0.0031 | 0.0069 | **Pass** |
| C3 Null: largest absolute mean | 0.03 | 0.0040 | 0.0056 | **Pass** |
| C3 Null: largest relative variance error | 5% | 0.38% | 0.32% | **Pass** |
| C3 Null: smallest marginal KS p-value | > 0.01 | 0.227 | 0.367 | **Pass** |

| Criterion | L1 at 16 cells | L1 at 128 cells | Ratio (limit 2) | Result |
| --- | --- | --- | --- | --- |
| C2 1D resolution sweep | 0.0807 | 0.0149 | 5.4 | **Pass** |
| C2 2D resolution sweep | 0.1251 | 0.0290 | 4.3 | **Pass** |

**C4 Reproducibility: partly checked.** All metrics are finite, and repeating each 2D mixture draw inside the run gave bit-identical samples. The 1-slot versus 2-slot comparison was not measured.

What the numbers show:

- **Sampling noise hides the gain beyond 64 cells per axis.** At 128 cells, the 2D L1 error (0.0290) is at the level expected from 100,000 exact draws (0.0298). The interpolant alone, without sampling, is at 0.0023.
- **The tree needs fewer cells but has a measurable bias here.** With 394 leaves its 2D L1 error is 0.062, against 0.125 for a 256-cell grid and 0.045 for a 1,024-cell grid. It meets the KS D limit, but its x-marginal KS p-value is 0.00015, so 100,000 samples are enough to tell it from the exact density. No criterion was set on that p-value.
- **The grid was faster for these cheap densities.** Drawing 100,000 2D samples took 0.34 s with the grid and 0.83 s with the tree; building took 0.005 s and 0.55 s. These are single timings.

Resources: the daemon recorded one or two Docker samples per activity. CPU-second estimates of 0.000 mean there were too few samples to measure use, not that no CPU was used. `resolution-sweep` averaged 1.01 cores with an observed peak of 80.8 MiB. Missing memory readings are marked `not collected`.

## 7. Limitations and reuse

- Analytic 1D and 2D targets only. Higher dimensions and expensive densities, where an adaptive tree may pay off, were not tested.
- One seed and one run on one slot; no confidence intervals, 2-slot run or speedup measurement.
- L1 errors depend on the histogram bins (50 in 1D, 25 × 25 in 2D) and on the sample count.
- The grid's interpolant error was computed separately from sampling noise; the tree's was not.
- The tree was refined with `leaf_tol=0.1`; the package default is 0.01, so a default tree would be finer.
- To reuse, edit the targets or settings at the top of [`source/study.py`](source/study.py) and bump the workflow version.
