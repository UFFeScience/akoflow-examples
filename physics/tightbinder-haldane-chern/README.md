# Haldane Chern insulator with tightbinder: mass sweep, trivial nulls and a check of the Chern-number routine

Hub: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1343-tightbinder-haldane-chern?version=1) · `akoflow://hub/publications/581ce9e5-4009-499f-b118-01903d502723/versions/1`

## 1. Overview

The Haldane model describes electrons on a honeycomb lattice. Depending on one parameter, the mass `M`, it is either an ordinary insulator or a topological one that conducts along its edges. An integer, the Chern number `C`, tells them apart: |C| = 1 is topological and C = 0 is ordinary. The change happens at a known critical mass, `Mc = 3√3 t2`, where the energy gap closes. This workflow uses the Python package tightbinder to ask:

1. Is |C| = 1 well below the critical mass?
2. Is C = 0 for two ordinary insulators?
3. Does the gap close, and C change, at the critical mass?

The model is **synthetic** and deterministic: no measured data and no random numbers.

**Outcome:** the answer depends on how C is computed from the package's Hamiltonian.

- With an independent link method, all the Chern and gap criteria **passed**.
- With the package's own `calculate_chern_number`, **criterion 1 and the topological half of criterion 3 failed**: it returned about 0.02 where the exact value is 1. Section 6 shows why.
- The 1-slot against 2-slot comparison in criterion 5 was not measured.

![Bands and Berry curvature of the topological case and the two trivial nulls](assets/haldane_bands_berry.png)

## 2. Provenance and credits

