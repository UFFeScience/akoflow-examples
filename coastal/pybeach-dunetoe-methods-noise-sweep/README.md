# Dune-toe extraction on synthetic beach profiles with pybeach: method comparison, noise sweep and planar null

Hub: [public workflow and run](HUB_URL) · `HUB_URI`

## 1. Overview

The dune toe is the point where a beach profile changes from the steep dune face to the gentle beach. Three geometric algorithms in `pybeach` locate it: maximum curvature (`mc`), relative relief (`rr`) and perpendicular distance (`pd`). This workflow asks:

1. On 24 noise-free synthetic beach-dune transects (161 points, 0.5 m spacing), how close are the toe, crest and shoreline estimates to the known truth?
2. How does toe error grow with Gaussian elevation noise (σz = 0, 0.05, 0.10, 0.20, 0.35 m) and coarser cross-shore spacing (0.5, 1.0, 2.0 m), with 10 replicates per case?
3. On 12 featureless planar slopes, do the three methods disagree much more than they do on real dune shapes?

All data are generated inside the workflow with seed `20261210`. They are **synthetic**, not field surveys. The page shows three figures plus a DAG and timeline; all tables are CSV files. All four pre-declared scientific criteria were met (section 6), with the caveat that the `rr` method misses the toe by about 2 m even without noise.

## 2. Provenance and credits

Tomas Beuzen, “pybeach: A Python package for extracting the location of dune toes on beach profile transects,” *Journal of Open Source Software* 4(44), 1890 (2019), [doi:10.21105/joss.01890](https://doi.org/10.21105/joss.01890). Code: [pybeach](https://github.com/TomasBeuzen/pybeach), installed from PyPI as `pybeach==0.1.3`. The methods are those of Stockdon et al. (2007, maximum curvature), Wernette et al. (2016, relative relief) and the perpendicular-distance approach described in the package documentation.

What was adapted: the package paper compares methods on field transects. This workflow builds deterministic piecewise synthetic transects with exact truth and benchmarks the three geometric methods plus crest and shoreline detection. It is a method adaptation, not a reproduction of a published table. The optional machine-learning toe method was not used (it depends on old pickled scikit-learn models).

Licenses: `pybeach` is MIT. The synthetic data and figures generated here are released under CC0-1.0 / CC-BY-4.0, as declared in the source issue.

Issue: [UFFeScience/akoflow-community-explorer#1357](https://github.com/UFFeScience/akoflow-community-explorer/issues/1357).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes 24 structured transects (4 dune heights × 3 face slopes × 2 beach slopes), 12 planar nulls and the ground truth. |
| `compare-methods` | `generate` | Runs `mc`, `rr`, `pd`, crest and shoreline detection on the noise-free transects. |
| `noise-sweep` | `generate` | Adds noise and coarsens spacing (5 × 3 grid, 10 replicates) and re-estimates the toe; repeats the sweep once to check bit-identity. |
| `planar-null` | `generate` | Runs the three toe methods on the 12 planar slopes and computes pairwise spread. |
| `aggregate` | the three branches | Computes MAE, RMSE, Spearman ρ, null ratio and the validation report. |
| `render` | all upstream results | Draws three figures and re-emits all results in one archive. |

`compare-methods`, `noise-sweep` and `planar-null` are independent branches. Each activity uses one CPU, with no network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `HUB_URI`. The image is rebuilt from the embedded recipe: `python:3.11-slim-bookworm` pinned by digest, `pybeach` 0.1.3, `numpy` 1.26.4, `scipy` 1.11.4, `pandas` 1.5.3, `scikit-learn` 1.3.2, `matplotlib` 3.7.5.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml) (the 2-slot plan was not run). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 logical CPU, about 200 MiB of free memory.

## 5. Inputs and outputs

Inputs: generated in the first activity. Dune crest at x = 8 m, toe elevation 1.5 m; dune height 1.5 to 4.5 m, face slope 0.30 to 0.60, beach slope 0.05 or 0.08. Ground truth: [`inputs-synthetic/ground_truth.csv`](inputs-synthetic/ground_truth.csv).

Outputs: [`results/`](results/) holds the CSV tables and the validation report; `outputs/results-bundle.tar.gz` is the archive produced by the run; figures are in [`assets/`](assets/) and `outputs/`. Resource tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

![Profiles](assets/profiles_overlay.png)
![Noise sweep](assets/noise_sweep_curves.png)
![Null dispersion](assets/null_dispersion_comparison.png)
![DAG and timeline](assets/dag-and-slot-timeline.png)

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-pybeach-one-slot-v2`: 6 of 6 activities completed, makespan 89.5 s on one slot. An earlier attempt (`-v1`) failed because YAML read an activity argument named `null` as a null value; it was renamed and rerun. **Two or more slots were not measured**, so no speedup is claimed.

| Criterion | Result |
| --- | --- |
| C1 Zero-noise accuracy | **Pass.** Crest MAE 1.00 m (limit 1.0), shoreline MAE 0.37 m. Toe MAE: `mc` 0.09 m, `pd` 0.11 m, `rr` 2.07 m; all three within 2.5 m. |
| C2 Noise monotonicity (`mc`) | **Pass.** RMSE 0.13, 8.89, 10.27, 12.27, 13.61 m for σz = 0, 0.05, 0.10, 0.20, 0.35 m at 0.5 m spacing; Spearman ρ = 1.00. |
| C3 Null separation | **Pass.** Mean pairwise spread 1.36 m on structured profiles against 20.17 m on planar nulls (ratio 14.8, limit 2.0). |
| C4 Completeness and determinism | **Pass.** Summary metrics finite; the repeated sweep inside the run was bit-identical (SHA-256 `58b47c93…9f64`). Bit-identity across separate runs was not measured. |

Practical reading: at 1 m spacing, toe MAE for `mc` rises from 0.25 m (no noise) to 10.8 m (σz = 0.35 m), `rr` from 1.82 to 11.9 m, and `pd` from 0.33 to 2.94 m, so `pd` was the most noise-robust of the three on these transects. The crest MAE of exactly 1.00 m sits on the limit and likely reflects the 0.5 m grid and the synthetic crest definition.

Resources: the daemon recorded one to three Docker samples per activity, so CPU-second estimates are 0.0 for most short activities; `noise-sweep` (25.5 s) averaged 1.00 cores and an observed peak of 94.4 MiB. [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv) lists every observed sample; anything absent is `not collected`.

## 7. Limitations and reuse

- Synthetic piecewise transects only; no vegetation, scarps, bars or field survey noise.
- One run on one slot; no repetitions across runs, no 2-slot or speedup measurement.
- The machine-learning toe method was not evaluated.
- Crest error sits exactly at the 1.0 m criterion limit.
- To reuse, change the seed, grids or replicate count in [`source/study.py`](source/study.py) and bump the workflow version.
