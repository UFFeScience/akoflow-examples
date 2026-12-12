# Cantilever mesh convergence, load linearity and zero-load null with LowLevelFEM.jl

Hub: [public workflow and run](HUB_URL) · `HUB_URI`

## 1. Overview

This workflow uses the explicit matrix-level finite element API of LowLevelFEM.jl (Julia) on a 2D plane-strain cantilever (length 10, height 1, E = 200000, ν = 0.3, clamped on the left edge, vertical traction on the right edge) and asks three questions:

1. How do the tip deflection and the strain energy converge under four structured mesh refinements (10×1, 20×2, 40×4, 80×8 elements)?
2. Does the assembled linear system scale exactly with the load (u(c·f) = c·u(f), U(c·f) = c²·U(f)) for c = 0.5, 1, 2, 4?
3. Does a zero load give exactly zero displacement, stress and strain energy?

No dataset is used. The meshes are generated inside the workflow with Gmsh, bundled in the Julia package, so there are no input data and no data terms. All numbers are computed, not measured. The page shows the convergence curve, the load-scaling check, a deformed-beam summary, and the measured 1-slot and 2-slot timelines. All result tables are downloadable CSV files.

## 2. Provenance and credits

Balázs Pere, “LowLevelFEM.jl: A lightweight finite element toolbox in Julia,” *Journal of Open Source Software* 11(123), 10096 (2026), [doi:10.21105/joss.10096](https://doi.org/10.21105/joss.10096). Upstream code: [perebalazs/LowLevelFEM.jl](https://github.com/perebalazs/LowLevelFEM.jl), release v1.20.1; archive [10.5281/zenodo.17073982](https://doi.org/10.5281/zenodo.17073982).

What was adapted: the workflow calls the package meshing, assembly and solve functions from a new batch script, without the graphical post-processor. This is a method adaptation for catalog purposes, not a reproduction of a table from the paper.

Licenses: LowLevelFEM.jl is MIT-licensed (verified on GitHub in the source issue); the paper is CC BY 4.0 (JOSS). Julia packages are downloaded during image preparation and are not redistributed here. Figures are newly generated.

Issue: [UFFeScience/akoflow-community-explorer#1378](https://github.com/UFFeScience/akoflow-community-explorer/issues/1378).

## 3. Workflow

Six activities form three independent branches after the specification step:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare-specs` | none | Writes the material, mesh-level, load-factor and zero-load specifications as CSV. |
| `mesh-convergence` | `prepare-specs` | Meshes four levels, assembles K and f, solves u, records tip deflection, strain energy U, external work ½fᵀu, residual and peak stress. |
| `load-linearity` | `prepare-specs` | On the 40×4 mesh, solves four load factors and compares displacement and energy ratios. |
| `zero-load-null` | `prepare-specs` | Solves the same mesh with zero load. |
| `aggregate-validate` | the three branches | Evaluates the pre-declared criteria and writes `validation_report.json` and `metrics_summary.csv`. |
| `render-figures` | all upstream results | Draws the figures and re-emits the result tables in one archive. |

Intermediate files move through the AkôFlow execution workspace. The three branches are independent and can run concurrently. All activities use one CPU and 960 MiB, and none has network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from `HUB_URI`. The image is rebuilt from the embedded recipe: Julia 1.12 and Python 3.12 on digest-pinned base images, LowLevelFEM 1.20.1 precompiled at build time, `numpy` 2.2.6 and `matplotlib` 3.10.8. Run the 1-slot plan for the reference measurement or the 2-slot plan to place two branches on separate slots.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit and `AKOFLOW_PROFILE=two-slot` for the 2-slot plan. Source and recipe: [`source/`](source/). Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 4 logical CPUs and about 1 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Inputs: none external. Parameters: E = 200000, ν = 0.3, plane strain, length 10, height 1 (consistent unitless units), unit-magnitude vertical traction, mesh levels 10×1, 20×2, 40×4, 80×8 (44 to 1,458 degrees of freedom). Specifications: [`results/specs-material.csv`](results/specs-material.csv), [`results/specs-mesh.csv`](results/specs-mesh.csv), [`results/specs-linearity.csv`](results/specs-linearity.csv), [`results/specs-null.csv`](results/specs-null.csv).

Outputs: [`results/`](results/) holds the CSV tables and the validation report; `outputs/results-bundle.tar.gz` is the archive produced by the run; figures are in [`assets/`](assets/) and `outputs/`. [`results/determinism.csv`](results/determinism.csv) compares checksums between the two runs.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-lowlevelfem-one-slot-r3` (6 of 6 activities completed, makespan 103.9 s) and `community-lowlevelfem-two-slot-r3` (6 of 6 completed, makespan 83.4 s). The 1-slot run is the reference and is the published run. Earlier iterations were development runs.

Scientific checks (4 of 5 pre-declared criteria passed, [`results/validation_report.json`](results/validation_report.json)):

| Check | Result |
| --- | --- |
| A1 energy/work identity, ≤ 1e-10 | passed, worst relative residual 6.3e-12 |
| A2 monotone increase of U and tip deflection | passed on all four levels |
| A3 change between the two finest meshes ≤ 2 % | **not met**: U changes 2.74 %, tip deflection 2.74 % |
| B load scaling, ≤ 1e-10 | passed, deviation 0 |
| C zero-load null, ≤ 1e-12 | passed, exact zeros |

Convergence ([`results/mesh-convergence.csv`](results/mesh-convergence.csv)):

| Level | Mesh | DOFs | Tip \|u_y\| | Strain energy U |
| --- | --- | --- | --- | --- |
| 1 | 10×1 | 44 | 0.011657 | 0.0058283 |
| 2 | 20×2 | 126 | 0.015927 | 0.0079635 |
| 3 | 40×4 | 410 | 0.017615 | 0.0088077 |
| 4 | 80×8 | 1,458 | 0.018111 | 0.0090558 |

The A3 criterion was fixed before execution and is reported as a scientific result, not as an operational failure: the sequence is still converging from below at the finest level, as expected for a displacement-based formulation, but the 2 % threshold was not reached with these four levels. For orientation, the finest tip deflection is 0.9951 of the Euler–Bernoulli value 0.0182 computed with the plane-strain modulus E/(1−ν²) (a beam-theory reference, not a declared criterion).

The load-scaling and null controls are exact because the solver is linear: displacement and energy ratios minus one are 0 for all four factors, and the zero-load case returns exact zeros. These controls confirm that the linear system is consistent; they do not test the accuracy of the discretisation.

Parallel execution: in the 2-slot run, `mesh-convergence` (15.8 to 31.4 s) and `load-linearity` (15.7 to 31.8 s) overlapped for about 15.6 s. `zero-load-null` started later on the second slot (42.4 s), so it did not overlap them. Makespan 83.4 s versus 103.9 s with one slot, a ratio of 1.25 from a single run of each. Gaps between activities include container preparation, so this is a measurement of this host and workload, not a general speedup. The mesh table differs between the runs only in the timing columns (`assemble_s`, `solve_s`); all numerical columns are identical.

Resources: the compute activities averaged about 1.0 CPU core with an observed peak of about 320 to 335 MiB. Docker samples about every 10 s, so peaks are observed values and not true peaks. CPU seconds are estimated from sampled Docker statistics; activities with one sample show 0 CPU seconds, meaning too short to estimate. `aggregate-validate` recorded no memory sample (“not collected”). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope: one geometry, four meshes, one element type, one run per profile. The results describe this package on this problem.

## 7. Images and walkthrough

![Mesh convergence of tip deflection and strain energy](assets/fig_mesh_convergence.png)

Tip deflection and strain energy against degrees of freedom for the four mesh levels. Both rise monotonically and are still increasing at the finest level.

![Load scaling check](assets/fig_load_linearity.png)

Displacement and energy against the load factor on the 40×4 mesh, showing exact linear and quadratic scaling.

![Cantilever summary](assets/fig_cantilever_summary.png)

Summary of the deformed centerline and the stress along the beam from the finest mesh.

![Workflow DAG and measured 1-slot and 2-slot timelines](assets/dag-and-slot-timeline.png)

The DAG and the measured timelines of the two daemon runs. All figures come from the measured runs; none is illustrative.
