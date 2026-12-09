# How deep does anthropogenic carbon reach in the ocean?

This AkôFlow workflow uses TRACE-Python 1.0.0 to estimate anthropogenic dissolved inorganic carbon from location, depth, salinity, potential temperature, and sampling year. The inverse-Gaussian transit-time model accounts for the lag between atmospheric CO₂ and the water sampled at depth. The hydrographic profiles are **synthetic**, so the plots illustrate the estimator and its response to changing inputs. They are not observations or regional carbon budgets.

![Synthetic temperature and salinity profiles for the three regions](assets/hydrography.png)

## Workflow and controls

Prepare generates 12 depths per region for the North Atlantic, Southern Ocean and Equatorial Pacific. Three independent analyses then compute the 2020 depth profiles, a three-year by three-trajectory inventory sweep, and the 1800 controls. The sweep uses TRACE's bundled Historical/Linear, SSP2-4.5 and SSP3-7.0 trajectories for 1995, 2010 and 2025. These are sensitivity experiments, not independent historical reconstructions. The inventory is integrated from 10 to 4,000 m with seawater density computed using TEOS-10.

The historical 1800 estimate uses the actual values from TRACE's input curve, which need not equal the reference concentration. A second 1800 calculation sets the forcing difference to zero by construction and tests the implementation separately. Report checks both controls and the depth and scenario response. Render generates the gallery.

![Estimated anthropogenic carbon profiles in 2020 and the historical 1800 control](assets/profiles.png)

![Carbon column inventory by trajectory and sampling year for each synthetic profile](assets/inventory.png)

## Authors and references

- Daniel E. Sandborn, Brendan R. Carter, Mark J. Warner, and Larissa M. Dias (2026), “TRACE-Python: tracer-based rapid anthropogenic carbon estimation implemented in Python (version 1.0),” *Geoscientific Model Development*, 19, 5961–5978. [Article and DOI](https://doi.org/10.5194/gmd-19-5961-2026)
- This workflow uses the MIT-licensed [TRACE-Python v1.0.0 source release](https://github.com/d-sandborn/TRACE/tree/3e23778f6af6411e4e16d4c7e84c6a5bcf6ce581). Its bundled atmospheric forcing tables and model coefficients are used as shipped. The generated hydrographic inputs are synthetic.

## Measured results

All six AkôFlow activities completed. 4 of 6 scientific checks passed. The historical 1800 control reached 1.33 µmol/kg in absolute magnitude. The exact zero-forcing control reached 0 µmol/kg. Checks not met include monotone attenuation, historical 1800 near zero.

[Inputs](results/hydrography.csv) · [Validation details](results/validation.json) · [Baseline profiles](results/baseline.csv) · [Scenario sweep](results/sweep.csv) · [Controls](results/null.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| community-trace1159-v2-prepare | 3.16 | 26.1 | 1 |
| community-trace1159-v2-sweep | 38.88 | 304.2 | 4 |
| community-trace1159-v2-null | 35.71 | 218.6 | 3 |
| community-trace1159-v2-baseline | 33.84 | 214.3 | 3 |
| community-trace1159-v2-report | 2.81 | 13.0 | 1 |
| community-trace1159-v2-render | 8.94 | 33.0 | 1 |
