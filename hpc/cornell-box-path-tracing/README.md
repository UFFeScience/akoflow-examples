# Cornell Box path tracing with 64 seed batches and variance scaling

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-87-cornell-box-path-tracing?version=1) · `akoflow://hub/publications/2a7521e0-1033-477d-a7c9-573891ca0233/versions/1`

## 1. Overview

A path tracer estimates the light reaching each pixel by averaging random light paths, so a rendered image is noisy and the noise shrinks as more independent samples are averaged. For independent samples with finite variance the per-pixel variance should fall in proportion to 1/N, so four times the samples should give a quarter of the variance. This workflow renders the same synthetic Cornell Box 64 times with 64 different random seeds, each in its own AkôFlow activity, combines the batches and measures whether the variance follows that law. It also measures what running the independent renders on two slots instead of one gains.

The scene is the Cornell Box built into Mitsuba 3, a standard synthetic test scene, not a measurement of anything real. You can see the final 4,096-samples-per-pixel image, the same image progressively reduced from 64 to 4,096 samples, maps of the remaining noise, the variance against samples per pixel, and the measured one-slot and two-slot timelines. All result tables are downloadable.

## 2. Provenance and credits

Renderer: Wenzel Jakob and the Mitsuba contributors, [Mitsuba 3](https://github.com/mitsuba-renderer/mitsuba3), release 3.7.0 (BSD-3-Clause; the project's licence notice is preserved by installing the unmodified wheel), with Dr.Jit 1.1.0, both from PyPI as the CPU build. Background: Eric Veach, *Robust Monte Carlo Methods for Light Transport Simulation* (Stanford, 1997), [thesis](https://www-graphics.stanford.edu/papers/veach_thesis/); Eric Veach and Leonidas J. Guibas, SIGGRAPH 1997 light transport work, [context](https://graphics.stanford.edu/papers/metro/gamma-fixed/). The workflow uses plain independent path tracing and tests ordinary Monte Carlo variance scaling; it does not implement the methods of those papers.

The wheels installed are recorded with their SHA-256 values in [`inputs/scene-config.json`](inputs/scene-config.json): `mitsuba-3.7.0-cp311-…whl` `3100c915…2434a` and `drjit-1.1.0-cp311-…whl` `d3d3574a…a106`. NumPy 2.4.6 and Matplotlib 3.11.2 are pinned for the reduction and figures. The scene uses no external data.

Issue: [UFFeScience/akoflow-community-explorer#87](https://github.com/UFFeScience/akoflow-community-explorer/issues/87).

## 3. Workflow

Sixty-seven activities: one preparation, 64 independent renders and two reduction steps.

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare` | none | Freezes the scene configuration and writes the seed manifest: 64 unique seeds, 1000 to 1063, in four groups of 16. |
| `render-00` … `render-63` | `prepare` | Each renders the full 128 × 128 frame at 64 samples per pixel with its own seed on one thread, and writes a float linear RGB image with timings and a checksum. No render waits for any other. |
| `reduce` | all renders | Averages the batches in a stable order with explicit sample weights, builds cumulative images at 64, 256 and 1,024 samples per pixel inside each group and the full 4,096-sample image, measures the variance across the four group means, and checks the reduction against a separate float64 reducer. |
| `report` | all upstream results | Applies the fixed tone mapping after reduction, draws the figures and re-emits every result in one archive, because intermediate workspaces are released after use. |

Files move between activities through the AkôFlow execution workspace. Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access or Hub credentials at run time.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/2a7521e0-1033-477d-a7c9-573891ca0233/versions/1`. The image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)): Python 3.11 on a digest-pinned `python:3.11-slim-bookworm`, with the Mitsuba and Dr.Jit wheels downloaded at image preparation (network needed then), hashed and installed. Use the 1-slot plan as the reference and the 2-slot plan to alternate the renders over two slots.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit and `AKOFLOW_PROFILE=two-slot` for the 2-slot plan. Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 4 logical CPUs and about 1 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Inputs: the built-in Cornell Box with the path integrator (maximum depth 8), the independent sampler, 64 samples per pixel per batch, a 128 × 128 RGB film and a box reconstruction filter. The box filter makes every batch average use the same pixel sample count; it replaces Mitsuba's default Gaussian filter. The scalar CPU variant of Mitsuba is used. Seeds and groups: [`inputs/seed-manifest.csv`](inputs/seed-manifest.csv); configuration and wheel hashes: [`inputs/scene-config.json`](inputs/scene-config.json).

