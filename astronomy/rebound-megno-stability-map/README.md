# REBOUND MEGNO stability map of a two-planet system (8 parallel tiles)

Hub v1: [public workflow and run](HUB_URL) · `HUB_URI`

## 1. Overview

Where in the (a2, e2) plane does a two-planet system move regularly, and where is it chaotic? The workflow integrates 6,400 three-body systems (a star and two 10^-3 solar-mass planets; the inner planet is on a circular orbit at a = 1) with the symplectic WHFast integrator and computes the finite-time MEGNO chaos indicator for each point. The outer planet's semimajor axis a2 and eccentricity e2 vary on an 80 × 80 grid. Questions:

1. Does a tiled run (8 independent row blocks) reproduce a direct serial integration of the same points exactly?
2. What fraction of the plane looks regular (MEGNO < 2.5) or chaotic (MEGNO > 4) after 500 inner orbits?
3. Do any systems escape or fail numerically?

All initial conditions are computed inside the workflow. No external data are used: the study is a deterministic simulation, not a measurement.

## 2. Provenance and credits

Method: the [REBOUND MEGNO stability-map tutorial](https://rebound.hanno-rein.de/ipython_examples/Megno/) by Hanno Rein and collaborators. Integrator: H. Rein and D. Tamayo, “WHFast: a fast and unbiased implementation of a symplectic Wisdom–Holman integrator for long-term gravitational simulations,” MNRAS 452, 376–388 (2015), [doi:10.1093/mnras/stv1257](https://doi.org/10.1093/mnras/stv1257). Engine: [REBOUND](https://github.com/hannorein/rebound) 5.2.4 from PyPI (GPL-3.0 upstream; installed during image build, not redistributed here).

What was adapted: a new batch script (`source/study.py`) uses the REBOUND API with a tutorial-style setup. It is not a reproduction of the tutorial figure: the grid ranges (a2 from 1.5 to 4.0, e2 from 0 to 0.8), the step (0.05 in units where the inner period is 2π, about 125 steps per inner orbit), the horizon (500 inner orbits) and the 8-tile split are choices of this workflow. The issue's proposed 64 tiles, a = 7–10 range and 1/4/8/16-slot scaling study were not implemented in this cycle.

Issue: [UFFeScience/akoflow-community-explorer#92](https://github.com/UFFeScience/akoflow-community-explorer/issues/92).

## 3. Workflow

Eleven activities: one preparation step, eight independent tiles, one reducer and one validator.

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare` | none | Writes the grid manifest (6,400 points) and records versions and the MEGNO seed (42). |
| `tile-0` … `tile-7` | `prepare` | Each integrates 10 grid rows (800 points) serially with one CPU and writes a tile CSV. They are independent and can run concurrently. |
| `assemble` | all tiles | Checks for duplicate or missing points, writes the full map CSV, summary and heatmap. |
| `validate` | `assemble` | Re-integrates a seeded sample of 120 points serially and compares MEGNO and escape status with the tiled map; re-emits all results in one archive because intermediate workspaces are released. |

All activities use one CPU and a 960 MiB limit and have no network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI above. The image is rebuilt from the embedded recipe: Python 3.11 on a digest-pinned `python:3.11-slim-bookworm`, `numpy` 1.26.4, `matplotlib` 3.8.4 and `rebound` 5.2.4. From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source: [`source/`](source/). Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml) (the 2-slot plan was not executed). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker and about 1 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Inputs: none beyond the parameters in `source/study.py` (grid 80 × 80, 500 inner orbits, seed 42, escape distance 20). Outputs: [`results/megno-map.csv`](results/megno-map.csv) (row, col, a2, e2, MEGNO, escape flag), [`results/assemble-summary.json`](results/assemble-summary.json), [`results/validation.json`](results/validation.json), [`results/manifest.json`](results/manifest.json) and the figure in [`assets/`](assets/). `outputs/results-bundle.tar.gz` is the archive produced by the run.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-rmegno-one-slot-v1` on one slot: 11 of 11 activities completed, makespan 1,103 s. Only this 1-slot reference run was executed, so **no speedup or scaling is measured**. Each tile ran 119 to 128 s and the eight tiles ran back to back.

Scientific checks:

| Check | Result |
| --- | --- |
| Point count | 6,400 points, 0 duplicates, 0 missing |
| Escapes or failures | 0 |
| Finite MEGNO | 6,397 of 6,400 (3 points returned a non-finite value) |
| Tiled vs serial (120 sampled points) | max abs ΔMEGNO = 0.0 (tolerance 1e-9), 0 escape-mask mismatches: passed |
| Regular fraction (MEGNO < 2.5) | 60.0% |
| Chaotic fraction (MEGNO > 4) | 38.7% |

Observations: MEGNO is a finite-time indicator after 500 inner orbits, so the thresholds are conventions, not proofs of stability. The serial comparison used the same machine and build, so exact agreement shows determinism of the tiling, not agreement with other hardware. The three non-finite points are reported as such and are not counted as escapes. The figure was not compared quantitatively with the tutorial plot because the ranges differ.

Resources: tile activities averaged about 1.0 CPU core with an observed memory of about 26 MiB (Docker samples about every 10 s, so values are observed values, not true peaks; CPU seconds are estimates). `prepare` recorded no sample (shown as “not collected”). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope: one run, one slot, 8 tiles, one seed.

## 7. Images and walkthrough

![MEGNO stability map over semimajor axis and eccentricity of the outer planet](assets/megno-heatmap.png)

MEGNO for each of the 6,400 grid points (values near 2 indicate regular motion, large values indicate chaos). Computed in the measured run; the figure is not illustrative.
