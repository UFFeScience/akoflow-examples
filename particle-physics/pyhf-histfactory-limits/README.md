# Signal-strength limits with pyhf and HistFactory

How does background uncertainty change an upper limit on signal strength? This workflow uses synthetic binned counts to compare profile-likelihood limits, then checks that an independent zero-signal bin does not alter inference. The fixtures resemble a particle-physics counting experiment, but contain no detector data and make no physical exclusion claim.

![Synthetic counting data, background and nominal signal templates](assets/inputs.png)

The stacked bars show the expected background and the signal contribution at unit strength. The points are fixed synthetic counts, not randomly sampled observations.

## Workflow

The first activity writes the model specifications. Three branches then run independently:

- **CLs scan** evaluates the two-bin model with per-bin shape uncertainties, computes asymptotic observed and expected CLs curves, and solves for the 95% upper limits.
- **Systematic sensitivity** profiles a four-bin signal template under four correlated background normalization uncertainties, with independent per-bin statistical errors.
- **Controls** compares the observed and median expected CLs under background-only Asimov data, then adds an independent bin with zero signal and no shared nuisance parameter to a nuisance-free model.

The report records each tolerance. The final activity renders the figures.

![Observed CLs and median expected CLs with one- and two-sigma bands](assets/bands.png)

A crossing of the horizontal 0.05 line gives the upper limit. The bands describe background-only expectations under the asymptotic model, not fluctuations measured in an experiment.

![Limit sensitivity and profile likelihood under background uncertainty](assets/systematics.png)

The tested normalization uncertainties are 2%, 5%, 10% and 20%. These results apply to the chosen synthetic model.

## Run and inspect

Import this version from the AkôFlow Hub and run in real mode with Docker. The bundled image recipe pins pyhf 0.8.0. The validation JSON records the checks, and the summary CSV reports the limits. Execution metrics are from one run.

## Authors and reference

Lukas Heinrich, Matthew Feickert, Giordon Stark, and Kyle Cranmer (2021), “pyhf: pure-Python implementation of HistFactory statistical models,” *Journal of Open Source Software* 6(58), 2823. [DOI](https://doi.org/10.21105/joss.02823)

The inference engine is provided by the [pyhf contributors](https://github.com/scikit-hep/pyhf), under Apache-2.0. Synthetic model inputs are offered under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) and original figures under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

9 of 9 scientific checks passed. The two-bin observed and median expected 95% upper limits were 1.012 and 1.062. Across 2%, 5%, 10%, and 20% normalization uncertainty, the limits were 0.759, 0.794, 0.881, 1.020.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| controls | 10.70 | 34.3 | 1 |
| render | 5.86 | 35.5 | 1 |
| report | 3.87 | 35.0 | 1 |
| scan | 13.52 | 32.1 | 1 |
| stage | 6.56 | 32.0 | 1 |
| systematic | 27.25 | 84.4 | 3 |
