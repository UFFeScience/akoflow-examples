# Multi-solver comparison, regular-grid discretization sweep and convex quadratic null with iwopy

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1370-iwopy-solver-grid-null) · `akoflow://hub/publications/f37cbe06-2ab9-48a6-9ca4-1553c050d287/versions/1`

## 1. Overview

`iwopy` is a Python package for defining an optimization problem once and solving it with several back ends. This workflow checks three things on analytical problems whose exact optimum is known: (A) how close the iwopy-native SLSQP, the iwopy-native GG (grid-gradient) optimizer and the scipy back end get to the optimum of a Rosenbrock problem; (B) how the error of the best point of a regular grid (`DiscretizeRegGrid`) shrinks as the grid is refined from 11 to 81 points per axis; (C) whether a strictly convex quadratic is solved exactly and gives the same optimum when a constant 100 is added to the objective. All data are synthetic and deterministic.

**Main findings.** SLSQP and the scipy back end reach the Rosenbrock optimum to 2.3e-4 and 1.5e-4 and solve the convex null to better than 4e-9, so all four pre-declared checks pass. The GG optimizer reports success on Rosenbrock but stops at (1.37, 1.88), 0.96 away from the optimum, after 601,423 objective evaluations; the issue's criteria did not require GG, so this is reported as a supplementary result.

## 2. Provenance and credits

