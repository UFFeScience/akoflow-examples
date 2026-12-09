# D8 drainage across depressions with WhereTheWaterFlows.jl

What changes in a drainage network when isolated pits are connected to an outlet? This example runs WhereTheWaterFlows.jl 0.15.0 on deterministic synthetic elevation grids, comparing unmodified routing with the library's breach routing.

![Input elevation and contributing area before and after routing through pits](assets/routing.png)

The first panel shows the synthetic multi-basin terrain. The other panels use the same log scale to compare how many cells contribute to each location. Breach routing changes the routing graph rather than exporting a new elevation raster.

## Workflow and checks

Three activities start independently. Baseline compares the two routing modes on a 256 × 256 grid with planted depressions. Sweep varies the grid size (64, 128 and 256 cells per side) and the nominal depth of the stronger depression (0, 4, 12 or 24 synthetic units). Ramp compares contributing area on a plane with an exact count. Report tests conservation at boundary outlets, complete routing to an outlet, removal of internal outlets in the baseline, and exact ramp accumulation. Render publishes the maps and the animation.

![Outlet catchments after breach routing](assets/catchments.png)

Each color denotes a routed catchment. Colors distinguish labels and carry no numerical or hydrological meaning.

![Four routed accumulation maps as the synthetic depression deepens](assets/pit-depth.gif)

The four frames are different model inputs on the same 128 × 128 grid, not time steps of a flood. The color scale is fixed across frames so changes in accumulation can be compared directly.

## Run and inspect

Import this v1 publication in AkôFlow Hub and run with Docker. The pinned Julia package and input generation are in the workflow. Compare the [input DEM](results/dem.csv), [before](results/before.csv) and [after](results/after.csv) accumulation grids, the [sweep](results/sweep.csv), and the [validation](results/validation.json). The grid is unit-weighted, so reported area is in contributing cells and not square metres or measured discharge.

## Authors and reference

Mauro A. Werder and Christophe Ogier (2026), “WhereTheWaterFlows.jl: Hydrological flow routing on digital elevation models in Julia,” *Journal of Open Source Software* 11(126), 10834. [Paper and DOI](https://doi.org/10.21105/joss.10834) · [Source](https://github.com/mauro3/WhereTheWaterFlows.jl) · [Software archive](https://doi.org/10.5281/zenodo.23221090).

The [upstream MIT license notice](source/WATERFLOWS-LICENSE) accompanies the build. This example uses generated surfaces, not a surveyed watershed or observations of flooding.

## Measured results

4 of 4 scientific checks passed. The baseline had 2 interior outlets before breach routing and 0 after. Maximum boundary area residual: 0 cells. Maximum interior ramp error: 0 cells across the analytic control.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| baseline | 71.75 | 266.5 | 6 |
| ramp | 70.97 | 388.4 | 6 |
| render | 12.33 | 18.7 | 1 |
| report | 3.49 | 19.3 | 1 |
| sweep | 71.54 | 229.1 | 7 |
