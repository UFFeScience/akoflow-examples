# Particle beam phase-space analysis with ParticlePhaseSpace on synthetic ensembles

Hub: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1359-particle-phase-space-twiss-sweep?version=1) · `akoflow://hub/publications/22166985-8cdf-4870-a3b8-a6fcef4cc313/versions/1`

## 1. Overview

A particle beam is described by its 6D phase space (position, momentum, particle type). Two standard summaries are the RMS geometric emittance and the Twiss parameters (β, α) of the (x, x′) plane. This workflow uses the `ParticlePhaseSpace` package to ask:

1. Does the package recover the analytical Twiss parameters and emittance of a synthetic mixed electron/photon Gaussian beam (20,000 particles) within 5%, with exact particle-type counts?
2. Does emittance scale linearly with angular divergence (2, 5, 10, 20 mrad), and does the share of electrons inside a ±5% energy window fall as the relative energy spread grows (1%, 5%, 15%)?
3. Does a collimated monoenergetic pencil beam have zero emittance, and does a 45° rigid rotation preserve kinetic energy and particle counts?

All data are generated inside the workflow with seed `20261210`. They are **synthetic**, not Monte Carlo or measured beam data. The page shows three figures; all result tables are CSV files. **One pre-declared criterion (C3, the energy-drift part) was not met**; see section 6.

## 2. Provenance and credits

Brendan Whelan and Leo Esnault, “ParticlePhaseSpace: A python package for streamlined import, analysis, and export of particle phase space data,” *Journal of Open Source Software* 8(89), 5375 (2023), [doi:10.21105/joss.05375](https://doi.org/10.21105/joss.05375). Code: [ParticlePhaseSpace](https://github.com/bwheelz36/ParticlePhaseSpace), installed from PyPI as `ParticlePhaseSpace==0.8.0`.

What was adapted: the JOSS paper imports Monte Carlo files (TOPAS/Geant4). This workflow instead builds deterministic synthetic ensembles and feeds them to the package's `PhaseSpace` and `DataLoaders` classes. It is a method adaptation, not a reproduction of a published table.

Licenses: `ParticlePhaseSpace` is GPL-3.0; the workflow scripts only call the installed package and do not redistribute it. The paper is CC BY 4.0 (JOSS). The synthetic data and figures generated here are released under CC-BY-4.0, as declared in the source issue.

Issue: [UFFeScience/akoflow-community-explorer#1359](https://github.com/UFFeScience/akoflow-community-explorer/issues/1359).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes nine synthetic ensembles of 20,000 particles (baseline, 4 divergences, 3 energy spreads, pencil beam) and the analytical ground truth. |
| `twiss` | `generate` | Loads the baseline into `PhaseSpace`, computes Twiss β, α and RMS emittance per particle type, and filters by type. |
| `sweep` | `generate` | Runs the divergence sweep (emittance) and the energy-spread sweep (±5% window transmission). |
| `nullctl` | `generate` | Evaluates the pencil-beam emittance and the 45° rotation invariance. |
| `validate` | the three branches | Evaluates criteria C1 to C4 and writes `validation_report.json`. |
| `render` | all upstream results | Draws three figures and re-emits all results in one archive, because intermediate workspaces are released. |

`twiss`, `sweep` and `nullctl` are independent branches. Each activity uses one CPU and 960 MiB, with no network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/22166985-8cdf-4870-a3b8-a6fcef4cc313/versions/1`. The image is rebuilt from the embedded recipe: `python:3.12-slim-bookworm` pinned by digest, `ParticlePhaseSpace` 0.8.0, `numpy` 2.5.5, `scipy` 1.18.1, `pandas` 2.3.3, `matplotlib` 3.11.2, `topas2numpy` 0.2.0.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml) (the 2-slot plan was not run). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 4 logical CPUs, about 1 GiB of free memory.

## 5. Inputs and outputs

Inputs: generated in the first activity. 70% electrons and 30% photons, Gaussian x and y with σ = 1.5 mm, kinetic energy 6.0 MeV, baseline σx′ = 5 mrad with an x–x′ correlation of 0.4 mrad/mm (analytical ε = 7.5 mm·mrad, β = 300 mm/rad, α = −0.12). Ground truth: [`results/ground_truth.json`](results/ground_truth.json).

Outputs: [`results/`](results/) holds the CSV tables, JSON summaries and the validation report; `outputs/results-bundle.tar.gz` is the archive produced by the run; figures are in [`assets/`](assets/) and `outputs/`. Resource tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

![Phase space](assets/fig1_phase_space_twiss_ellipse.png)
![Sweeps](assets/fig2_divergence_energy_sweep.png)
![Null and rotation](assets/fig3_null_and_rotation_invariance.png)

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-pps-one-slot-v1`: 6 of 6 activities completed, makespan 122.0 s on one slot. **Two or more slots were not measured**, so no speedup is claimed, and the issue criterion on 1-slot versus 2-slot equality was not tested. Determinism by repeated runs was not measured either.

| Criterion | Result |
| --- | --- |
| C1 Twiss recovery (≤ 5%) and exact counts | **Pass.** Electrons: ε error 0.50%, β error 0.09%; photons: ε error 1.35%, β error 0.76%; counts 14,000 and 6,000 exact. |
| C2 Sweeps | **Pass.** Emittance 3.05, 7.50, 14.98, 29.75 mm·mrad for 2, 5, 10, 20 mrad (monotonic, r = 0.999997). Transmission 1.000, 0.681, 0.258 for 1%, 5%, 15% (monotonic; Gaussian expectation 1.000, 0.683, 0.261). |
| C3 Null and rotation | **Not met.** Pencil-beam emittance 0.0 mm·mrad and counts preserved, but the energy drift is 0.0101 MeV against the limit of 1e-9 MeV. |
| C4 Artifacts | **Pass.** All PNG, CSV and JSON files exist and are non-empty. |

About C3: the electron mean kinetic energy "before" the rotation is 5.98986 MeV and "after" is 6.0 MeV, while the generated pencil beam is nominally 6 MeV. This looks like a method mismatch (how kinetic energy is derived from momentum before the rotation, against the nominal value) and was not investigated further. It is reported as a scientific result; the tolerance was not changed. It is not an operational failure.

Resources: the daemon recorded one Docker sample per activity (short activities), so the CPU-second estimates are 0.0 and each activity has a single memory sample of 19 to 42 MiB; the analysis activities reported a resident peak of 162 to 167 MiB internally. [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv) lists every observed sample; anything absent is `not collected`.

## 7. Limitations and reuse

- Synthetic data only; Gaussian beams, no space-charge or Monte Carlo transport.
- One run on one slot; no repetitions, no 2-slot or speedup measurement.
- C3 energy-drift criterion not met (0.0101 MeV against 1e-9 MeV).
- The issue's proposed "fig4 DAG and slot benchmark" figure was not produced.
- To reuse, change the seed, particle count or sweep grids in [`source/study.py`](source/study.py) and bump the workflow version.
