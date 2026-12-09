# Power-law tail recovery and model discrimination

Can a tail-fitting algorithm recover a known exponent and distinguish a power law from other distributions? This benchmark uses three synthetic samples of 5,000 values each. The power-law sample contains 4,000 Pareto-tail values with exponent 2.5 above a cutoff of 10 and 1,000 uniform body values below the cutoff. The controls are lognormal (log-location 2, log-scale 1.5) and exponential (mean 10). The generator uses seed 2026.

![Empirical and fitted conditional tail survival curves](assets/ccdf.png)

The empirical survival curves show the actual generated inputs above the common floor of 10. A nearly straight log–log curve is not, by itself, evidence for a power law.

## Workflow

Staging generates the three samples and a tenfold-scaled copy of the power-law sample. Three branches run independently. The first learns the tail cutoff by minimizing Kolmogorov–Smirnov distance. The second compares power law against exponential, lognormal and truncated power law, using the same cutoff of 10 on each dataset so that competitors see the same tail. The third fits the original and scaled samples with independently selected cutoffs. The report evaluates the planned checks and the last activity renders three figures.

![Signed log-likelihood ratios and p-values](assets/comparisons.png)

Positive ratios favour power law. The nested comparison against truncated power law uses the library's nested test. Relative likelihood tests compare candidate models, but do not certify absolute goodness of fit.

![Kolmogorov–Smirnov distances across candidate cutoffs](assets/cutoff.png)

The dashed line marks the selected threshold and the dotted line marks the true generator cutoff.

## Run and inspect

Import this revision from the AkôFlow Hub and run it in real mode with Docker. The image recipe pins powerlaw 2.0.0. The validation JSON documents recovery and invariance, and the comparison CSV lists all model tests. This is one seeded dataset per generator, not a Monte Carlo study of false-positive rates.

## Authors and reference

Jeff Alstott, Ed Bullmore, and Dietmar Plenz (2014), “powerlaw: A Python Package for Analysis of Heavy-Tailed Distributions,” *PLOS ONE* 9(1), e85777. [DOI](https://doi.org/10.1371/journal.pone.0085777)

The fits use [powerlaw](https://github.com/jeffalstott/powerlaw), released under the MIT license. The synthetic samples and original figures are offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

7 of 7 scientific checks passed. The selected cutoff was 10.197, the exponent was 2.477, and KS distance was 0.0107. Tenfold scaling changed the exponent by 0.00e+00.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| comparisons | 17.30 | 82.3 | 2 |
| invariance | 16.21 | 64.2 | 2 |
| recovery | 10.47 | 31.7 | 1 |
| render | 7.00 | 38.8 | 1 |
| report | 2.87 | 37.5 | 1 |
| stage | 4.70 | 33.4 | 1 |