Jonas Schulte, “IWOPY: Fraunhofer IWES optimization tools in Python,” *Journal of Open Source Software* 9(102), 6014 (2024), [doi:10.21105/joss.06014](https://doi.org/10.21105/joss.06014). Software: [FraunhoferIWES/iwopy](https://github.com/FraunhoferIWES/iwopy), version 1.0.0 (MIT), installed from the PyPI wheel (SHA-256 `ce6276b2…11b1`, checked at build time); the issue also cites commit `5d2acf76…`, which I did not compare with the wheel. This is a **method adaptation**, not a reproduction of a figure of the paper: the paper's wind-farm use case is not run.

Image: digest-pinned `python:3.11-slim-bookworm` with iwopy 1.0.0, matplotlib 3.11.2 and scipy 1.17.1 (the full freeze is written to `/opt/pip-freeze.txt` in the image). Data, tables and figures are generated here under CC-BY-4.0; scripts MIT.

Issue: [UFFeScience/akoflow-community-explorer#1370](https://github.com/UFFeScience/akoflow-community-explorer/issues/1370).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes the problem specifications, bounds, starting points, analytical optima and package versions. |
| `solvers` | `generate` | Solves Rosenbrock (bounds [-2, 2]², start (-1.2, 1.0), optimum (1, 1)) with SLSQP, GG and the scipy SLSQP back end, all through `LocalFD` central differences (step 1e-6); repeats SLSQP once to test determinism. |
| `grid` | `generate` | For N = 11, 21, 41, 81 points per axis builds `DiscretizeRegGrid` on (x-0.37)² + (y-0.61)² over [0, 1]², finds the best grid point and also runs SLSQP on the grid wrapper. |
| `convex` | `generate` | Solves ‖v − v*‖² in 3 variables (v* = (0.3, −0.7, 1.1), bounds [−5, 5]) and the same function + 100 with the three solvers. |
| `aggregate` | `generate` and the three branches | Evaluates the pre-declared checks and writes `validation-report.json`. |
| `render` | all upstream results | Draws the figures and re-emits all result files in one archive. |

`solvers`, `grid` and `convex` are independent branches. Each activity has 1 CPU, a 960 MiB limit, a single thread and no network access. No random numbers are used (the seed 42 is only recorded).

Deviations from the issue text: the Rosenbrock problem has box bounds only (no extra linear constraint) and is 2-dimensional only; the grid objective is on [0, 1]² so that the `√2/80` bound of the issue applies; the grid "discrete optimum" is the best point of the iwopy grid evaluated exhaustively; the `compare_slot_profiles` activity of the issue was not built because 2-slot runs were not made.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/f37cbe06-2ab9-48a6-9ca4-1553c050d287/versions/1`; the image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)), which downloads iwopy and its dependencies from PyPI at build time. From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight (`AKOFLOW_SUBMIT=1` submits). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Needs Docker, about 1 GiB of memory and about 1 GiB of disk.

## 5. Inputs and outputs

No inputs to download. Specifications: [`results/problem-specs.csv`](results/problem-specs.csv) and [`results/generator.json`](results/generator.json). Outputs in [`results/`](results/): `solver-comparison.csv`, `solver-determinism.json`, `grid-discretization-sweep.csv`, `convex-null.csv`, `shift-invariance.csv` and `validation-report.json`. `outputs/results-bundle.tar.gz` is the archive produced by the run; figures are in [`assets/`](assets/).

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-iwopy-one-slot-r1`: 6 of 6 activities completed, makespan 85.3 s. **Only one slot was measured; runs with 2 or more slots were not made**, so there is no speedup or cross-slot determinism result, and the issue's 2-slot criterion was not evaluated. The determinism check done is a repeat of SLSQP inside one run (identical).

| Check | Result |
| --- | --- |
| C1 SLSQP and scipy back end: distance to (1, 1) ≤ 1e-3 and objective ≤ 1e-5 | **met.** SLSQP 2.3e-4 (objective 1.2e-8, 180 evaluations); scipy 1.5e-4 (1.5e-8, 186 evaluations). |
| C2 Grid error non-increasing over N = 11, 21, 41, 81 and error(81) ≤ √2/80 = 0.0177 | **met.** 0.0316, 0.0224, 0.0112, 0.0056. The grids are nested, so the best-point error cannot increase. |
| C3 Convex null: distance ≤ 1e-6 and shift deviation ≤ 1e-6 | **met.** SLSQP 1.4e-8 / 1.6e-8 (deviation 3.8e-9); scipy 5.4e-11 / 3.8e-9 (3.7e-9). |
| C4 SLSQP repeat identical, result tables non-empty | met. |

Supplementary, not part of the criteria: GG reports `success=True` on Rosenbrock but ends at (1.371, 1.880), distance 0.955, objective 0.138, using 601,423 objective evaluations in 9.7 s (a 1e-6 minimum step with at most 3,000 iterations; I did not tune it further, so this is a result for this setting only). On the convex null GG reaches distance 7e-9 and 2.8e-8 (shift deviation 3.5e-8), but needs about 34,000 evaluations against 47 for SLSQP. SLSQP run on the `DiscretizeRegGrid` wrapper stops 0.012 from the continuous minimum for N = 41 and N = 81, i.e. the finite-difference gradient on the grid, not the grid resolution, limits it beyond N = 41; the best grid point itself keeps improving.

Resources: only `solvers` ran long enough for a CPU estimate (2 samples, about 11.2 CPU s, 1.0 core, observed memory 72 MiB); the other activities took 1.4 to 8.3 s, got one sample or fewer, and show 0 CPU seconds (too short to estimate) or "not collected". Observed memory values are samples, not peaks. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Limitations: one run, no 2-slot or larger run; 2-dimensional Rosenbrock without a constraint; one smooth grid objective; GG tuned only once; the wheel was not compared with the cited git commit.

## 7. Images and walkthrough

![Solver comparison](assets/solver-comparison.png)

Left: distance of each solver to the Rosenbrock optimum (limit 1e-3 dashed); right: objective evaluations. The GG bar is far above the limit.

![Grid sweep and convex null](assets/grid-sweep-and-convex-null.png)

Left: error of the best grid point and of SLSQP on the grid wrapper against grid size, with the half-cell diagonal and the √2/80 criterion. Right: distance to the optimum for the convex null with and without the +100 shift (limit 1e-6).

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured timeline of the single daemon run. All figures come from the measured run.
