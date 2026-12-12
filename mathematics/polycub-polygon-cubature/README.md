# Numerical integration over polygons with polyCub on synthetic domains

Hub: HUB_URL · `HUB_URI`

## 1. Overview

Integrating a smooth function over a polygon is a basic task in spatial statistics. This workflow uses the R package polyCub to integrate an isotropic Gaussian density over three synthetic polygons (a square, an L-shape and a square with a hole) for three bandwidths (sigma 0.15, 0.30, 0.60). It asks three questions:

1. Does the product-Gauss rule (`polyCub.SV`, 5 to 40 nodes) agree with the radial rule (`polyCub.iso`)?
2. Does the midpoint rule over a pixel image converge as the pixel size shrinks?
3. Do the rules return the exact area for a constant integrand and 0 for the zero integrand?

All polygons and integrands are generated inside the workflow. They are **synthetic and deterministic**; no external data are used. The page shows the polygon domains, convergence curves, an error-versus-runtime plot, and the measured one-slot and two-slot timelines. All result tables are downloadable CSV files.

## 2. Provenance and credits

Sebastian Meyer, "polyCub: An R package for Integration over Polygons," *Journal of Open Source Software* 4(34), 1056 (2019), [doi:10.21105/joss.01056](https://doi.org/10.21105/joss.01056). Package: [polyCub on CRAN](https://cran.r-project.org/package=polyCub), version 0.9.4 (pinned), licensed GPL-2. The workflow also uses spatstat.geom 3.3-2 and jsonlite 1.8.8, on the pinned image `rocker/r-ver:4.4.1`.

What was adapted: a new batch script (`source/study.R`) calls the package's public functions on generated polygons. This is a method demonstration for catalog purposes, not a reproduction of a published table. The synthetic inputs carry no third-party data terms.

Issue: [UFFeScience/akoflow-community-explorer#1373](https://github.com/UFFeScience/akoflow-community-explorer/issues/1373).

## 3. Workflow

Six activities, three independent branches after `prepare-polygons`:

- `prepare-polygons`: builds the three polygons and checks their areas.
- `sv-gauss-sweep`, `midpoint-sweep`, `iso-and-null`: the three cubature branches (parallel).
- `aggregate-and-validate`: merges results and evaluates the acceptance criteria.
- `render-gallery`: draws the figures and a results bundle.

The image is rebuilt from the recipe in [source/](source/) (`source.type: build`). Workflow file: [workflow.yaml](workflow.yaml).

![DAG and measured timelines](assets/dag-and-slot-timeline.png)

## 4. Run and import

Import the run from the Hub link above into AkôFlow, or resubmit with [run.sh](run.sh) using [plan-one-slot.yaml](plan-one-slot.yaml) (1 slot, reference) or [plan-two-slot.yaml](plan-two-slot.yaml) (2 slots). Each activity is limited to 1 CPU and 960 MiB.

## 5. Inputs and outputs

Inputs: [inputs-synthetic/](inputs-synthetic/) (`polygons_meta.json`, synthetic polygons and settings; seed 42 recorded, no random numbers are used). Outputs: [results/](results/) (CSV and JSON tables), `outputs/` (figures and `results-bundle.tar.gz`, attached to the Hub run), [evidence/](evidence/) (run records).

## 6. Measured results

All six acceptance criteria passed ([validation_report.json](results/validation_report.json)):

| Criterion | Observed | Tolerance | Result |
|---|---|---|---|
| C1 SV (40 nodes) vs iso, max relative error | 1.6e-15 | 1e-6 | pass |
| C2a midpoint error decreases with finer pixels | all cases monotone | — | pass |
| C2b midpoint finest pixel, max relative error | 9.3e-4 | 1e-2 | pass |
| C3a constant 1: max absolute error | 2.0e-15 | 1e-10 | pass |
| C3b zero integrand: max absolute error | 0 | 1e-15 | pass |
| C4 no NaN or Inf | none | — | pass |

Operational measurements (daemon runs, 6 of 6 activities completed in both):

| Profile | Makespan | Slots used |
|---|---|---|
| 1 slot (reference) | 67.0 s | 1 |
| 2 slots | 59.8 s | 2 |

The two-slot run was about 11 percent faster. It is a single run of each profile, so this is indicative, not a benchmark. Only the `midpoint-sweep` branch moved to the second slot. The result tables are identical between the two runs except the runtime column of `cubature_summary.csv` ([determinism.csv](results/determinism.csv)).

Resource sampling: the daemon recorded one sample per activity. Observed peak memory was 74 to 132 MiB. CPU seconds read 0 in that single sample, so there is **no usable CPU measurement**. All samples are in [cpu-memory-series.csv](results/cpu-memory-series.csv), per-activity values in [activity-metrics.csv](results/activity-metrics.csv), and timings in [activity-timeline.csv](results/activity-timeline.csv).

## 7. Images and walkthrough

![Polygon domains](assets/fig1_polygon_domains.png)

![Convergence curves](assets/fig2_convergence_curves.png)

![Error versus runtime](assets/fig3_error_vs_runtime.png)

Reading the figures: the first shows the three domains; the second shows the error of each rule against its parameter (nodes or pixel size); the third shows the accuracy each rule reaches for its runtime.
