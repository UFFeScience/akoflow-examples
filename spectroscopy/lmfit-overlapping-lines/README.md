# Overlapping spectral peaks with LMFIT

Can a fit distinguish Voigt, Gaussian and Lorentzian line shapes when three peaks overlap? This benchmark generates a 400-point spectrum with known Voigt parameters, a linear baseline, and Gaussian noise. An independent spectrum with no peaks serves as the negative control.

![Noisy synthetic spectrum, fitted Voigt components and residuals in noise units](assets/fit.png)

Three independent branches compare model families using AIC and BIC, fit the Voigt model with four optimization methods, and compare F-test profile intervals for peak centers with covariance-based errors. The third branch also tests whether adding a peak to the independent noise-only control improves AIC. The final activities evaluate fixed thresholds and generate the plots.

![Information-criterion differences and function evaluations by solver](assets/models-and-solvers.png)

![Profile and covariance intervals for peak-center error and fits to the no-peak control](assets/uncertainty.png)

Fitted amplitudes represent integrated peak areas. Voigt widths are fitted independently. Every model uses the same noise weights. This is one synthetic realization with shared starting values, so it is a check of parameter recovery and uncertainty on this fixture, not a statistical coverage study or a broad optimizer ranking. Only one execution profile is compared against the scientific references.

## Authors and references

Matthew Newville, Till Stensitzki, Daniel B. Allen, and Antonino Ingargiola (2014), *LMFIT: Non-Linear Least-Square Minimization and Curve-Fitting for Python*, Zenodo, [DOI 10.5281/zenodo.11813](https://doi.org/10.5281/zenodo.11813). The benchmark uses the BSD-3-Clause [LMFIT 1.3.4 software release](https://doi.org/10.5281/zenodo.16175987) and its [line-shape model definitions](https://lmfit.github.io/lmfit-py/builtin_models.html).

This is an original synthetic benchmark, not an experimental spectrum or a reproduction of an upstream figure. Generated data and figures may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import it with a local Docker runtime. The CPU-only image pins the numerical packages and the activities run offline.

## Measured results

4 of 6 scientific checks passed. Voigt reduced chi-square was 0.962. Its AIC was 477.0 lower than the next-best line shape. Checks outside target: solver_recovery, profile_coverage.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| render | 6.86 | 38.1 | 1 |
| report | 4.90 | 24.2 | 1 |
| select | 8.29 | 33.0 | 1 |
| solver | 16.65 | 39.5 | 2 |
| stage | 6.34 | 29.2 | 1 |
| uncertainty | 25.22 | 105.1 | 2 |
