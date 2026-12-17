# Viscous Burgers' equation with skfdiff: exact benchmark, viscosity sweep and linear-diffusion null

Hub: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1341-skfdiff-burgers-viscosity?version=1) · `akoflow://hub/publications/f9a11a49-0b50-48bb-a21d-47dd03b840d4/versions/1`

![Wave steepening at viscosity 0.05, numerical and exact profiles, and error](assets/burgers_benchmark_profile.png)

## 1. Overview

In Burgers' equation, the fast parts of a wave catch up with the slow parts and form a steep front, while viscosity smooths it. It has an exact solution, which makes it a good test for equation solvers. This workflow uses `skfdiff`, which turns an equation written as text into a numerical solver, to ask:

- How closely does it match the exact solution?
- Does the front get steeper as viscosity falls, as it should?
- Does pure diffusion, which has no steepening, stay free of artificial harmonics?

All inputs are **synthetic**.

**Outcome:** every scientific limit fixed in the issue was met, most by a wide margin. Two findings matter for reuse:

- **The fixed end time stops before the hardest part.** At the lowest viscosity (0.01) the front is still steepening at t = 1, where the error is 0.12%. At t = 2 it is 5.0% on the same grid, with false peaks beside the front.
- **The step-error estimate in skfdiff 0.6.0 is wrong for the two methods tested.** It returns nearly the size of the step's own update, at least 700 times the true error here. This workflow uses fixed time steps, so its results do not depend on that estimate.

**The 1-slot versus 2-slot comparison was not measured.**

## 2. Provenance and credits

