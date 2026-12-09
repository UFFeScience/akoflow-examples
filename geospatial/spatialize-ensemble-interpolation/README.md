# Ensemble spatial interpolation with Spatialize

How well does a partition ensemble reconstruct a spatial field from scattered observations, and do its empirical intervals cover the held-out surface? This workflow compares a smooth anisotropic field with independent white noise on a 64 × 64 grid.

## Author / reference

Felipe Navarro, Alvaro F. Egaña, Alejandro Ehrenfeld, Felipe Garrido, María Jesús Valenzuela, and Juan F. Sánchez-Pérez (2026), “Spatialize v1.0: a Python/C++ library for ensemble spatial interpolation,” *Geoscientific Model Development* 19, 4633–4660, [doi:10.5194/gmd-19-4633-2026](https://doi.org/10.5194/gmd-19-4633-2026). This method adaptation uses [Spatialize 1.3.0](https://pypi.org/project/spatialize/1.3.0/), with [upstream source](https://github.com/alges/spatialize) under Apache-2.0. Synthetic data and summaries are CC0-1.0. The figures are CC BY 4.0.

## Workflow

1. Generate the synthetic field and nested sets of 100, 250, and 500 sample points. Independently draw training and held-out white noise.
2. Run three branches. Reconstruct the smooth field at 250 points, sweep three sample counts by three ensemble sizes, and test the same estimator on the noise control.
3. Report held-out accuracy, empirical 90% coverage, and the association between member spread and distance to the nearest sample. Render reconstruction maps and sweep results.

The estimator uses Mondrian partitions and local inverse-distance weighting. Intervals are the 5th and 95th percentiles of the finite ensemble estimates, not calibrated posterior guarantees. Reported scores use the grid cells with finite predictions and include their count. The workflow records a single successful CPU Docker execution and does not claim a cross-profile or repeated hash comparison.

## Input and results

![Synthetic field and scattered samples alongside the reconstruction](assets/reconstruction.png)

![Empirical interval width, nearest-sample distance, and white-noise prediction](assets/uncertainty.png)

![Held-out error across the nine sampling and ensemble configurations](assets/sweep.png)

## Reproduce

Generate a workflow JSON with `python3 scripts/create_workflow.py` and import it into AkôFlow. The image uses the Python 3.14 Linux wheel for the native Spatialize extension.

## Measured results

All six AkôFlow activities completed. 3 of 4 scientific checks passed. Baseline R² was 0.918, empirical interval coverage was 66.2%, and the white-noise R² was -0.217. With 250 partitions, moving from 100 to 500 observations changed RMSE by a reduction of 34.0%. Criteria not met: calibration.

[Validation details](results/validation.json) · [Sweep results](results/sweep.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 10.78 | 19.9 | 1 |
| sweep | 43.07 | 148.7 | 4 |
| null | 17.50 | 50.0 | 1 |
| baseline | 14.59 | 49.7 | 1 |
| report | 8.68 | 35.9 | 1 |
| render | 8.12 | 52.9 | 1 |
