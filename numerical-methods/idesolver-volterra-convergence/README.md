# Volterra integro-differential equations with IDESolver: accuracy, grid and relaxation sweep, zero-kernel null

Hub: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1314-idesolver-volterra-convergence?version=1) · `akoflow://hub/publications/f2d134c6-a36d-446e-9694-bea9cef492e7/versions/1`

## 1. Overview

`IDESolver` solves equations in which the derivative of `y` depends on an integral of `y` itself. It guesses a solution, solves the equation with that guess inside the integral, mixes the old and new guesses, and repeats until they agree. This workflow asks:

1. How close does it get to exact solutions with its default solver settings?
2. How do grid size and the mixing (smoothing) factor change accuracy and iteration count?
3. With the integral switched off, does it return the solution of the plain differential equation?

All problems are analytic, deterministic and **synthetic**; no observational data are used.

**Outcome:** the accuracy limits were met with a wide margin. **Two limits fixed in the issue were not met:** the error does not fall as the grid is refined from 50 to 400 points, and the zero-kernel case takes 6 iterations instead of at most 3. Section 6 explains both.

![Numerical and exact solutions with their errors](assets/volterra_baseline_and_null.png)

## 2. Provenance and credits

Joshua T. Karpel, “IDESolver: a general purpose integro-differential equation solver,” *Journal of Open Source Software* 3(21), 542 (2018), [doi:10.21105/joss.00542](https://doi.org/10.21105/joss.00542). Code: [idesolver](https://github.com/JoshKarpel/idesolver), installed from PyPI as `idesolver==1.1.0`.

The equations, the sweep, the null and the criteria come from the source issue. This is a check against exact solutions, not a reproduction of a published table or figure. The coarse-grid diagnostic was added by this workflow.

Licenses: `idesolver` is GPL-3.0. The synthetic inputs, results and figures generated here are released under CC0-1.0 / CC-BY-4.0 compatible terms, as declared in the issue.

Issue: [UFFeScience/akoflow-community-explorer#1314](https://github.com/UFFeScience/akoflow-community-explorer/issues/1314).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare` | none | Writes the equations, grids, tolerances and smoothing factors. |
| `volterra-baseline` | `prepare` | Solves the cosine and sine problems at N = 200, records each iteration, and repeats each solve to check bit-identity. |
| `grid-relaxation-sweep` | `prepare` | Solves the cosine problem on four grids with three smoothing factors, then runs the coarse-grid diagnostic. |
| `zero-kernel-null` | `prepare` | Solves the problem with the integral multiplied by zero. |
| `aggregate` | the three branches | Computes convergence orders, evaluates the criteria and writes the validation report. |
| `render` | all upstream results | Draws the figures and re-emits the result tables in one archive. |

`volterra-baseline`, `grid-relaxation-sweep` and `zero-kernel-null` are independent branches. Each activity is limited to one CPU and 960 MiB.

![DAG and measured timeline](assets/dag-and-slot-timeline.png)

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/f2d134c6-a36d-446e-9694-bea9cef492e7/versions/1`. The image is rebuilt from the embedded recipe: `python:3.11-slim-bookworm` pinned by digest, `idesolver` 1.1.0, `numpy` 1.26.4, `scipy` 1.11.4, `matplotlib` 3.7.5. Keep `numpy` below 2: `idesolver` 1.1.0 uses `np.ComplexWarning`, which numpy 2 removed.

From a checkout with the AkôFlow daemon API available, run [`register-build.sh`](register-build.sh), then [`run.sh`](run.sh), which registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 logical CPU, about 200 MiB of free memory, and network access for the image build only.

## 5. Inputs and outputs

Inputs, generated in the first activity and stored in [`benchmark_spec.json`](inputs-synthetic/benchmark_spec.json), all on x in [0, 1]:

| Problem | Equation | Exact solution |
| --- | --- | --- |
| Cosine | y' = -∫₀ˣ y dt, y(0) = 1 | cos(x) |
| Sine | y' = 1 - ∫₀ˣ y dt, y(0) = 0 | sin(x) |
| Zero-kernel null | y' = -y + c ∫₀ˣ y dt, y(0) = 1, c = 0 | exp(-x) |

Outputs: [`results/`](results/) holds the tables, including [`baseline_metrics.csv`](results/baseline_metrics.csv), [`sweep_metrics.csv`](results/sweep_metrics.csv), [`diagnostic_coarse_grids.csv`](results/diagnostic_coarse_grids.csv), [`null_metrics.csv`](results/null_metrics.csv), [`metrics_summary.csv`](results/metrics_summary.csv) and [`validation_report.json`](results/validation_report.json). Resource tables: [`activity-metrics.csv`](results/activity-metrics.csv), [`cpu-memory-series.csv`](results/cpu-memory-series.csv) and [`activity-timeline.csv`](results/activity-timeline.csv). Figures are in [`assets/`](assets/) and `outputs/`.

![Error against grid spacing](assets/grid_convergence_loglog.png)
![Error against iteration for three smoothing factors](assets/relaxation_iteration_history.png)

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-idesolver-one-slot-v1`: 6 of 6 activities completed, makespan 377.2 s on one slot. The sweep took 298.5 s of that, mostly for the added diagnostic. **Two or more slots were not measured**, so no speedup is claimed.

| Criterion | Limit | Measured | Result |
| --- | --- | --- | --- |
| C1 Cosine, N = 200: largest error | 1e-4 | 1.32e-7 | **Pass** |
| C1 Cosine, N = 200: final global error | 1e-7 | 6.8e-9 | **Pass** |
| C2 Error falls at every step from N = 50 to 400 | strictly decreasing | 1.318e-7 to 1.322e-7, slightly rising | **Not met** |
| C2 Observed convergence order | at least 1.5 | -0.001 | **Not met** |
| C3 Null: largest error against exp(-x) | 1e-5 | 7.4e-8 | **Pass** |
| C3 Null: iterations | at most 3 | 6 | **Not met** |
| C4 Outputs present, finite metrics | all | all | **Pass** |
| C4 1-slot versus 2-slot time and memory | recorded | not measured | **Not measured** |

The sine problem, reported without its own criterion, has a largest error of 6.1e-8. C2 gives the same outcome for all three smoothing factors.

What the numbers show:

- **Why C2 was not met: the error was already at the solver tolerance.** With the default tolerance of 1e-8 for the inner solvers, the error stays at 1.3e-7 on every grid from 50 to 400 points. A probe run before the workflow had shown this; the criterion was kept unchanged.
- **The grid error appears on coarse grids (diagnostic, not a criterion).** From 6 to 41 points, linear interpolation shows order 2.0. Cubic interpolation with a tolerance of 1e-11 shows a fitted order of 4.9, falling from 3.1e-6 to 1.4e-10.
- **Why C3 needed 6 iterations: the stopping rule, not accuracy.** The first guess is already within 7.9e-8 of exp(-x). The global error is a sum over all grid points, starts at 5.2e-7 and roughly halves per iteration with smoothing 0.5, so it needs 6 iterations to pass 1e-8.
- **A smaller smoothing factor converged faster here.** At N = 200, factors 0.3, 0.5 and 0.7 took 16, 27 and 51 iterations and reached the same accuracy.
- **Linear interpolation was slow.** Each linear solve took 57 to 70 s, against about 1 s for the default cubic solves at N = 200, and raised 124 to 690 Python warnings. Their types were not recorded. These are single timings.

Repeating each baseline solve inside the run gave bit-identical solutions, and all solutions match an earlier container test of the same code bit for bit.

Resources: `grid-relaxation-sweep` averaged 1.00 core over 28 Docker samples, with an observed peak of 42.9 MiB. The other activities have one sample each, too few to estimate CPU use, so their 0.000 values do not mean that no CPU was used. Missing memory readings are marked `not collected`. The largest process memory reported by the scripts in the solver stages was 71.5 MiB.

## 7. Limitations and reuse

- Three linear problems with a constant kernel on [0, 1]. Nonlinear equations, varying kernels and systems were not tested.
- One run on one slot; no 2-slot run or repeated timing.
- The two diagnostic series use different tolerances, so compare their orders, not their run times.
- For finer accuracy, tighten `ode_atol`, `ode_rtol`, `int_atol` and `int_rtol` before adding grid points.
- To reuse, edit the settings at the top of [`source/study.py`](source/study.py) and bump the workflow version.
