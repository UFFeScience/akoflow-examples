# Climate hindcast verification with climpred

How does forecast skill change with lead time, and how does an ensemble compare with persistence and climatology? This workflow generates a synthetic annual anomaly field and 12-member ensembles for 40 initializations, ten lead years, and a 6 × 8 grid.

![Synthetic ensemble at one initialization and deterministic errors by lead](assets/hindcast.png)

The first activity generates synthetic data. Three independent branches then evaluate deterministic skill against persistence and climatology, probabilistic skill against an empirical climatology from 60 earlier years, and perfect-model comparisons between members or between a member and the other members' mean. The last activities evaluate fixed scientific thresholds and render the plots. All hindcast scores use the same initialization years at every lead.

![Probabilistic CRPS, CRPS skill score and Brier score by lead](assets/probability.png)

![Perfect-model member-to-ensemble and member-to-member comparisons](assets/perfect.png)

The synthetic hindcast deliberately incorporates a known valid-year signal with a lead-dependent weight. It is a positive control for verification, not an operational forecasting method, and its skill is not evidence of predictability in a real climate system. The climatology does not have meaningful anomaly correlation when it is constant across initializations. Perfect-model CRPS is only reported for member-to-member comparison, because CRPS needs an ensemble rather than an ensemble mean. No slot-to-slot comparison is included.

## Authors and references

Riley Brady and Aaron Spring (2021), *climpred: Verification of weather and climate forecasts*, **Journal of Open Source Software** 6(59), 2781, [DOI 10.21105/joss.02781](https://doi.org/10.21105/joss.02781). The benchmark uses the MIT-licensed [climpred v2.6.0 source](https://github.com/pangeo-data/climpred/tree/v2.6.0) and follows the [verification alignment](https://climpred.readthedocs.io/en/v2.6.0/alignment.html) and [comparison conventions](https://climpred.readthedocs.io/en/stable/comparisons.html).

This is an original benchmark, not a replication of a CESM or MPI-ESM dataset. The synthetic NetCDF data, tables and figures may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import the definition with a local Docker runtime. The container build pins the analysis packages. The workflow does not download data at runtime.

## Measured results

4 of 4 scientific checks passed. Initialized ACC fell from 0.994 at lead 1 to 0.598 at lead 10. Lead-1 CRPS skill relative to independent climatology was 0.825.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| deterministic | 19.49 | 47.9 | 1 |
| perfect | 23.47 | 47.4 | 1 |
| probabilistic | 24.48 | 266.7 | 2 |
| render | 9.76 | 41.4 | 1 |
| report | 22.93 | 83.2 | 2 |
| stage | 30.94 | 126.1 | 3 |
