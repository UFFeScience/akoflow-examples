# Block-diagram closed-loop simulation, damping-and-gain sweep and equilibrium null with SimuPy

Hub v1: [public workflow and run](HUB_URL) · `HUB_URI`

## 1. Overview

`SimuPy` is a Python framework for building dynamical systems and interconnecting them in block diagrams. This workflow connects a second-order plant, x'' + 2ζωₙx' + ωₙ²x = u (ωₙ = 2 rad/s), to a proportional controller u = Kp(1 − x) in a `BlockDiagram` and asks: (A) does SimuPy reproduce the exact closed-loop step response (baseline ζ = 0.3, Kp = 2, 15 s)? (B) how do overshoot, settling time and steady-state error depend on ζ ∈ {0.1, 0.3, 0.7, 1.0, 1.5} and Kp ∈ {0.5, 1, 2, 4}? (C) does an unforced system at equilibrium stay at rest and does an undamped oscillator conserve energy? All parameters are **synthetic** and deterministic.

**Main findings.** Integration accuracy is excellent: the baseline trajectory differs from the exact (matrix-exponential) solution by at most 1.2e-12 and the sweep by at most 1.3e-11 (dopri5, rtol 1e-8, atol 1e-10); the equilibrium stays at exactly 0 and the oscillator's relative energy drift is 7.1e-11 over 20 s. Overshoot decreases monotonically with ζ at every Kp. Two pre-declared checks are **not met**, for reasons that are properties of the specification rather than of the simulator: with proportional feedback the closed-loop damping is ζωₙ/√(ωₙ²+Kp), so ζ = 1.0 still overshoots for Kp > 0 (0.014 % at Kp 0.5 up to 4.3 % at Kp 4); and at ζ = 0.1 the response is not settled at t = 15 s, so the error read at the horizon differs from ωₙ²/(ωₙ²+Kp) by 3.2e-3 to 6.6e-3 (limit 1e-3).

## 2. Provenance and credits

Benjamin W. L. Margolis, “SimuPy: A Python framework for modeling and simulating dynamical systems,” *Journal of Open Source Software* 2(17), 396 (2017), [doi:10.21105/joss.00396](https://doi.org/10.21105/joss.00396). Software: [simupy/simupy](https://github.com/simupy/simupy), version 1.1.2 (BSD-2-Clause), installed from the PyPI wheel (SHA-256 `7a6bed0c…78ae`, checked at build time); the issue also cites commit `1c2c43af…`, which I did not compare with the wheel. This is a **method adaptation**: the paper's aerospace and pendulum examples are not run.

Image: digest-pinned `python:3.11-slim-bookworm` with simupy 1.1.2, numpy 1.26.4 (simupy 1.1.2 does not import under numpy 2), scipy 1.13.1 and matplotlib 3.9.2 (freeze in `/opt/pip-freeze.txt`). Tables and figures are generated here under CC-BY-4.0; scripts MIT.

Issue: [UFFeScience/akoflow-community-explorer#1360](https://github.com/UFFeScience/akoflow-community-explorer/issues/1360).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes the scenario parameters, integrator settings, package versions and the closed-loop damping of every grid point. |
| `baseline` | `generate` | Simulates ζ = 0.3, Kp = 2 in a SimuPy `BlockDiagram` and compares x and x' with the exact solution at every integrator step. |
| `sweep` | `generate` | Runs the 20-case (ζ, Kp) grid; overshoot, 2 % settling time, error at 15 s, error against the exact solution. |
| `equilibrium` | `generate` | Unforced system at x = x' = 0 (15 s) and undamped oscillator ζ = 0, Kp = 0, x(0) = 1 (20 s, energy ½x'² + ½ωₙ²x²). |
| `aggregate` | `generate` and the three branches | Evaluates the pre-declared checks. |
| `render` | all upstream results | Draws the figures and re-emits all results in one archive. |

`baseline`, `sweep` and `equilibrium` are independent branches. Each activity has 1 CPU, a 960 MiB limit, one thread and no network access. No random numbers are used. Overshoot is measured against the analytical steady state Kp/(ωₙ²+Kp).

Deviations from the issue text: the nonlinear pendulum case from the open question was not added; criterion 4's 1-slot versus 2-slot equality was not evaluated (see section 6).

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `HUB_URI`; the image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)), which downloads simupy and its dependencies from PyPI at build time. From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight (`AKOFLOW_SUBMIT=1` submits). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Needs Docker, about 1 GiB of memory and about 1 GiB of disk.

