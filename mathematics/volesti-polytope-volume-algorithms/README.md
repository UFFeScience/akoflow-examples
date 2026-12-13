# Convex polytope volume estimation with volesti: CG, CB and SOB on cubes and simplices

Hub: https://hub.akoflow.com/o/akoflow/community-explorer-issue-1365-volesti-polytope-volume-algorithms?version=1 · `akoflow://hub/publications/2442f6ee-de06-4429-a7ea-62d726e09145/versions/1`

## 1. Overview

Estimating the volume of a convex polytope is hard in high dimension, so randomized Markov chain Monte Carlo (MCMC) algorithms are used. This workflow runs the three volume algorithms of the R package `volesti` (Cooling Gaussians `CG`, Cooling Balls `CB`, Sequence of Balls `SOB`) on synthetic polytopes whose exact volumes are known in closed form, and asks three questions:

1. At dimension 8, how close are `CG`, `CB` and `SOB` to the exact volume of the cube (256) and of the standard simplex (1/8!), over 5 seeds?
2. How does the error and runtime of `CG` change with dimension d = 4, 6, 8, 10 (single seed)?
3. Does uniform hit-and-run sampling of the 2D square [-1,1]^2 give the right volume (4), mean (0), variance (1/3) and stay inside the square?

All inputs are **synthetic and deterministic** (`volesti::gen_cube`, `gen_simplex`, explicit seeds). The pre-declared criterion C2 (CG error at most 0.15 at every dimension) **was not met**: the 6D cube estimate is 18.9 percent high. This is reported as a result, not tuned away (see section 6).

## 2. Provenance and credits

