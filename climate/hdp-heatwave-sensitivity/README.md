# Heatwave definitions on a synthetic temperature grid

How much does the number of heatwave days depend on the temperature percentile and minimum event duration? This example uses the Heatwave Diagnostics Package (HDP) 1.1.1 and a 10 × 10 synthetic daily maximum-temperature grid. It contains no station observations or climate projections.

![Synthetic daily maximum temperature and percentile thresholds at one grid cell](assets/input.png)

HDP estimates seasonal percentiles from 30 synthetic no-leap baseline years. The ten-year test field stays below the lowest threshold except during three planted warm spells of 5, 7, and 10 days in year 3. Their amplitude varies across the grid to separate detection at different percentiles.

## Workflow

Stage computes the seasonal threshold fields and exports the synthetic input bundle. Three independent activities run the HDP event kernel to recover the planted events, compare percentiles 90, 95, and 99 crossed with minimum durations of 3, 5, and 7 days, and test a below-threshold control. Events cannot bridge a cool-day gap. Report checks exact baseline recovery, non-increasing heatwave days along each sweep axis, and zero detected days in the control. Render generates these plots.

![Heatwave-day maps at the least and most restrictive tested definitions](assets/maps.png)

Both panels use the same color scale. The comparison shows how a definition change alters detected heatwave days even though the underlying test temperatures do not change.

![Mean heatwave days across all nine definitions](assets/sweep.png)

Each number is the mean count of detected event days per grid cell across the test period. It is not a climatological estimate.

## Run and inspect

Import this v1 publication in AkôFlow Hub and run it with Docker. The image pins HDP and the input runs without external data or runtime credentials. Inspect the [synthetic temperatures and threshold grid](results/climate.npz), [baseline metric arrays](results/baseline.npz), [parameter sweep](results/sweep.csv), and [validation summary](results/validation.json).

## Authors and reference

Cameron Cummins and Geeta Persad (2026), “Heatwave Diagnostics Package: Efficiently Compute Heatwave Metrics Across Parameter Spaces,” *Journal of Open Source Software* 11(118), 8111. [DOI](https://doi.org/10.21105/joss.08111) · [Source repository](https://github.com/AgentOxygen/HDP) · [Software archive](https://doi.org/10.5281/zenodo.18354742).

The [MIT license notice](source/HDP-LICENSE) accompanies the build. This is a controlled test of threshold and event counting, not a reproduction of the paper's observational analyses.

## Measured results

4 of 4 scientific checks passed. Exact planted-event recovery in 100 of 100 grid cells. Null control: 0 events and 0 days. The mean heatwave-day count was 22.00 at p90/3 days and 9.39 at p99/7 days.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 28.89 | 189.2 | 3 |
| null | 36.08 | 142.0 | 4 |
| sweep | 35.24 | 146.5 | 3 |
| baseline | 34.52 | 146.1 | 3 |
| report | 2.06 | — | 0 |
| render | 5.35 | 28.4 | 1 |
