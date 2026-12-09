# Driven qubit and cavity dynamics with QuTiP

This workflow compares three dimensionless quantum-optics models. It asks how damping changes a driven qubit, how a coherent field produces collapse and revival, and whether integrating a driven cavity–qubit system converges to its direct steady state. All initial states and Hamiltonians are synthetic. There are no observational datasets or external inputs.

## Authors and reference

J. R. Johansson, P. D. Nation, and Franco Nori (2013), “QuTiP 2: A Python framework for the dynamics of open quantum systems,” *Computer Physics Communications* 184(4), 1234–1240. [DOI 10.1016/j.cpc.2012.11.019](https://doi.org/10.1016/j.cpc.2012.11.019). This is a method adaptation using [QuTiP 5.3.1](https://pypi.org/project/qutip/5.3.1/), not an exact reproduction of the paper. QuTiP is distributed under the [BSD-3-Clause license](https://github.com/qutip/qutip/blob/v5.3.1/LICENSE.txt).

## Workflow

The first activity freezes a manifest. Three independent branches run in parallel, followed by a report of the proposed numerical checks.

| Branch | Inputs | What to look for |
| --- | --- | --- |
| Rabi | Ground-state qubit, Ω = 2π, relaxation 0.15 and dephasing 0.08 | Excited population oscillates with a shrinking envelope. The solver also checks trace, Hermiticity and positivity. |
| Jaynes–Cummings | Excited qubit, coherent field α = 2, 25 Fock levels, g = π | Several photon-number components first dephase, then partially rephase. The plotted analytic reference uses the same truncated Poisson weights. |
| Driven cavity–qubit | 10 Fock levels, κ = 0.5, qubit loss 0.1, coupling and drive 0.1 | Scan 21 cavity detunings and compare direct steady state with time integration at zero detuning. This is cavity occupancy, not a direct measurement of a qubit lifetime. |

Generate the portable definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow using the Docker runtime. The image recipe and pinned Python base are included. The activities require no network access at runtime.

## Measured results

Run `qutip-four-slot-v1` completed all five activities.

![Damped Rabi oscillations against an undamped reference](assets/rabi.png)

The late/early oscillation amplitude ratio was **0.160**. Maximum trace error was **2.22e-16** and the minimum density-matrix eigenvalue was **0**.

![Jaynes–Cummings atomic inversion and analytic reference](assets/jc.png)

The shaded windows are the proposed collapse and revival intervals. Their maximum absolute inversion was **0.571** and **0.485**, respectively. The analytic reference and QuTiP differed by at most **1.47e-07**. The maximum excitation-number drift was **8.48e-07**.


![Animated trace of the simulated atomic inversion](assets/jc.gif)

![Cavity detuning sweep and convergence to steady state](assets/purcell.png)

The largest cavity occupation was at detuning **0**. The center/edge photon ratio was **50.31**, and the direct and long-time on-resonance results differed by **2.65e-15 photons**.

Checks not met at the proposed thresholds: jc_conservation, jc_collapse. No second scheduling profile was run.
