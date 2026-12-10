# HEALPix cosmic-variance audit with 64 independent sky batches

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-89-healpix-cosmic-variance?version=1) · `akoflow://hub/publications/c5f6caa7-bdcf-4d7f-b073-47c8059a73bb/versions/1`

## 1. Overview

A map of the sky only gives one draw of the underlying random field. At multipole l the measured angular power C_l is an average over only 2l+1 independent coefficients, so even a perfect instrument leaves a scatter of relative size sqrt(2/(2l+1)): this is cosmic variance. This workflow checks that the HEALPix tools in healpy reproduce that statistical law. It simulates 2,048 independent synthetic Gaussian skies at Nside=64 with the isotropic spectrum C_l = 1/[l(l+1)], measures the power spectrum of each sky, and tests the ensemble mean and variance against the exact chi-square expectation.

All data are synthetic: the skies are random numbers drawn from a known spectrum, not observations. You can see an example sky, the ensemble mean and variance against the exact expectation, the error of recovering the spectrum from the pixel map, and the measured one-slot and two-slot timelines. All result tables are downloadable.

## 2. Provenance and credits

HEALPix: Krzysztof M. Górski et al., *HEALPix: A Framework for High-Resolution Discretization and Fast Analysis of Data Distributed on the Sphere*, ApJ 622, 759 (2005). Software: [healpy](https://github.com/healpy/healpy) 1.18.1 (GPL-2.0; installed unmodified from the PyPI wheel, which bundles the HEALPix C++ library), with NumPy 2.4.6, SciPy 1.17.1 and Matplotlib 3.11.2 pinned. Their other dependencies (for example Astropy) are resolved by pip at image preparation and listed in `/opt/pip-freeze.txt` inside the image; that list is not copied into this repository. The workflow uses no external data.

Issue: [UFFeScience/akoflow-community-explorer#89](https://github.com/UFFeScience/akoflow-community-explorer/issues/89).

## 3. Workflow

Sixty-seven activities: one preparation, 64 independent batches and two reduction steps.

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare` | none | Freezes the configuration and writes the sky manifest: 2,048 unique sky IDs (0 to 2047) assigned to 64 batches of 32. |
| `batch-00` … `batch-63` | `prepare` | Each draws its 32 skies from per-sky random streams (NumPy `SeedSequence(42)` child number equal to the sky ID), computes the power directly from the spherical-harmonic coefficients with an independent estimator, synthesises the Nside=64 map and recovers the power from the map with `anafast`. No batch waits for another. |
| `reduce` | all batches | Concatenates the batches in sky-ID order, tests the ensemble means and variances at l = 2, 4, 8, 16, 32 and 64, measures the map round-trip error, and re-runs 64 skies in a different bundling (32 in one call, then 16 + 16) to check that results do not depend on how skies are grouped. |
| `report` | all upstream results | Draws the figures and re-emits every result in one archive, because intermediate workspaces are released after use. |

Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access or Hub credentials at run time.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/c5f6caa7-bdcf-4d7f-b073-47c8059a73bb/versions/1`. The image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)): Python 3.11 on a digest-pinned `python:3.11-slim-bookworm`, with the pinned wheels downloaded at image preparation (network needed then).

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit and `AKOFLOW_PROFILE=two-slot` for the 2-slot plan. Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). The simulation code is [`source/study.py`](source/study.py).

## 5. Inputs and outputs

Inputs: Nside=64, RING ordering, l = 2 to 64 (monopole and dipole zero), temperature only, C_l = 1/[l(l+1)], master seed 42, no beam, mask, noise or pixel weights, `anafast` with 3 iterations. Configuration and manifest: [`inputs/scene-config.json`](inputs/scene-config.json) and [`inputs/sky-manifest.csv`](inputs/sky-manifest.csv).

