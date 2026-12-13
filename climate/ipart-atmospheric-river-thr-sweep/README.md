# Atmospheric-river detection with IPART: THR kernel and threshold sweeps on synthetic IVT

Hub: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1363-ipart-atmospheric-river-thr-sweep?version=1) · `akoflow://hub/publications/19474641-f48b-4448-9122-37c9843ef5bd/versions/1`

## 1. Overview

An atmospheric river (AR) is a long, narrow corridor of strong integrated vapor transport (IVT). IPART detects ARs in two stages: Top-Hat by Reconstruction (THR) removes the smooth background and keeps the anomalous IVT, then a geometric detector keeps elongated objects. This workflow asks, with a known answer:

1. Does IPART recover three prescribed AR filaments (pixel precision and recall of at least 0.7 for the best structuring element)?
2. How do the THR structuring-element size (kernel) and the anomaly threshold `thres_low` change precision, recall and the number of detected objects?
3. Does a background-only field with no AR produce zero detections?

All data are generated inside the workflow (seed `20261213`): 24 six-hourly steps on a 1° grid (20–70°N, 0–100°E) in kg m⁻¹ s⁻¹. They are **synthetic**, not reanalysis. Three figures are shown; all tables are CSV files. All pre-declared criteria were met.

## 2. Provenance and credits

Guangzhi Xu, Xiaohui Ma and Ping Chang, “IPART: A Python Package for Image-Processing based Atmospheric River Tracking,” *Journal of Open Source Software* 5(55), 2407 (2020), [doi:10.21105/joss.02407](https://doi.org/10.21105/joss.02407). Code: [ihesp/IPART](https://github.com/ihesp/IPART), installed from PyPI as `ipart==2.0.2`.

What was adapted: the paper applies IPART to ERA-Interim IVT. Here the input is a deterministic synthetic IVT field with three ground-truth filaments. It is a method adaptation, not a reproduction of a published table. It differs from the proposal in the source issue (6 time steps, one filament, a uniform-IVT null): this version uses 24 steps, three filaments, and a noisy background-only null.

Licenses: IPART is GPL-3.0-or-later; the workflow only calls the installed package. The paper is CC BY 4.0 (JOSS). The synthetic data and figures are released under CC-BY-4.0, as declared in the issue.

Compatibility shims (in `source/study.py`): IPART 2.0.2 uses APIs removed from recent libraries, so the image pins `numpy<2`, and the script maps the `selem` keyword to `footprint` for scikit-image and restores `DiGraph.edge`/`node` for networkx. The IPART algorithm itself is unchanged.

Issue: [UFFeScience/akoflow-community-explorer#1363](https://github.com/UFFeScience/akoflow-community-explorer/issues/1363).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Builds the synthetic IVT (background plus three elongated AR filaments), the background-only control field, and the ground-truth mask. |
| `kernel` | `generate` | Runs THR and AR detection for four kernels (t, lat, lon): (2,2,2), (4,3,3), (8,4,4), (16,6,6) at `thres_low` 50; scores against the truth mask. |
| `thres` | `generate` | Fixes the kernel (4,3,3) and sweeps `thres_low` 10, 50, 100, 200 kg m⁻¹ s⁻¹. |
| `nullctl` | `generate` | Runs the same pipeline on the background-only field. |
| `validate` | the three branches | Evaluates criteria C1 to C4 and writes `validation_report.json`. |
| `render` | all upstream results | Draws three figures and re-emits all results in one archive, because intermediate workspaces are released. |

`kernel`, `thres` and `nullctl` are independent branches. Each activity uses one CPU and 960 MiB, with no network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/19474641-f48b-4448-9122-37c9843ef5bd/versions/1`. The image is rebuilt from the embedded recipe: `python:3.12-slim-bookworm` pinned by digest, `numpy<2` (1.26.4), `scipy`, `netCDF4`, `pandas`, `scikit-image`, `networkx`, `matplotlib`, `basemap` (needed by IPART at import) and `ipart==2.0.2`; unpinned library versions resolve at build time.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml) (the 2-slot plan was not run). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 4 logical CPUs, about 1 GiB of free memory.

## 5. Inputs and outputs

Inputs: generated in the first activity. Background IVT = 120 + 60 cos(2(lat−20)) + 15 sin(3 lon) plus smoothed noise (σ 60 kg m⁻¹ s⁻¹). Three filaments (peak anomalies 450, 550, 400 kg m⁻¹ s⁻¹, Gaussian width σ 2.5°, half-lengths 16–20°) drift 0.2° per step. Ground truth: [`results/ground_truth.json`](results/ground_truth.json).

Outputs: [`results/`](results/) holds the CSV tables, JSON summaries and the validation report; `outputs/results-bundle.tar.gz` is the archive produced by the run; figures are in [`assets/`](assets/) and `outputs/`. Resource tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

![IVT, THR anomaly and detection](assets/fig1_ivt_anomaly_detection.png)
![Kernel and threshold sweeps](assets/fig2_kernel_threshold_sweeps.png)
![Null control](assets/fig3_null_control.png)

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-ipart-one-slot-v1`: 6 of 6 activities completed, makespan 160.6 s on one slot. **Two or more slots were not measured**, so no speedup is claimed. Repeated runs were not measured.

| Criterion | Result |
| --- | --- |
| C1 Truth recovery (precision and recall ≥ 0.7, best kernel) | **Pass.** Best kernel (8,4,4): precision 0.945, recall 0.961, IoU 0.910, 3 ARs per step. |
| C2 Threshold sweep (labelled area and recall non-increasing) | **Pass.** Labelled pixels 12,635, 10,174, 7,271, 1,134 for `thres_low` 10, 50, 100, 200; recall 0.872, 0.705, 0.504, 0.079; precision stays ≥ 0.996. |
| C3 Background-only null | **Pass.** 0 labelled pixels; the maximum THR anomaly of the background-only field is 24.2 kg m⁻¹ s⁻¹, below the threshold of 50 used in the null run. |
| C4 Artifacts | **Pass.** All PNG, CSV and JSON files exist and are non-empty. |

Kernel sweep at `thres_low` 50: kernel (2,2,2) gives precision 1.00 and recall 0.154 (too small, most of each filament is removed with the background); (4,3,3) gives 1.00 and 0.705; (8,4,4) gives 0.945 and 0.961; (16,6,6) gives 0.509 and 1.00 (too large, background leaks into the anomaly). The kernel scale trades precision against recall, with an intermediate optimum.

Resources: the daemon recorded 1 to 4 Docker samples per activity; observed peak memory was 25.8 (`generate`), 140.8 (`kernel`), 129.5 (`thres`), 43.0 (`nullctl`), 42.0 (`validate`) and 127.1 MiB (`render`). The analysis activities reported an internal resident peak of 186 to 206 MiB. CPU-second estimates of 0.0 appear where only one sample existed. [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv) lists every observed sample; anything absent is `not collected`.

## 7. Limitations and reuse

- Synthetic data only; no reanalysis IVT, no orography input, no AR tracking across time.
- The null is a noisy background-only field, not the uniform IVT of the issue; the zero result holds for this background amplitude only.
- Scores are pixelwise against a mask at half of the filament ridge peak, not axis or centroid errors; the issue's centroid-within-2° criterion was not tested.
- One run on one slot; no repetitions, no 2-slot or speedup measurement, and no DAG/timeline figure.
- To reuse, change the seed, filaments, kernels or thresholds in [`source/study.py`](source/study.py) and bump the workflow version.
