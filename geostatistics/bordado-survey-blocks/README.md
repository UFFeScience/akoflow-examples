# Survey geometry and spatial leakage with Bordado

How far is a test point from the training data when the split holds out whole spatial blocks? This benchmark generates 5,000 points along 25 jittered synthetic flight lines over a South American bounding box. The points are simulated coordinates, not observations. The survey uses seed 20260601 and needs no external data.

![Synthetic flight-line input with grid nodes and profiles](assets/survey.png)

The input tracks are shown with the adjusted grid nodes. The straight longitude–latitude segment and the spherical great circle connect the same endpoints, but the great circle curves in this coordinate view.

## Workflow

One activity generates survey coordinates. Three branches then run independently in parallel:

- **Geometry** tests endpoint preservation, containment, profile spacing and great-circle arc length against the Haversine distance.
- **Blocks** assigns 0.5°, 1° and 2° blocks with Bordado and holds out whole occupied blocks. It compares their nearest-training-point distances with a pointwise random holdout. Distances are measured on a sphere rather than in raw degrees.
- **Windows** measures coverage under two rolling-window configurations and tests a 37° rotation followed by its inverse. It uses local equirectangular coordinates in kilometres.

The report evaluates the proposed scientific thresholds and the final activity renders the figures.

![Random and block holdouts alongside nearest training point distance distributions](assets/leakage.png)

The distance curves are a measure of spatial separation, not predictive error. A block boundary is not a buffer. Adjacent blocks can still contain near neighbours, and one holdout per size cannot establish a general monotonic relationship.

![Number of observations inside each rolling window](assets/coverage.png)

Points mark window centres and colour gives the number of observations inside the window. Bordado adjusts the requested overlap slightly when necessary to fit the region.

## Run and inspect

Import this version from the Hub and run in a Docker execution environment. The source recipe pins Bordado 0.6.0. The validation JSON records checks and measurements, and the summary CSV contains the held-out distance statistics. The published metrics describe one real AkôFlow run, not a slot-speedup experiment.

## Authors and reference

Fatiando a Terra Project, Arthur Siqueira-Macedo, Santiago Rubén Soler, Matthew D. Tankersley, and Leonardo Uieda (2026), *Bordado v0.6.0: Create, manipulate, and split coordinates*. [Version DOI](https://doi.org/10.5281/zenodo.24791597) · [Project DOI](https://doi.org/10.5281/zenodo.15051755) · [Project documentation](https://www.fatiando.org/bordado/) · [Source release](https://github.com/fatiando/bordado/releases/tag/v0.6.0)

This workflow adapts Bordado's coordinate generation and splitting routines, released under [BSD-3-Clause](https://github.com/fatiando/bordado/blob/v0.6.0/LICENSE.txt). Its synthetic survey and original figures are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

7 of 8 scientific checks passed. Median nearest-training distances in km (random, 0.5°, 1°, 2°) were 10.38, 24.50, 38.68, 78.06. The great-circle arc was 2738.45 km, and the maximum rotation round-trip error was 3.41e-13 km. Checks outside target: triple_median.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| blocks | 9.02 | 47.3 | 1 |
| geometry | 4.93 | 47.3 | 1 |
| render | 7.35 | 48.0 | 1 |
| report | 3.72 | 25.4 | 1 |
| stage | 3.99 | 27.4 | 1 |
| windows | 8.09 | 40.5 | 1 |
