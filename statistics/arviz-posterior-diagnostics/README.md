# Posterior diagnostics and model comparison with ArviZ

Can standard Bayesian diagnostics tell apart well-behaved posterior draws, a deliberately shifted chain, and a model that omits an important predictor?

![Synthetic observations with 94% posterior predictive intervals](assets/predictive.png)

The workflow generates 120 synthetic linear-Gaussian observations with seed 20261209. It draws four sets of 2,000 samples per model from closed-form conjugate posteriors, saves them as grouped NetCDF DataTrees, and shifts one slope chain as a negative control. The reduced model uses only an intercept and a broader, fixed residual scale. These are direct posterior draws, not results from an MCMC sampler.

Three independent branches report rank-normalized split R-hat, bulk and tail effective sample sizes and Monte Carlo standard errors, compare models with ArviZ PSIS-LOO and pointwise WAIC, and check posterior moments and predictive interval coverage. WAIC is computed directly from the pointwise log-likelihood because ArviZ 1.x does not export the legacy WAIC helper. Coverage is checked on the fitted synthetic observations, not held-out outcomes. PSIS-LOO separately assesses out-of-sample predictive accuracy.

![Trace and rank comparisons for the reference posterior and shifted-chain control](assets/convergence.png)

![Pareto shape estimates and observation-level predictive differences between models](assets/model-comparison.png)

## Authors and references

Ravin Kumar, Colin Carroll, Ari Hartikainen, and Osvaldo Martin (2019), *ArviZ a unified library for exploratory analysis of Bayesian models in Python*, **Journal of Open Source Software** 4(33), 1143, [DOI 10.21105/joss.01143](https://doi.org/10.21105/joss.01143). The workflow uses the Apache-2.0 [ArviZ v1.3.0 release](https://github.com/arviz-devs/arviz/tree/v1.3.0) and its matching modular packages. See also Osvaldo A. Martin, Oriol Abril-Pla, Jordan Deklerk, Seth D. Axen, Colin Carroll, Ari Hartikainen, and Aki Vehtari (2026), *ArviZ: a modular and flexible library for exploratory analysis of Bayesian models*, [DOI 10.21105/joss.09889](https://doi.org/10.21105/joss.09889).

The benchmark is an original synthetic adaptation, not a replication of an Eight Schools or radon figure. The figures and synthetic data may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer. Only one execution profile is used.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import the definition into AkôFlow with a local Docker runtime. The CPU-only build pins the analysis packages and the activities need no runtime network access.

## Measured results

7 of 7 scientific checks passed. Slope R-hat was 1.0007 for the reference and 1.5288 for the shifted control. The linear model gained 89.03 ELPD (difference SE 8.01). Predictive coverage was 96.7%.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| compare | 13.07 | 89.9 | 1 |
| convergence | 12.11 | 60.8 | 1 |
| predict | 5.68 | 77.2 | 1 |
| render | 8.84 | 60.3 | 1 |
| report | 7.04 | 44.4 | 1 |
| stage | 11.53 | 17.9 | 1 |
