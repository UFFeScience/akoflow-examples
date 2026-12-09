# StepMix on synthetic latent classes

Can stepwise fitting recover class-specific response means from six binary measurements? This benchmark compares joint fitting, two-step estimation, and naive, BCH, and ML three-step fits on 2,000 synthetic observations. It also tests missing-data handling and asks whether BIC selects one class when the data are generated from a single population.

## Author / reference

Sacha Morin, Robin Legault, Félix Laliberté, Zsuzsa Bakk, Charles-Édouard Giguère, Roxane de la Sablonnière, and Éric Lacourse (2025), “StepMix: A Python Package for Pseudo-Likelihood Estimation of Generalized Mixture Models with External Variables,” *Journal of Statistical Software* 113(8), [doi:10.18637/jss.v113.i08](https://www.jstatsoft.org/article/view/v113i08). This adaptation uses [StepMix 3.0.0](https://pypi.org/project/stepmix/3.0.0/) and its [MIT-licensed source and generators](https://github.com/Labo-Lacourse/stepmix/tree/9bdfe552ebf6c5cebce87dc58bc5aff31ae32d4a). Newly generated tables and synthetic outputs are CC0-1.0. Figures are CC BY 4.0.

## Workflow

1. Generate the Bakk-style reference and missingness datasets and a separate independent-Bernoulli single-class control.
2. Run three independent branches. Compare five estimators, sweep three class separations by three missingness levels with FIML, and fit one to four classes to the homogeneous control.
3. Compare estimated distal means to their known values. Score class recovery from measurements only using adjusted Rand index (ARI), then render input distributions and result plots.

The FIML branch uses the distal response column of the complete generator and omits its covariate. ARI describes recovery on simulated fitting samples, not held-out predictive accuracy. AIC and BIC are descriptive in the estimator comparison and are used to select class count only in the homogeneous control. This is one CPU Docker execution without cross-profile timing or repeated hash claims.

## Input and results

![Synthetic distal responses and binary feature rates](assets/input.png)

![Five estimators and their fitted class means](assets/estimators.png)

![Missingness sweep and class-count control](assets/sweep.png)

## Reproduce

Generate the definition with `python3 scripts/create_workflow.py` and import it into AkôFlow. Each activity uses one computational thread.

## Measured results

All six AkôFlow activities completed. 4 of 5 scientific checks passed. The naive three-step RMSE was 0.1878, compared with 0.1020 for BCH and 0.0609 for ML. At the strongest separation and 30% missingness the ARI was 0.700. The homogeneous control selected 1 class(es) by BIC. Criteria not met: canonical_ari.

[Validation details](results/validation.json) · [Sweep results](results/sweep.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 6.85 | 25.6 | 1 |
| sweep | 33.64 | 96.4 | 3 |
| null | 62.50 | 95.3 | 6 |
| baseline | 18.60 | 95.3 | 2 |
| report | 4.10 | 36.2 | 1 |
| render | 6.31 | 53.5 | 1 |
