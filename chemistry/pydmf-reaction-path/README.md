# Reaction paths and transition states with PyDMF on analytical potential surfaces

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1192-pydmf-reaction-path?version=1) · `akoflow://hub/publications/f912a7d6-0298-4aa2-ae5d-566097ca77bb/versions/1`

## 1. Overview

A chemical reaction can be pictured as a walk across a potential energy surface from a reactant valley to a product valley. The lowest-energy route is the minimum-energy path, and its highest point is the transition state, a saddle point that sets the energy barrier. PyDMF finds such a path by minimizing a single variational functional (the Direct MaxFlux method) over a smooth curve, using only energies and forces.

This workflow runs PyDMF on two analytical surfaces: the classic Müller-Brown surface, which has three minima and two saddles, and a symmetric double well whose exact saddle is known. It tests how closely the optimized path recovers the transition state, how the barrier estimate changes with the inverse temperature β and the number of path images, and whether the method stays on the exact path of the double well. You can see the optimized path drawn on the surface, the convergence plots and the measured one-slot and two-slot timelines. Result tables are downloadable CSV and JSON files.

The surfaces are **analytical benchmarks**, not molecular calculations. No measured or quantum-chemistry data are used.

## 2. Provenance and credits

Shin-ichi Koda and Shinji Saito, “PyDMF: A Python package for variational double-ended reaction-path and transition-state optimization,” *Journal of Open Source Software* 11(124), 10379 (2026), [doi:10.21105/joss.10379](https://doi.org/10.21105/joss.10379). Upstream project: [shin1koda/dmf](https://github.com/shin1koda/dmf); archive: [10.5281/zenodo.21363955](https://doi.org/10.5281/zenodo.21363955). The method is described in S.-i. Koda and S. Saito, “Locating Transition States by Variational Reaction Path Optimization with an Energy-Derivative-Free Objective Function,” *J. Chem. Theory Comput.* 20, 2798–2811 (2024), as cited in the package documentation. The Müller-Brown surface is the standard test potential from K. Müller and L. D. Brown, *Theoretica Chimica Acta* 53, 75–93 (1979).

What was adapted: the workflow drives PyDMF's `DirectMaxFlux` class with a one-atom ASE calculator that evaluates the analytical energies and forces. The paper's molecular examples are not reproduced; this is a method adaptation for the catalog.

Licenses and terms: PyDMF 1.2.2 is MIT-licensed (its package metadata carries the license text). The paper is CC BY 4.0, as recorded in the source issue. The workflow installs the IPOPT optimizer library and its Python binding (`cyipopt`), NumPy, SciPy, ASE and Matplotlib from conda-forge at pinned versions during image preparation, each under its own license. The analytical potentials carry no third-party data terms.

Issue: [UFFeScience/akoflow-community-explorer#1192](https://github.com/UFFeScience/akoflow-community-explorer/issues/1192).

## 3. Workflow

Six activities form three independent branches after the setup:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `setup` | none | Locates the reference minima and saddles of the Müller-Brown surface numerically and writes the potential parameters and endpoints. |
| `muller-brown` | `setup` | Optimizes the path from the deepest minimum to the product minimum (β = 10, 9 movable images), then refines the highest point with Newton steps and reports gradient norm and Hessian eigenvalues. |
| `sweep` | `setup` | Repeats the optimization for β in {2, 5, 10} and 5, 9 or 13 movable images, recording the barrier estimate, saddle position and path length. |
| `double-well` | `setup` | Optimizes the path on the symmetric double well from a deliberately bent first guess and compares it with the exact path, plus one supplementary run with a tighter solver tolerance. |
| `aggregate` | the setup and the three branches | Evaluates the nine pre-declared checks and writes a validation report with SHA-256 checksums. |
| `render` | all upstream results | Draws the figures and re-emits every result file in one archive, because intermediate workspaces are released after use. |

Files move between activities through the AkôFlow execution workspace. `muller-brown`, `sweep` and `double-well` are independent and can run concurrently. Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/f912a7d6-0298-4aa2-ae5d-566097ca77bb/versions/1`. The image is rebuilt from the embedded recipe: a digest-pinned `mambaorg/micromamba` base, conda-forge packages at the versions listed in [`source/Dockerfile`](source/Dockerfile), and `pydmf` 1.2.2 from PyPI. The first reconstruction takes several minutes because it installs the IPOPT stack, and on the reference host it exceeded the daemon's preparation deadline once even though the build itself finished; rerunning uses the cached image. Use the 1-slot plan as the reference and the 2-slot plan to place `sweep` on a second slot.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit and `AKOFLOW_PROFILE=two-slot` for the 2-slot plan. Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 4 logical CPUs, about 1 GiB of free memory per concurrent activity and about 3 GiB of free disk for the image.

## 5. Inputs and outputs

Inputs: the Müller-Brown potential (four Gaussian terms, parameters in [`results/potentials.json`](results/potentials.json)) and the symmetric double well V = (x² − 1)² + 2y². PyDMF receives the energies divided by 100 and treats them as eV, so β is a number in 1/eV of order one; all results are reported in the original analytical units. The Müller-Brown run connects the deepest minimum at (−0.558, 1.442) to the minimum at (0.623, 0.028); the intermediate minimum near (−0.050, 0.467) lies between them.

Outputs: [`results/`](results/) holds the path tables, the saddle summaries, the sweep, the validation report and the determinism comparison. `outputs/results-bundle.tar.gz` is the archive produced by the run; the figures are in [`assets/`](assets/) and `outputs/`. [`results/determinism.csv`](results/determinism.csv) compares result checksums between the two independent runs.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-pydmf-one-slot-r3` (6 of 6 activities completed, makespan 87.3 s) and `community-pydmf-two-slot-r3` (6 of 6 completed, makespan 61.7 s). The 1-slot run is the reference and the published one. Earlier attempts were development runs: the first exceeded the daemon's image-preparation deadline, and the second failed because the IPOPT log file `pathopt.out` collided across branches in the shared workspace; the log is now written to a private temporary file.

Scientific checks ([`results/validation.csv`](results/validation.csv)): **7 of 9 pre-declared checks passed; two were not met.**

| Result | Value |
| --- | --- |
| Highest saddle of the surface (reference) | (−0.8220, 0.6243), energy −40.66 |
| Highest image of the PyDMF path (β 10, 9 images) | (−0.6500, 0.7756), energy −30.57, 0.229 from the reference saddle |
| Saddle after Newton refinement from that image | (−0.8220, 0.6243), energy −40.66, gradient norm 4e-14, Hessian eigenvalues −750.9 and +490.2 (exactly one negative) |
| Barrier from the highest image / from the refined saddle | 116.13 / 106.03 |
| Barrier estimates over the 9 (β, images) runs | 111.6 to 116.8 |
| Barrier at β 10 with 5 / 9 / 13 images | 115.90 / 116.13 / 115.77 |
| Double well, saddle after refinement | (0, 0) within 1.6e-13, barrier error 0 |
| Double well, highest PyDMF image | 0.158 from (0, 0), barrier error 0.050 |

**Checks not met:**

1. *Barrier stability.* The check required the barrier estimate from the highest image to differ by at most 0.25 between 13 and 9 images at β = 10. It differed by 0.361. The estimates stay within about 1 unit across 5, 9 and 13 images at β = 10 but are not monotone, and they are about 10 above the refined saddle barrier because the path passes at a distance from the exact saddle.
2. *Transverse deviation on the double well.* The check required the path to stay within 1e-4 of the exact path y = 0. With the default solver tolerance the largest deviation was 0.158. A supplementary run with a tighter tolerance (1e-3), 8 spline segments and 13 images reduced it to 0.0038 and the barrier error of the highest image to 1.1e-5, still above the 1e-4 limit. The check stays recorded as not met.

These are properties of the optimizer at the declared settings, not operational failures. The saddle checks on the Müller-Brown surface pass after a local Newton refinement of the highest image, so they test the refinement together with the PyDMF path; the unrefined image is 0.229 away from the exact saddle.

Parallel execution: in the 2-slot run, `sweep` (11.5 to 26.6 s) overlapped `muller-brown` (13.4 to 16.4 s) for 3.0 s and `double-well` (25.8 to 30.6 s) for 0.8 s. The makespan was 61.7 s versus 87.3 s with one slot, a ratio of 1.42 from a single run of each. Most of each run is container preparation between short activities, so the ratio describes this host and workload only. The result files are identical in both runs (10 of 10 checksums match; timing files are excluded).

Resources: the activities are short, so most have a single sample. CPU seconds are estimates from sampled Docker statistics and a value of 0 for a single sample means too short to estimate; only the 2-slot `sweep` has an estimate (10.3 s, about 1.0 core). Observed memory peaks were 20 to 54 MiB and are observed values, not true peaks. `aggregate` and the 2-slot `setup` recorded no memory sample (“not collected”). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope: two-dimensional analytical surfaces, one starting guess per run and one run per profile. The results describe PyDMF's behavior at the stated settings and do not predict performance on molecular systems.

## 7. Images and walkthrough

![Müller-Brown surface with the optimized PyDMF path](assets/muller-brown-reaction-path.png)

The analytical Müller-Brown surface (blue is low energy, clipped at 60). The red curve is the optimized path from the deepest minimum, through the intermediate minimum, to the product minimum. The star marks the saddle after refinement and the yellow dot the reference saddle; the path passes close to it but not through it. The surface is analytical, not a molecule.

![Barrier estimate and path length versus images and β](assets/beta-node-convergence.png)

Left: the barrier estimated from the highest image for β = 2, 5 and 10 with 5, 9 and 13 movable images, with the refined saddle barrier as a dashed line. Right: the path length for the same runs.

![Symmetric double well: profile and transverse deviation](assets/double-well-null.png)

Left: the energy along the PyDMF path against the exact profile at y = 0. Right: the deviation from y = 0 for the checked run and for the supplementary tighter-tolerance run, on a symmetric log scale.

![Workflow DAG and measured 1-slot and 2-slot timelines](assets/dag-and-slot-timeline.png)

The DAG and the measured timelines of the two daemon runs. All figures come from the measured runs; none is illustrative.
