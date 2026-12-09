# How streamflow metrics respond to bias and delay

Can a model look good on one flow metric and poor on another? This workflow evaluates five years of positive daily streamflow generated from a seasonal cycle and synthetic storms with exponential recessions. The reference is inspired by tropical wet–dry seasonality but represents no observed river or basin. All inputs use seed 42.

![Five years of synthetic flow and a wet-season comparison](assets/hydrograph.png)

The lower panel shows how a 20% volume increase differs from a five-day delay. The delay preserves the shape of each storm but shifts its peak.

## Workflow

After generating the reference, three branches run in parallel. The bias branch scales the hydrograph from 0.8× to 1.2×. The timing branch tests delays of 0, 1, 2, 3, 5 and 7 days on the same evaluation window, with no circular wrap. The baseline branch checks exact agreement, a constant mean-flow control and a conversion from cubic metres to litres per second. The report evaluates the checks and the final activity renders the figures.

![Metric sensitivity to volume bias and delay](assets/sensitivity.png)

The plots compare Nash–Sutcliffe efficiency (NSE), Kling–Gupta efficiency (KGE) and the revised KGE′. HydroEval's percent bias is positive when the simulated total is below the reference total. KGE is not reported for the constant control because correlation with a constant is undefined.

![Sensitivity of NSE and KGE under three flow transformations](assets/transforms.png)

Raw, square-root and inverse transformations weight flow regimes differently. These curves describe one synthetic reference and are not a field validation or a general ranking of scoring functions.

## Run and inspect

Import this revision from the AkôFlow Hub and run in real mode with Docker. The recipe pins HydroEval 0.1.0. The validation JSON and the bias and delay CSVs contain the measured scores. The execution measurements are from one run.

## Author and references

Thibault Hallouin (2021), *hydroeval: an evaluator for streamflow time series in Python*, Zenodo. [Version DOI](https://doi.org/10.5281/zenodo.4709652) · [Documentation](https://thibhlln.github.io/hydroeval/)

The workflow credits Hallouin and the [HydroEval contributors](https://github.com/ThibHlln/hydroeval). HydroEval and the accompanying analysis source are GPL-3.0. The [full licence text](source/COPYING) is bundled with the source. The generated hydrograph and figures are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

5 of 5 scientific checks passed. At seven days of delay, raw NSE was 0.092 and raw KGE was 0.547. The constant-mean baseline returned NSE 0.000; converting m³/s to L/s multiplied RMSE by 1000.0.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| baseline | 4.52 | 41.3 | 1 |
| bias | 3.75 | 39.6 | 1 |
| lag | 4.53 | 40.9 | 1 |
| render | 4.30 | 40.0 | 1 |
| report | 2.38 | 39.1 | 1 |
| stage | 2.97 | 31.5 | 1 |
