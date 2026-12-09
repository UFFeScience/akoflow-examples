# Wind turbine and farm power sensitivity

How do assumptions about wind at hub height, air density, and wake effects change an estimate of annual wind production? This benchmark generates 8,760 synthetic hourly observations at two measurement heights, then runs three independent windpowerlib analyses before validating and plotting the results.

![Synthetic wind at both measurement heights and monthly energy under three extrapolation models](assets/extrapolation.png)

The extrapolation branch compares logarithmic, Hellman and linear estimates for an Enercon E‑126/4200 at 135 m. The density branch compares the uncorrected reference curve against barometric and ideal-gas corrections. The farm branch uses three Enercon and two Vestas V90/2000 turbines and compares unwaked output, `dena_mean` wake losses, and the same wake model with smoothing. The V90 is modeled at the bundled 80 m hub height. The workflow reports simulated energy in MWh, capacity factors, ramp-rate variability, and physical checks. No second slot-profile run is included.

![Hub-height density correction changes the spread of power estimates at a given wind speed](assets/density.png)

![Monthly farm energy and distributions of hourly power changes](assets/farm.png)

## Authors and references

Sabine Haas, Uwe Krien, Birgit Schachler, Velibor Zeli, Florian Maurer, Kumar Shivam, Francesco Witte, Sasan Jacob Rasti, and Stephen Bosch (2024), *wind-python/windpowerlib: Update release*, [Zenodo software archive](https://doi.org/10.5281/zenodo.10685057). See the [upstream v0.2.2 source](https://github.com/wind-python/windpowerlib/tree/v0.2.2) and [model documentation](https://windpowerlib.readthedocs.io/en/stable/model_description.html). The library code is MIT-licensed. Turbine curves and specifications are credited to the OpenEnergy Database turbine library bundled with windpowerlib, and the wake profile to the upstream implementation of the dena-Netzstudie II mean curve. Upstream data and attribution retain their original terms.

The weather is original synthetic forcing, not a site measurement or a production forecast. No upstream figures are reproduced. The workflow-generated figures and synthetic weather are available under CC BY 4.0 with attribution to the AkôFlow Community Explorer. The wake curves are representative scenarios, not a layout-specific wake model.

## Reproduce

Generate the portable definition with `python3 scripts/create_workflow.py > workflow.json`, then import it into AkôFlow and use a local Docker runtime. The pinned image build obtains dependencies, and activities run offline using the bundled turbine library and synthetic weather generated with seed 20260402.

## Measured results

Relative to the unwaked farm model, dena_mean changed annual energy by -8.36%. The ramp-rate standard deviation after smoothing was 91.58% of the unsmoothed wake scenario. The log profile matched the analytical result to 0 m/s. 5 of 6 scientific checks passed. Checks outside target: bounds. The largest modeled farm value was 16.6154 MW against a nominal 16.6 MW. The raw curve output is preserved, with no clipping.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured one sample per activity. Its CPU-time estimates are zero for these single-sample series and should not be interpreted as zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| density | 6.10 | 77.8 | 1 |
| extrapolation | 5.58 | 40.8 | 1 |
| farm | 5.88 | 61.0 | 1 |
| render | 6.38 | 34.8 | 1 |
| stage | 5.31 | 35.5 | 1 |
| validate | 3.60 | 40.2 | 1 |