## 5. Inputs and outputs

No inputs to download. Outputs in [`results/`](results/): `scenarios.json`, `scenario-grid.csv`, `baseline_summary.json`, `baseline_trajectory_error.csv`, `damping_gain_sweep.csv`, `equilibrium_null_diagnostics.csv`, `undamped_energy_series.csv` (every 10th step) and `validation_report.json`. `outputs/results-bundle.tar.gz` is the archive produced by the run; figures are in [`assets/`](assets/).

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-simupy-one-slot-r1`: 6 of 6 activities completed, makespan 97.6 s. **Only one slot was measured; runs with 2 or more slots were not made**, so there is no speedup or 1-slot-versus-2-slot equality result.

| Check | Result |
| --- | --- |
| C1 max \|x_sim − x_exact\| ≤ 1e-4 and \|x(15) − Kp/(ωₙ²+Kp)\| ≤ 1e-4 (baseline) | **met.** 1.2e-12 and 2.9e-5. |
| C2a Overshoot non-increasing in ζ | **met** for all four Kp. |
| C2b Zero overshoot for ζ ≥ 1.0 | **not met.** ζ = 1.0 gives 0.014 %, 0.187 %, 1.18 %, 4.32 % for Kp = 0.5, 1, 2, 4; ζ = 1.5 gives 0 %. Expected from the closed-loop damping ζωₙ/√(ωₙ²+Kp) < 1; a scientific result, not a simulator error. |
| C2c Steady-state error within 1e-3 of ωₙ²/(ωₙ²+Kp), all 20 cases | **not met** for the four ζ = 0.1 cases (3.2e-3 to 6.6e-3 at t = 15 s; the response is still decaying). The other 16 are within 1e-3. |
| C3 Equilibrium norm ≤ 1e-10; energy drift ≤ 1e-4 | **met.** 0 and 7.1e-11. |
| C4 Artifacts non-empty | met; the 1-slot/2-slot part was not evaluated. |

Supplementary: baseline overshoot is 45.2 % (simulation and exact agree to 1e-10 %). At fixed ζ the overshoot grows with Kp (ζ = 0.3: 39.6, 41.7, 45.2, 50.6 % for Kp 0.5 to 4) because the effective damping falls. The settling time at ζ = 0.1 is at or beyond the horizon (not settled for Kp = 0.5).

Resources: only `sweep` ran long enough for a CPU estimate (3 samples, about 20.8 CPU s, 1.0 core, 36.6 MiB observed); other activities took 1.4 to 9.9 s with one sample or none ("not collected" for `aggregate` memory). Observed memory values are samples, not peaks. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Limitations: one run; linear plant only; no 2-slot or larger run; the wheel was not compared with the cited git commit; the exact solution is computed with scipy's matrix exponential.

## 7. Images and walkthrough

![Closed-loop baseline](assets/fig1_closed_loop_step_baseline.png)

Simulated and exact step response (left) and pointwise error against the 1e-4 limit (right).

![Damping and gain sweep](assets/fig2_damping_gain_sweep.png)

Step responses for five damping ratios at Kp = 2, overshoot against ζ for each Kp, and the error at 15 s against the formula.

![Equilibrium null and energy](assets/fig3_equilibrium_null_and_energy.png)

Phase portrait of the undamped oscillator and its relative energy drift (limit 1e-4).

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured timeline of the single daemon run. All figures come from the measured run.
