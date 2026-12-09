# Solar module climate stress with PVDeg

How much does modeled photovoltaic module exposure change when air temperature rises, ambient humidity changes, or both? This example compares hot-arid, hot-humid, and temperate synthetic climates over a full 8,760-hour year.

## Start with the inputs

![Seven days of synthetic air temperature, humidity, and plane-of-array irradiance](assets/weather.png)

The same daily heating and sunlight cycles feed the panel-temperature model, but the humidity and seasonal amplitudes differ by climate. The figure shows days 195–201. All calculations use the full year, with the plane-of-array irradiance supplied directly rather than inferred from a site.

## Method and activities

1. **Stage** generates three hourly tables from fixed seasonal and diurnal curves and a humidity perturbation using seed 20261209.
2. **Baseline**, **sweep**, and **dark/dry control** run in parallel. The baseline uses the PVDeg SAPM open-rack glass/polymer temperature model and calculates surface relative humidity from the ambient and module temperatures. The sweep evaluates air temperature offsets of 0, 5, and 10 °C with ambient humidity factors of 0.5, 1, and 1.3. The control holds temperature at 25 °C and sets irradiance and humidity to zero.
3. **Report** checks that warmer scenarios increase exposure, the hot baselines exceed the temperate baseline, the null exposure vanishes, and the sweep values are finite and positive.
4. **Render** produces this page’s figures from the run outputs.

The integrated Arrhenius exposure uses 45 kJ/mol activation energy, a humidity exponent of 1 and an irradiance exponent of 0.5. Humidity is clipped to 0–100% and passed as a fraction. Irradiance is normalized by 1,000 W/m². These parameters produce a **relative exposure score**, not a prediction of percentage power loss, module lifetime, or site suitability.

![Baseline exposure relative to the temperate climate](assets/baseline.png)

Each bar divides the climate’s annual integrated score by the temperate score. The comparison therefore reflects the joint temperature, irradiance, and humidity assumptions.

![Exposure ratios by air temperature offset and humidity scale](assets/sensitivity.png)

Each heatmap cell is normalized to the baseline of the same climate. The humidity response can flatten where relative humidity approaches the imposed cap.

## Run and inspect

Import this workflow’s v1 from AkôFlow Hub and run with Docker. The publication includes a pinned Python base image, PVDeg 0.7.6, and the source and build recipe. It does not need a weather-service API key. See the [baseline table](results/baseline.csv), [full sweep](results/sweep.csv), [null control](results/null.json), and [validation report](results/validation-report.md).

## Authors and references

Rajiv Daxini, Silvana Ovaitt, Martin Springer, Tobin Ford, and Michael Kempe (2026), “PVDeg: a Python package for modeling degradation of solar photovoltaic systems,” *Journal of Open Source Software* 11(127), 10617. [Paper and DOI](https://doi.org/10.21105/joss.10617) · [Source repository](https://github.com/NatLabRockies/PVDegradationTools) · [Software archive](https://doi.org/10.5281/zenodo.23121849).

PVDeg is distributed under the BSD 3-Clause license, copyright 2026 Alliance for Energy Innovation, LLC. Its full notice is included with the workflow source. The weather inputs are synthetic, not NREL/NSRDB observations. This example adapts the library rather than reproducing the paper’s geospatial case study.

## Measured results

4 of 4 scientific checks passed. Annual exposure relative to temperate: hot-arid 1.714×, hot-humid 3.127×, temperate 1.000×. Dark/dry integrated exposure was 0.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| baseline | 37.96 | 259.0 | 4 |
| control | 42.62 | 254.9 | 4 |
| render | 5.34 | 64.8 | 1 |
| report | 2.26 | 54.5 | 1 |
| stage | 12.53 | 12.9 | 1 |
| sweep | 42.56 | 249.2 | 4 |
