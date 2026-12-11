# Central and radial intrinsic-alignment strength sweep and isotropic null with Halotools

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1371-halotools-ia-central-radial-null) · `akoflow://hub/publications/6927c928-e67a-46a0-9461-ca2919ad26cd/versions/1`

## 1. Overview

Galaxies are not oriented at random with respect to the dark-matter halos they live in: central galaxies tend to line up with their host halo and satellites tend to point toward the halo center. These "intrinsic alignments" matter for weak-lensing measurements. `Halotools` 0.9.5 gained models that assign galaxy orientations in a mock catalog (`CentralAlignment`, `RadialSatelliteAlignment`, `RandomAlignment`). This workflow tests them on a **synthetic** periodic-box catalog of 5,000 halos (centrals) and 10,000 satellites: (1) central alignment at strength 0.8; (2) a satellite radial-alignment sweep over μ = 0, 0.25, 0.5, 0.75, 0.95; (3) a `RandomAlignment` null whose expected values are ⟨cos²⟩ = 1/3 and ⟨|cos|⟩ = 1/2 for isotropic orientations.

**Main findings.** Four of the five pre-declared checks pass: orientations are unit-norm to 4e-16, central alignment is 73σ above isotropic (⟨cos²⟩ = 0.635), the satellite sweep rises strictly from 0.338 at μ = 0 to 0.918 at μ = 0.95, and the random null is within 0.0025 of isotropic. The fifth check is **not met**: repeating the central assignment under the same RNG context gives different orientations, so the alignment models are not reproducible with a fixed seed in this setup.

## 2. Provenance and credits

Nicholas Van Alfen, Duncan Campbell, Andrew Hearin and Jonathan Blazek, “Halotools: A New Release Adding Intrinsic Alignments to Halo-Based Methods,” *Journal of Open Source Software* 10(107), 7421 (2025), [doi:10.21105/joss.07421](https://doi.org/10.21105/joss.07421). Software: [astropy/halotools](https://github.com/astropy/halotools) 0.9.5 (BSD-3-Clause), built from the PyPI sdist (SHA-256 `4407b192…adb5`, checked at build time). The issue cites commit `256b9020…`, which I did not compare with the sdist. This is a **method adaptation**: no figure of the paper is reproduced and no N-body catalog is used.

Image: digest-pinned `python:3.11-slim-bookworm` with Debian gcc/g++ (used only to compile the Cython extensions), numpy 2.4.6, scipy 1.17.1, astropy 8.0.3; the full freeze is in `/opt/pip-freeze.txt` in the image. Synthetic data, tables and figures: CC-BY-4.0; scripts MIT.

Issue: [UFFeScience/akoflow-community-explorer#1371](https://github.com/UFFeScience/akoflow-community-explorer/issues/1371).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Builds the synthetic catalog with `numpy.random.default_rng(202507421)`: halos uniform in a 100 h⁻¹ Mpc box with isotropic axes, satellites 0.1 to 1.0 from a random host. |
| `central` | `generate` | `CentralAlignment(central_alignment_strength=0.8)`; ⟨cos²⟩ and ⟨|cos|⟩ between galaxy major axis and halo axis; repeats the call once to test reproducibility. |
| `radial` | `generate` | `RadialSatelliteAlignment` for μ = 0 to 0.95; ⟨cos²⟩ with the host-to-satellite direction (minimum-image convention). |
| `randnull` | `generate` | `RandomAlignment` for centrals and satellites compared with independent random directions. |
| `aggregate` | all branches | Evaluates the pre-declared checks. |
| `render` | all upstream results | Draws figures and re-emits all results in one archive. |

`central`, `radial` and `randnull` are independent branches. Each activity has 1 CPU, 960 MiB, one thread and no network access at run time. Deviations from the issue: the ⟨cos²⟩ here uses the galaxy **major** axis only; the sigma uses the standard error of the mean of cos² over galaxies; I did not add `SubhaloAlignment` (an open question in the issue).

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from `akoflow://hub/publications/6927c928-e67a-46a0-9461-ca2919ad26cd/versions/1`. The image is rebuilt from [`source/Dockerfile`](source/Dockerfile); compiling the Cython extensions takes about 11 minutes on the reference host (not part of the makespan), so a build deadline on a first attempt is possible: rerun, because finished layers are cached. [`run.sh`](run.sh) registers the workflow and plan and runs the preflight (`AKOFLOW_SUBMIT=1` submits). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json).

## 5. Inputs and outputs

No downloads. The catalog is generated in `generate` (`halocat.npz` in the bundle; parameters in [`results/generator.json`](results/generator.json)). Outputs in [`results/`](results/): `central-alignment.csv`, `central-alignment-hist.csv`, `central-determinism.json`, `radial-alignment-sweep.csv`, `random-null.csv`, `validation-report.json`. `outputs/results-bundle.tar.gz` is the run's archive; figures are in [`assets/`](assets/).

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-halotools-one-slot-r1`: 6 of 6 activities completed, makespan 88.5 s. **Only one slot was measured; runs with 2 or more slots were not made**, so the issue's 2-slot comparison and speedup were not evaluated.

| Check | Result |
| --- | --- |
| C1 unit norm of every assigned axis within 1e-10 | **met.** Largest deviation 4.4e-16. |
| C2 central alignment: ⟨cos²⟩ > 0.55 and more than 10σ above 1/3 | **met.** 0.6348 ± 0.0041, 73σ above 1/3 (⟨|cos|⟩ = 0.761). |
| C3 radial sweep strictly increasing; μ = 0 within 0.02 of 1/3; μ = 0.95 above 0.75 | **met.** 0.338, 0.375, 0.423, 0.570, 0.918. |
| C4 random null within 0.015 of 1/3 and 1/2 | **met.** Centrals 0.3308 and 0.4992, satellites 0.3345 and 0.5010. |
| C5 reproducible with a fixed seed; files non-empty | **not met.** Two calls to the central assignment under the same `NumpyRNGContext(42)` differ (max coordinate difference about 2.0, i.e. orientations differ entirely). Files are non-empty. |

The reproducibility finding is a property of how the Halotools IA models draw random numbers in this setup: the catalog itself is deterministic, and `RandomAlignment` gave identical results in a pilot repeat, but `CentralAlignment` did not; the radial values also moved slightly between my local pilot and the run (μ = 0: 0.3338 and 0.3377), so I expect `RadialSatelliteAlignment` to behave the same way. I did not trace the cause (for example an unseeded generator inside the Watson-distribution sampling) and did not check whether a different seeding method fixes it. Scientific conclusions above hold at the statistical level (the standard errors are 0.003 to 0.004), not as bit-exact values.

Resources: every activity ran 1.4 to 7.9 s with one sample at most, so CPU seconds are 0 (too short to estimate) and "not collected" appears where no sample exists; observed memory was 20 to 35 MiB (samples, not peaks). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Limitations: one run, no 2-slot run; synthetic catalog without halo-mass dependence of alignment; major axis only; single catalog realization; cause of the non-reproducibility not investigated.

## 7. Images and walkthrough

![Central and radial alignment](assets/central-and-radial-alignment.png)

Left: distribution of |cos| between the galaxy major axis and the halo axis for centrals at strength 0.8, against the uniform isotropic density. Right: mean cos² of satellites with the radial direction against μ, with the isotropic 1/3 and the 0.75 criterion.

![Random null](assets/random-null.png)

Deviation of the `RandomAlignment` moments from the isotropic values for centrals and satellites, against the 0.015 limit.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured timeline of the single daemon run. All figures come from the measured run.