Outputs: [`results/`](results/) holds the per-seed image checksums, the variance table and report, the reducer check, the validation report, per-render timings and the scaling table; `outputs/results-bundle.tar.gz` also carries the 4,096-sample mean image and the group means (float32 arrays); the figures are in [`assets/`](assets/) and `outputs/`. The display exposure (1.5 with the sRGB transfer function) was fixed before any run and is applied only after reduction. [`results/determinism.csv`](results/determinism.csv) compares result checksums between the two independent runs.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-cornell-one-slot-r1` (67 of 67 activities completed, makespan 947.0 s) and `community-cornell-two-slot-r1` (67 of 67 completed, makespan 846.2 s). The 1-slot run is the reference and the published one.

**Departures from the issue, decided after a pilot render:** the film is 128 × 128 instead of 256 × 256, because one 64-sample 256 × 256 render took 24 s on one CPU against 4.2 s at 128 × 128, which would have made each profile last about 35 minutes; the host has 4 logical CPUs, so only 1 and 2 slots were measured and **4, 8 and 16 slots were not measured**; and the CPU thread count was requested as one per render (the container also has a one-CPU limit) but the effective thread count was not read back.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)): **all 4 pre-declared checks passed**, and the seed manifest, per-seed image checksums, variance results and reduced images are identical across the two runs (8 of 8 files compared): every seed appears exactly once with a 128 × 128 × 3 image; no non-finite pixel; the reduction agrees with an independent float64 reducer (maximum relative difference 0, limit 1e-6; the small known-array tests pass); and all three variance levels are reported. A difference of exactly zero shows that the two reducers add the same numbers in the same order, so it checks the code path and the weighting, not different summation orders.

| Samples per pixel | Mean variance of the group means (luminance) | Standard error across tiles | Variance × samples |
| ---: | ---: | ---: | ---: |
| 64 | 7.81e-5 | 9.9e-6 | 5.00e-3 |
| 256 | 1.94e-5 | 2.5e-6 | 4.96e-3 |
| 1,024 | 4.82e-6 | 6.1e-7 | 4.93e-3 |

The variance falls by a factor of 4.03 from 64 to 256 samples and 4.03 from 256 to 1,024, against the 4 predicted by the 1/SPP law, and variance × samples is constant to about 1.4%. The variance is the per-pixel sample variance across the four independent group means, averaged over a mask of 15,234 of the 16,384 pixels (the pixels whose 4,096-sample luminance is positive and below five times the image median, which leaves out the lamp). With four groups a single pixel's variance estimate is very noisy, so the average over the mask carries the information; the standard error shown is a descriptive spread across 16 × 16 pixel tiles and is not a formal confidence interval. No exact stochastic ratio was a release gate.

Scaling: [`results/scaling.csv`](results/scaling.csv). The 64 renders contain 67,108,864 pixel samples (64 batches × 64 samples × 16,384 pixels). Over the whole makespan that is 0.071 Msamples/s with one slot and 0.079 with two; over the render phase alone, 0.085 and 0.099. The sum of the 64 render computations is 137 s, so the ideal two-slot makespan would be about half of the 1-slot one, but the daemon spends several seconds preparing each activity: the 64 renders occupy 793 s of wall time with one slot for 137 s of rendering. Two slots, with at most 2 renders running at once, reduce the makespan from 947.0 s to 846.2 s, a ratio of 1.12 from one run of each. This measures the orchestration overhead of many short activities on this host, not the speed of the renderer; with only two slots the claim of eight concurrent renders in the issue could not be tested.

Resources: observed peak memory was 28 MiB for a render and up to 37 MiB for the report. Docker samples every ~10 s, so most activities have a single sample, CPU seconds are estimates and memory peaks are observed values, not true peaks; a CPU estimate of 0 for a single sample means too short to estimate. Three activities (two `reduce` and the 2-slot `prepare`) recorded no memory sample (“not collected”). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv), [`results/render-timings.csv`](results/render-timings.csv) (from the 1-slot run).

Scope: one synthetic scene, 128 × 128 pixels, four groups of 16 batches and one run per profile.

## 7. Images and walkthrough

![Cornell Box at 4,096 samples per pixel](assets/cornell-box-4096spp.png)

The 64 batches combined, 4,096 samples per pixel, tone-mapped with the fixed exposure. The scene is the synthetic Cornell Box: a red and a green wall, a ceiling lamp, a tall and a short box. It is a rendering test scene and not a real room.

![Progressive reduction](assets/progressive-reduction.png)

Group 1 at 64, 256 and 1,024 samples per pixel next to the full 4,096-sample image, all with the same exposure. The speckle in the first panel fades as batches are added.

![Noise maps](assets/noise-maps.png)

Absolute luminance error of group 1 against the 4,096-sample image at each level, on a common scale (the error is partly shared with the reference, which contains that group).

![Variance against samples per pixel](assets/variance-vs-spp.png)

Observed variance on log-log axes with the 1/SPP trend drawn through the 64-sample point; the points sit on the line.

![Workflow DAG and measured 1-slot and 2-slot timelines](assets/dag-and-slot-timeline.png)

The DAG and the measured timelines of the two daemon runs; the renders are coloured by seed group. The gaps between renders are container preparation. All figures come from the measured runs.