Outputs: [`results/`](results/) holds the per-batch checksums, ensemble tests, round-trip error per multipole, validation report, per-batch timings and the determinism table; `outputs/results-bundle.tar.gz` also carries the per-sky spectra (float64 arrays); the figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-healpix-one-slot-r1` (67 of 67 activities completed, makespan 976.3 s) and `community-healpix-two-slot-r1` (67 of 67 completed, makespan 850.0 s). The 1-slot run is the reference and the published one.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)): **all 5 pre-declared checks passed**, and all 7 result files compared are byte-identical across the two runs ([`results/determinism.csv`](results/determinism.csv)):

- every sky ID 0 to 2047 appears exactly once;
- the coefficient-based estimator agrees with healpy's `alm2cl` to 9e-16 relative;
- the 64 skies re-run in a different bundling are bit-identical to the workflow output;
- the ensemble means pass the exact chi-square test at the six checked multipoles (family-wise level 1%, so each test uses 0.17%; the smallest two-sided p-value is 0.018 at l = 32 and 0.057 at l = 2);
- the map round trip has an RMS relative error of 5.3e-9 (limit 1e-3).

| l | Mean power / input | p-value (exact chi-square mean) | Variance / [2 C_l²/(2l+1)] | 99.83% calibration interval |
| ---: | ---: | ---: | ---: | :--- |
| 2 | 1.0268 | 0.057 | 1.034 | 0.863 to 1.156 |
| 4 | 1.0024 | 0.814 | 1.020 | 0.880 to 1.135 |
| 8 | 1.0076 | 0.313 | 1.055 | 0.891 to 1.124 |
| 16 | 0.9997 | 0.963 | 1.011 | 0.900 to 1.114 |
| 32 | 0.9908 | 0.018 | 0.949 | 0.904 to 1.102 |
| 64 | 0.9968 | 0.249 | 0.991 | 0.902 to 1.103 |

The variance is the unbiased sample variance of the 2,048 estimates; its interval comes from 20,000 seeded chi-square ensembles of the same size. All six variances fall inside it. The map-based estimate agrees with the coefficient-based one to better than 1e-8 because the map is band-limited at l = 64 and Nside=64 is fine enough to recover it; this check says the transform is accurate, not that real, masked or noisy skies behave the same way ([`results/ensemble-tests.csv`](results/ensemble-tests.csv) reports both estimators).

Scaling: only 1 and 2 slots were measured; **4, 8 and 16 slots were not measured**, because the host has 4 logical CPUs. The two-slot run was 1.15 times faster (976.3 s against 850.0 s). The 64 batches themselves compute for only 34 s in total, while every activity pays about 10 s of container preparation, so the run is dominated by that fixed cost and little can be gained from a second slot.

Resources: [`results/activity-metrics.csv`](results/activity-metrics.csv) and [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv) hold every observed sample. Observed peak memory was 114 MiB in both runs. Docker samples about every 10 s, so many activities have a single sample, CPU seconds are estimates and memory peaks are observed values, not true peaks. Missing values would be marked “not collected”.

Scope: one spectrum, one Nside, temperature only, one master seed and one run per profile.

## 7. Images and walkthrough

![Example synthetic sky](assets/example-sky.png)

Sky 0 of the ensemble, an all-sky Mollweide map of random Gaussian fluctuations. The skies are synthetic, not observations.

![Ensemble mean and variance](assets/ensemble-mean-and-variance.png)

Left: the mean power over 2,048 skies divided by the input C_l for every multipole, with the ±3σ band expected from chi-square statistics. Right: the normalised variance with the calibration intervals at the six checked multipoles.

![Map round-trip error](assets/roundtrip-error.png)

RMS relative difference between the power recovered from the pixel map and from the coefficients, per multipole, far under the 1e-3 limit.

![Workflow DAG and measured 1-slot and 2-slot timelines](assets/dag-and-slot-timeline.png)

The DAG and the measured timelines of the two daemon runs; the batches are coloured by group of 16. The gaps between activities are container preparation.