Apostolos Chalkis, Vissarion Fisikopoulos, Marios Papachristou and Elias Tsigaridas, "volesti: A C++ library for sampling and volume computation on convex bodies," *Journal of Open Source Software* 10(108), 7886 (2025), [doi:10.21105/joss.07886](https://doi.org/10.21105/joss.07886). Code: [GeomScale/volesti](https://github.com/GeomScale/volesti), CRAN package `volesti`, licence LGPL-3.

**Version deviation.** The issue names `volesti` 1.1.2-10. This image uses **1.1.2-8**, the version in the pinned CRAN snapshot (`rocker/r-ver:4.4.1` pinned by digest, which fixes the package repository to 2024-10-30), installed as a binary. Compiling 1.1.2-10 from source took about 18 minutes in a local test, so it was not used. Results are for 1.1.2-8 only. `jsonlite` is 1.8.9.

The method is from Emiris and Fisikopoulos (CB/SOB, ACM TOMS 2018), Chalkis, Emiris and Fisikopoulos (CB annealing), and Cousins and Vempala (CG). In this version the algorithm name for Sequence of Balls is `SOB` (the package help writes `SoB`, which the code rejects).

What was adapted: a new batch script (`source/study.R`) calls the public `volume()` and `sample_points()` functions on generated polytopes. This is a method demonstration for catalog purposes, not a reproduction of a table in the paper. No third-party data are used. Issue: [UFFeScience/akoflow-community-explorer#1365](https://github.com/UFFeScience/akoflow-community-explorer/issues/1365).

## 3. Workflow

Six activities, three independent branches after `prepare-polytopes`:

- `prepare-polytopes`: writes the configuration (dimensions, seeds, exact volumes, package version).
- `algorithm-comparison`, `dimension-sweep`, `uniform-null`: the three scientific branches.
- `aggregate-and-validate`: evaluates the acceptance criteria.
- `render-gallery`: draws the figures and a results bundle.

The image is rebuilt from the recipe in [source/](source/) (`source.type: build`, base image pinned by digest). Workflow file: [workflow.yaml](workflow.yaml). Each activity is limited to 1 CPU and 960 MiB.

![DAG and measured timeline](assets/dag-and-slot-timeline.png)

In the one-slot reference run the branches ran one after another, so no overlap was measured.

## 4. Run and import

Import the run from the Hub link above into AkôFlow, or resubmit with [run.sh](run.sh) using [plan-one-slot.yaml](plan-one-slot.yaml) (1 slot, reference). `AKOFLOW_API_TOKEN` must be set in the environment; it is never stored in this repository.

**Not measured:** a 2-slot (or larger) run was not performed. Therefore no parallel speedup is claimed, and the independence of the three branches is a property of the DAG, not a measured overlap.

## 5. Inputs and outputs

Inputs: [inputs-synthetic/](inputs-synthetic/) (`config.json`: dimensions 4, 6, 8, 10; algorithm seeds 101, 202, 303, 404, 505; error parameter 0.1; null seed 2025; 5000 samples). Outputs: [results/](results/) (CSV and JSON tables), `outputs/` (figures and `results-bundle.tar.gz`, attached to the Hub run), [evidence/](evidence/) (run records and build registration).

Key tables: [algo_comparison.csv](results/algo_comparison.csv) (30 estimates), [dim_sweep.csv](results/dim_sweep.csv), [null_samples.csv](results/null_samples.csv), [null_summary.json](results/null_summary.json), [metrics_summary.csv](results/metrics_summary.csv), [validation_report.json](results/validation_report.json).

## 6. Measured results

Criteria were fixed in the issue before execution. Run `community-volesti-one-slot-v3`, 6 of 6 activities completed:

| Criterion | Observed | Tolerance | Result |
|---|---|---|---|
| C1 CG, 8D cube, mean relative error (5 seeds) | 0.083 | 0.15 | pass |
| C1 CG, 8D simplex | 0.102 | 0.15 | pass |
| C1 CB, 8D cube | 0.046 | 0.15 | pass |
| C1 CB, 8D simplex | 0.041 | 0.15 | pass |
| C2 CG dimension sweep, max relative error over d = 4, 6, 8, 10 | **0.189** (6D cube, estimate 76.09 vs 64) | 0.15 | **fail** |
| C3a 2D square volume, relative error | 0.030 (3.882 vs 4) | 0.05 | pass |
| C3b max absolute sample mean | 0.0025 | 0.05 | pass |
| C3c sample variances | 0.327 and 0.336 | in [0.28, 0.39] | pass |
| C3d fraction of samples inside the square | 1.0 | 1 | pass |
| All estimates finite and positive | yes | — | pass |

Scientific reading: C2 uses a single seed per dimension, and the same algorithm and error setting give an error of 0.22 to 0.24 for some seeds at d = 8 (maximum single-seed error, see [metrics_summary.csv](results/metrics_summary.csv)). With error parameter 0.1 the individual `CG` runs are not guaranteed to be within 15 percent, so the failure is consistent with Monte Carlo variance and does not indicate a package defect. The criterion was not adjusted. `SOB` has no declared criterion; as information, its mean relative error is 0.0016 (cube) and 0.0040 (simplex), but it took about 4.0 s and 6.4 s per estimate on average, against 0.006 s for `CB` and 0.03 to 0.07 s for `CG`.

Determinism: the full computation was repeated locally in fresh containers with the same seeds; all scientific tables are byte-identical to the daemon run, with runtime columns excluded ([determinism.csv](results/determinism.csv)).

Operational measurements (one daemon run, reference):

| Profile | Makespan | Slots used |
|---|---|---|
| 1 slot (reference) | 114.3 s | 1 |
| 2 slots | not measured | — |

Resource sampling: the daemon recorded 1 sample for most activities and 5 for `algorithm-comparison` (44.4 CPU seconds estimated, about 1.0 cores, peak 134.9 MiB). Activities with a single sample have no usable CPU value and are written as `not collected`; memory is `not collected` where the sample had no value. All samples are in [cpu-memory-series.csv](results/cpu-memory-series.csv), per-activity values in [activity-metrics.csv](results/activity-metrics.csv) and timings in [activity-timeline.csv](results/activity-timeline.csv).

Limitations: volesti 1.1.2-8 instead of 1.1.2-10; 5 seeds for the algorithm comparison and 1 seed for the dimension sweep; no 2-slot run; a first and a second daemon attempt failed for workflow-definition reasons (a missing file copy in the recipe, then the YAML word `null` parsed as an empty argument) before the reference run `-v3` succeeded.

## 7. Images and walkthrough

![Algorithm comparison](assets/fig1_algorithm_comparison.png)

![Dimension sweep](assets/fig2_dimension_sweep.png)

![Null square samples](assets/fig3_null_square_samples.png)

Reading the figures: the first shows the relative error of each algorithm for every seed at d = 8 (dotted lines are the 0.15 tolerance); the second compares the CG estimate with the exact volume and its runtime as the dimension grows; the third shows the 5000 uniform samples in the square and the marginal of x against the uniform density 0.5.
