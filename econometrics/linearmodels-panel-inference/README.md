# Panel effects and instrumental variables with linearmodels

When do fixed effects or an instrumental variable recover a slope that a simpler estimator misses? This benchmark generates two balanced panels with 200 entities across 12 periods and a separate instrumental-variable fixture with 2,400 observations. The panel slopes are 2.50 and −1.20. The IV slope is 1.80. Data are synthetic, with seed 42.

![Entity means and structural residuals in both synthetic panels](assets/inputs.png)

The panels differ in whether the entity effect is generated independently of the covariates. The plotted structural residual removes the known simulated slopes, rather than a fitted value.

## Workflow

The first activity stages the three datasets. Three branches run independently:

- **Correlated panel** compares entity fixed effects and random effects and tests their slope difference.
- **Instrumental variables** compares naive OLS with IV2SLS using robust standard errors, with an unadjusted first-stage F statistic and a Wu–Hausman endogeneity diagnostic.
- **Orthogonal panel** repeats the panel estimators and checks whether reordering rows changes the estimates or specification statistic.

The workflow computes a classical Hausman comparison from the two fitted covariance matrices rescaled to a common residual variance. It reports the statistic only when the resulting difference is positive definite. The final activities evaluate the checks and render the figures.

![Fixed and random effects estimates against known slopes](assets/panel.png)

Intervals are approximate pointwise 95% intervals using the reported standard errors.

![Naive OLS and IV2SLS estimates on the endogenous fixture](assets/iv.png)

The instrument is valid by construction in the generator. A strong first stage alone would not establish validity on observational data.

## Run and inspect

Import this revision from the AkôFlow Hub and execute it in real mode with Docker. The container pins linearmodels 7.1. The validation JSON and summary CSV contain the estimates and diagnostics. These results describe a single synthetic run.

## Authors and reference

Jerry A. Hausman (1978), “Specification Tests in Econometrics,” *Econometrica* 46(6), 1251–1271. [DOI](https://doi.org/10.2307/1913827)

The estimators are provided by Kevin Sheppard and the [linearmodels contributors](https://github.com/bashtage/linearmodels), under the NCSA Open Source License. The generated data and original figures are offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

8 of 8 scientific checks passed. The correlated-panel x₁ slope was 2.481 (fixed effects) and 3.255 (random effects), versus 2.500. Naive OLS and IV2SLS estimated 2.382 and 1.782 versus 1.800, with first-stage F 3611.3.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| correlated | 11.16 | 29.0 | 1 |
| iv | 12.29 | 42.5 | 1 |
| orthogonal | 11.31 | 23.2 | 1 |
| render | 6.25 | 53.1 | 1 |
| report | 5.75 | 27.0 | 1 |
| stage | 11.70 | 13.5 | 1 |
