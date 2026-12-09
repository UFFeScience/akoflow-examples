# AmesCAP pressure interpolation in a synthetic Mars atmosphere

How much error does interpolation from an Ames-style hybrid grid introduce into a zonal temperature profile? This benchmark uses NASA AmesCAP's `fms_press_calc` and `vinterp` on a synthetic atmosphere with a known analytical reference, so the error can be measured directly. The zonal reduction is the arithmetic mean across the uniformly spaced longitudes.

![Near-surface temperature and surface pressure in the input](assets/input.png)

## Workflow and assumptions

The generated NetCDF has three synthetic season labels (solar longitudes 0°, 90° and 270°) and an isothermal control, with 12 sols per regime and a 36 × 72 horizontal grid. Each column uses 24 native hybrid levels. Surface pressure varies in space and time. Temperature is quadratic in log pressure plus a meridional term, an evolving longitudinal wave that has exactly zero zonal mean, and a time term. The synthetic parameters are deliberately stronger at 270°. This is not a simulation of measured dust or an observational Mars dataset.

1. **Stage** builds the synthetic NetCDF, input manifest and maps.
2. **Baseline** interpolates to 610, 300, 100, 30 and 10 Pa and compares zonal temperature to the analytical reference.
3. **Sweep** compares three logarithmic target grids at each of the three season labels.
4. **Null** verifies that 210 K and zero wind remain constant through interpolation.
5. **Report** checks the criteria and **render** generates the pressure cross-sections and a three-frame seasonal GIF with a fixed color scale.

The three analysis activities can run independently. The workflow uses one measured execution on the installed Docker daemon. It does not claim byte identity across separate runs or a multi-profile speedup. After image preparation the scientific activities run offline.

## Results

All six AkôFlow activities completed. 5 of 5 scientific checks passed. Baseline RMSE was 0.00336403 K and maximum error was 0.00449471 K. Across the nine sweep cases, maximum RMSE was 0.00363329 K. Coarse-grid meridional contrast increased from 9.96 K at 0° to 18.93 K at 270°. The control had maximum temperature and wind errors of 2.84e-14 K and 0 m/s.

![Zonal temperature and its error relative to the analytical profile](assets/pressure.png)

![Seasonal changes in the synthetic zonal temperature profile](assets/seasons.gif)

[Validation](results/validation.json) · [Baseline](results/baseline.json) · [Zonal profiles](results/baseline-zonal.csv) · [Sweep](results/sweep.csv) · [Null](results/null.json) · [Input manifest](results/input.json)

To generate the workflow definition locally, run `python3 scripts/create_workflow.py > workflow.json` and import it into the AkôFlow Docker environment, or use the published Hub version.

## Authors and reference

Courtney M. L. Batterson, Richard A. Urata, Alexandre M. Kling, Victoria L. Hartwick, and Melinda A. Kahre, “Community Analysis Pipeline: A Python package for processing Mars climate model data,” *Journal of Open Source Software* 11(127), 11057 (2026), [doi:10.21105/joss.11057](https://doi.org/10.21105/joss.11057). The upstream authors are credited for AmesCAP, not for the synthetic inputs or benchmark results. The pinned upstream source is MIT-licensed. This adaptation's synthetic inputs and derived tables are CC0-1.0 and generated figures are CC BY 4.0.

[Upstream code at the pinned revision](https://github.com/NASA-Planetary-Science/AmesCAP/tree/50580cb886e3f162caacdde21d2a0d039a172ebc)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 6.64 | 33.7 | 1 |
| sweep | 10.83 | 11.9 | 1 |
| baseline | 6.90 | 33.8 | 1 |
| null | 6.75 | 38.4 | 1 |
| report | 2.82 | 40.7 | 1 |
| render | 7.30 | 40.9 | 1 |