- Nicolas Cellier and Christian Ruyer-Quil, “scikit-finite-diff, a new tool for PDE solving,” *Journal of Open Source Software* 4(38), 1356 (2019), [doi:10.21105/joss.01356](https://doi.org/10.21105/joss.01356).
- Code: [scikit-fdiff](https://gitlab.com/celliern/scikit-fdiff), version 0.6.0 from [PyPI](https://pypi.org/project/skfdiff/0.6.0/).
- This is a **method adaptation**, not a reproduction of a published table or figure. The cases and criteria come from the source issue and this workflow. skfdiff builds and integrates the equations; the exact solutions are computed separately.
- Licenses: skfdiff is MIT. The issue declares the synthetic data and generated figures compatible with CC0-1.0 / CC-BY-4.0.
- Issue: [UFFeScience/akoflow-community-explorer#1341](https://github.com/UFFeScience/akoflow-community-explorer/issues/1341).

## 3. Workflow

![Workflow DAG and measured one-slot timeline](assets/dag-and-slot-timeline.png)

| Activity | Depends on | What it does |
|---|---|---|
| `generate-inputs` | none | Writes the grid, settings, initial states and exact references. |
| `burgers-benchmark` | `generate-inputs` | Solves a travelling, steepening wave and measures grid and time-step convergence. |
| `viscosity-sweep` | `generate-inputs` | Solves four viscosities and follows the steepest gradient and the energy. |
| `diffusion-null` | `generate-inputs` | Solves pure diffusion, plus Burgers at the same viscosity for contrast. |
| `aggregate` | the three branches | Evaluates the criteria and writes the validation report. |
| `render` | all upstream results | Draws the figures and packs the result files in one archive. |

`burgers-benchmark`, `viscosity-sweep` and `diffusion-null` are independent branches. Each activity declares one CPU and 960 MiB.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/f9a11a49-0b50-48bb-a21d-47dd03b840d4/versions/1`. The image is rebuilt from the embedded recipe: `python:3.10-slim` pinned by digest, with every runtime Python package pinned in [`requirements.txt`](source/requirements.txt).

From a checkout with the AkôFlow daemon API available, run [`register-build.sh`](register-build.sh), then [`run.sh`](run.sh), which registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json).

Prerequisites: Docker, 1 logical CPU, 960 MiB of memory, and network access for the image build only.

Two adjustments make this 2019 package run today; neither changes its equations or methods:

- Its PyPI archive reports the version `0+unknown`, which pip rejects. It is installed by URL with the SHA-256 recorded in the issue.
- It calls `time.clock`, removed in Python 3.8. [`study.py`](source/study.py) points that name to `time.perf_counter`. skfdiff uses it only to time its steps.

## 5. Inputs and outputs

| Input | Value |
|---|---|
| Equation | ∂u/∂t + u ∂u/∂x = ν ∂²u/∂x² (ν is the viscosity), periodic on 0 ≤ x < 2π |
| Grid and time step | 256 points; step 0.01 up to t = 1 |
| Methods | Centered differences, second order; RODASPR time scheme with fixed steps |
| Benchmark | ν = 0.05, starting from 1 + sin x |
| Sweep | ν = 0.01, 0.05, 0.10 and 0.20, starting from sin x |
| Null | Diffusion only, ν = 0.10, starting from sin x |
| Extras, not used in the criteria | Sweep continued to t = 3 on 256 and 1,024 points; 64 to 1,024 points; four time schemes |

Settings are in [`grid_config.json`](inputs-synthetic/grid_config.json); initial states and exact references are in [`initial_conditions.npz`](inputs-synthetic/initial_conditions.npz).

**Exact reference.** The Cole-Hopf solution is evaluated as an integral. It agrees with an independent Fourier-Bessel series within 5.2e-9 for ν of 0.05 and above. At ν = 0.01 the series loses precision, so it was not used as a check there.

**Outputs.** [`results/`](results/) holds:

- Criteria: [`summary_metrics.csv`](results/summary_metrics.csv), [`validation_report.json`](results/validation_report.json).
- Benchmark: [`burgers_benchmark.json`](results/burgers_benchmark.json), [`grid_convergence.csv`](results/grid_convergence.csv), [`time_convergence.csv`](results/time_convergence.csv), [`step_error_estimate.csv`](results/step_error_estimate.csv).
- Sweep: [`viscosity_sweep.csv`](results/viscosity_sweep.csv), [`viscosity_extended.csv`](results/viscosity_extended.csv), [`viscosity_time_series.csv`](results/viscosity_time_series.csv).
- Null: [`diffusion_null.json`](results/diffusion_null.json), [`null_time_series.csv`](results/null_time_series.csv).
- Resources: [`activity-metrics.csv`](results/activity-metrics.csv), [`cpu-memory-series.csv`](results/cpu-memory-series.csv), [`activity-timeline.csv`](results/activity-timeline.csv).

Figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

**Execution:** the installed AkôFlow daemon ran `community-skfdiff-one-slot-v1`: 6 of 6 activities completed, makespan 222.3 s on one slot. **Two or more slots were not measured**, so no speedup is claimed.

| Criterion | Limit | Observed | Result |
|---|---|---:|---|
| Benchmark error at t = 1 (relative L2) | below 1e-2 | 4.5e-4 | Pass |
| Change in total mass | below 1e-4 | below 1e-14 | Pass |
| Steepest gradient rises as ν falls | at every step | 1.82, 2.90, 4.41, 10.48 | Pass |
| Energy falls over time | for every ν | 3% to 37% lost by t = 1 | Pass |
| Null error (relative L2) | below 5e-3 | 5.0e-6 | Pass |
| Null energy in modes 2 and above | below 1e-6 of total | below 1e-30 | Pass |
| Outputs present and finite | all | all | Pass |
| Metrics with 1 and 2 slots recorded | both | 1 slot only | **Not measured** |

![Profiles, steepest gradient and energy for four viscosities](assets/viscosity_sweep_steepening.png)

The dotted vertical line marks t = 1, where the criteria are evaluated.

**What happens after t = 1** (relative L2 error against the exact solution):

| ν | 256 points, t = 1 | 256 points, t = 2 | 1,024 points, t = 2 | Time of steepest front (exact) |
|---:|---:|---:|---:|---:|
| 0.01 | 0.12% | **5.0%** | 0.18% | 1.60 |
| 0.05 | 0.031% | 0.25% | 0.015% | 1.72 |
| 0.10 | 0.018% | 0.079% | 0.005% | 1.62 |
| 0.20 | 0.011% | 0.028% | 0.002% | 1.17 |

- At ν = 0.01 the exact gradient reaches 48.4, against 10.9 at t = 1. The front then spans only about two cells of the 256-point grid.
- The numerical solution overshoots the initial maximum of 1 by up to 0.18, which the exact solution cannot do. On 1,024 points there is no overshoot.
- **The steepest gradient alone hides this problem:** on 256 points its highest value over the whole run is 48.3, within 0.3% of the exact one.

![Front at t = 2, grid convergence and time-step convergence](assets/resolution_limits.png)

**Where the error comes from.** Halving the grid spacing divides the benchmark error by about four, as expected from second-order differences. At 256 points the grid accounts for nearly all of it: RODASPR with a step of 0.01 adds far less.

**Time schemes.** Measured with fixed steps against a much finer step on the same grid. At a step of 0.0125 the time error is 1.1e-2 for Theta in its default form (implicit Euler), 7.0e-5 for ROS2, 3.0e-6 for ROS3PRL and 6.4e-8 for RODASPR. With Theta, time error would therefore dominate the result.

**Step-error estimate.** skfdiff can choose its own time step from an internal error estimate. For one first step of the benchmark:

| Scheme | Step | Estimated error | True error | Largest change in u |
|---|---:|---:|---:|---:|
| ROS3PRL | 0.1 | 0.132 | 1.8e-4 | 0.132 |
| ROS3PRL | 0.0125 | 0.0165 | 5.1e-8 | 0.0165 |
| RODASPR | 0.1 | 0.132 | 3.3e-6 | 0.132 |
| RODASPR | 0.0125 | 0.0165 | 2.2e-9 | 0.0165 |

The estimate follows the change in u, not the error. In the source, the comparison solution is built from the already updated state instead of the state before the step, which explains this. The error is on the safe side, because it forces steps smaller than needed, but the tolerance does not mean what it says. The cost of this in adaptive runs was not measured.

![Amplitude decay, profiles and Fourier modes for diffusion and Burgers](assets/linear_diffusion_null_check.png)

**Null control.** Diffusion keeps a pure sine wave and decays at the expected rate (0.099995 against 0.1). At the same viscosity, Burgers moves 14% of the energy to higher modes, so the test does detect steepening when it exists.

**Resources:** each activity ran for 1.4 to 86.8 s. `burgers-benchmark` (6 Docker samples) averaged 1.0 CPU core and `viscosity-sweep` (9 samples) averaged 0.9. The other activities have one sample each, too few to estimate CPU use; their 0.000 CPU values do not mean that no CPU was used. Sampled memory reached 137 MiB, while the programs themselves recorded a peak of 171 MiB. Missing memory readings are marked `not collected`. All scientific files match an earlier container test byte for byte.

## 7. Limitations and reuse

- The criteria stop at t = 1, before the steepest moment for every viscosity tested. They do not validate 256 points for a fully formed front at ν = 0.01.
- Total mass and energy are easy tests here: centered differences conserve mass on a periodic grid by construction, so that result says little about accuracy.
- The null starts from a single sine wave, which the discrete diffusion operator preserves exactly. It checks for spurious harmonics, not for accuracy on complex shapes.
- Only one equation in one dimension was tested, with periodic boundaries and smooth initial states. The package's upwind scheme was not used: in the prototype it failed with the pinned SymPy version.
- The step-error finding covers version 0.6.0 and the two schemes listed, for one starting state.
- One run on one slot; no 2-slot run or repeated timing.
- To reuse, edit the settings at the top of [`source/study.py`](source/study.py) and bump the workflow version. For thin fronts, refine the grid and check for overshoot.