Alejandro José Uría-Álvarez and Juan José Palacios, “tightbinder: A Python package for semi-empirical tight-binding models of crystalline and disordered solids,” *Journal of Open Source Software* 9(94), 5810 (2024), [doi:10.21105/joss.05810](https://doi.org/10.21105/joss.05810). Code: [alejandrojuria/tightbinder](https://github.com/alejandrojuria/tightbinder), installed from PyPI as `tightbinder==0.2.2`.

The model parameters, the sweep, the null and the criteria come from the source issue. Results are checked against the known analytic properties of the Haldane model, not against a figure in the paper. This workflow added the link method, the second null (`t2 = 0`), the starting-point scan and the phase diagram.

Licenses: tightbinder is GPL-3.0. As declared in the issue, outputs and figures are CC-BY-4.0.

Issue: [UFFeScience/akoflow-community-explorer#1343](https://github.com/UFFeScience/akoflow-community-explorer/issues/1343).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare` | none | Writes the model specification used by every branch. |
| `topological-benchmark` | `prepare` | Computes bands, Berry curvature and C at 0.2 Mc, repeats the calculation, then runs the starting-point scan and the package's own test case. |
| `mass-sweep` | `prepare` | Computes gap and C at five masses, then a phase diagram over mass and flux phase. |
| `trivial-null` | `prepare` | Does the same for two ordinary insulators: 2 Mc, and `t2 = 0` with the same mass. |
| `aggregate` | the three branches | Evaluates the criteria for each way of computing C. |
| `render` | all upstream results | Draws the figures and packs the result tables in one archive. |

`topological-benchmark`, `mass-sweep` and `trivial-null` are independent branches. Each activity is limited to one CPU and 960 MiB.

![DAG and measured timeline](assets/dag-and-slot-timeline.png)

C is computed in three ways from the same package Hamiltonian:

- **Package estimate:** `calculate_wannier_centre_flow` followed by `calculate_chern_number`.
- **Link estimate:** the Fukui-Hatsugai-Suzuki sum of Berry flux over a 30 × 30 mesh, implemented in [`source/study.py`](source/study.py).
- **Winding:** the number of full turns made by the package's Wannier-centre flow, used as a cross-check.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/581ce9e5-4009-499f-b118-01903d502723/versions/1`. The image is rebuilt from the embedded recipe: `python:3.11-slim-bookworm` pinned by digest, `tightbinder` 0.2.2, `numpy` 2.4.6, `scipy` 1.17.1, `matplotlib` 3.8.4, with every other package pinned in [`source/requirements.txt`](source/requirements.txt). Keep the matplotlib pin: tightbinder 0.2.2 imports `matplotlib.cm.get_cmap`, and the import failed with matplotlib 3.11.2.

From a checkout with the AkôFlow daemon API available, run [`register-build.sh`](register-build.sh), then [`run.sh`](run.sh), which registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 logical CPU, about 200 MiB of free memory, and network access for the image build only.

## 5. Inputs and outputs

The only input is [`model_spec.json`](inputs-synthetic/model_spec.json), written by `prepare`:

| Item | Value |
| --- | --- |
| Hopping | t1 = 1.0 (nearest neighbours), t2 = 0.2 (next-nearest) |
| Flux phase φ | π/2 |
| Critical mass Mc | 3√3 t2 ≈ 1.0392 |
| Masses in the sweep | 0.2, 0.6, 1.0, 1.4 and 1.8 times Mc |
| Nulls | M = 2 Mc with t2 = 0.2; the same M with t2 = 0 |
| Mesh | 30 × 30 for Berry flux and gap; the gap also includes the exact K and K' points |
| Band path | Γ, K, M, K', Γ, with 150 points |
| Wannier flow | 30 steps, 50 points per path, mesh refinement on |

Outputs, in [`results/`](results/): [`benchmark_metrics.csv`](results/benchmark_metrics.csv), [`benchmark_bands.csv`](results/benchmark_bands.csv), [`benchmark_berry.csv`](results/benchmark_berry.csv), [`benchmark_flow.csv`](results/benchmark_flow.csv), [`mass_sweep.csv`](results/mass_sweep.csv), [`null_metrics.csv`](results/null_metrics.csv), [`null_bands.csv`](results/null_bands.csv), [`null_berry.csv`](results/null_berry.csv), [`diagnostic_start_offset.csv`](results/diagnostic_start_offset.csv), [`package_test_control.csv`](results/package_test_control.csv), [`diagnostic_phase_map.csv`](results/diagnostic_phase_map.csv), [`summary_metrics.csv`](results/summary_metrics.csv) and [`validation_report.json`](results/validation_report.json). Resource tables: [`activity-metrics.csv`](results/activity-metrics.csv), [`cpu-memory-series.csv`](results/cpu-memory-series.csv) and [`activity-timeline.csv`](results/activity-timeline.csv). Figures are in [`assets/`](assets/) and `outputs/`.

![Direct gap and Chern number against mass](assets/phase_transition_sweep.png)
![Wannier-centre flows and the package estimate against the starting point](assets/package_estimator_diagnostic.png)
![Chern number over flux phase and mass, with the analytic boundary](assets/haldane_phase_diagram.png)

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-haldane-one-slot-v1`: 6 of 6 activities completed, makespan 299.8 s on one slot. **Two or more slots were not measured**, so no speedup is claimed.

| Criterion | Limit | Link estimate | Package estimate |
| --- | --- | --- | --- |
| C1 \|C\| at 0.2 Mc | within 0.05 of 1 | 1.0000, **Pass** | 0.0195, **Fail** |
| C2 \|C\| for the nulls (2 Mc; t2 = 0) | at most 0.05 | below 1e-15 for both, **Pass** | 0.0030 and 0.0000, **Pass** |
| C3 \|C\| at 0.2 and 0.6 Mc | at least 0.95 | 1.0000 and 1.0000, **Pass** | 0.0195 and 0.0145, **Fail** |
| C3 \|C\| at 1.4 and 1.8 Mc | at most 0.05 | below 1e-15 for both, **Pass** | 0.0055 and 0.0035, **Pass** |

| Criterion that does not use C | Limit | Measured | Result |
| --- | --- | --- | --- |
| C2 Direct gap of the nulls | above 0.5 t1 | 2.078 and 4.157 | **Pass** |
| C3 Gap at Mc | below 0.05 t1, smallest of the sweep | 9e-16 | **Pass** |
| C4 Outputs present, finite metrics | all | all | **Pass** |
| C5 1-slot and 2-slot results agree; speedup | within 1e-10; shown | not measured | **Not measured** |

What the numbers show:

- **The model is right; the final step of the package estimate is not general.** The winding of the package's own Wannier flow is one full turn in the topological cases and zero in the trivial ones, in agreement with the link estimate.
- **Why the package estimate misses the turn.** `calculate_chern_number` subtracts the Wannier centre near the end of the flow from the one at the start, halves the result and replaces negative values with 0. Centres wrap around at ±1, so a full turn ends next to where it began and the difference is almost zero. It sees the turn only if the flow starts just before the wrap and moves in the direction that gives a positive difference.
- **The package's own test is such a case.** Its `AgarwalaChern(m=-1)` model starts at the wrap, and this workflow reproduces the expected 0.9805.
- **The starting point decides the answer.** For φ = π/2, none of 125 starting points gave a value near 1; the largest was 0.025. For φ = -π/2, none of 60 evenly spaced points did, but 4 of 65 in a finer scan gave 0.981, all between offsets 0.454 and 0.460. The winding was one full turn in all 250 cases.
- **A low package value is therefore not evidence of a trivial phase.** The package passes the null tests, but it gives similar values in the topological phase.
- **The phase diagram matches theory.** The link estimate agreed with the analytic boundary |M| = 3√3 t2 |sin φ| at all 1,268 points off the boundary, on a coarser 12 × 12 mesh. Three points exactly on it were excluded, because C is undefined where the gap closes.
- **The `t2 = 0` null cancels by symmetry.** Its Berry curvature is not zero, but values at opposite momenta cancel to a relative 5e-14.

The link estimate has C = -1 for φ = π/2, while the winding has +1. The sign depends on the orientation convention; the criteria use |C|.

The scientific tables match an earlier container test of the same code byte for byte, and the repeated benchmark inside the run was identical.

Resources: `topological-benchmark` averaged 1.00 core over 15 Docker samples with an observed peak of 66.8 MiB; `mass-sweep` averaged 1.00 core over 5 samples with a peak of 62.5 MiB. The other activities have one sample each, too few to estimate CPU use, so their 0.000 values do not mean that no CPU was used. Missing memory readings are marked `not collected`. The largest process memory recorded in the collected stage files was 93.8 MiB. The timeline includes 41 s between `prepare` and the next activity.

## 7. Limitations and reuse

- The finding about `calculate_chern_number` covers version 0.2.2, the Haldane model and the settings above. It was not reported upstream by this workflow.
- To get C from this package, count the turns of the Wannier flow or use the link method, rather than relying on that single value.
- Only a clean, infinite, two-band crystal was tested. Edge states, disorder and the package's other models are not covered, except the one test case.
- At Mc the computed C is recorded but has no physical meaning.
- One run on one slot; no 2-slot run or repeated timing.
- To reuse, edit the settings at the top of [`source/study.py`](source/study.py) and bump the workflow version.
