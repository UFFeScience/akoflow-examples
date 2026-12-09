# Distance-based sensitivity of synthetic time series

Can a distance-based sensitivity test tell which inputs affect a multivariate response? This benchmark samples 600 runs with six inputs and generates a 20-step response for each. Three inputs affect the response, including an interaction between a and b, and three are inert.

## Author / reference

Jihui Ding, Céline Scheidt, Peng Li, David Zhen Yin, and Jef Caers (2026), “A Python Package for Distance-Based Generalized Sensitivity Analysis (DGSA),” *Journal of Open Research Software* 14, [doi:10.5334/jors.697](https://doi.org/10.5334/jors.697). The workflow uses [pyDGSA 1.1.1](https://pypi.org/project/pyDGSA/1.1.1/), with [source and license](https://github.com/zperzan/pyDGSA) under GPL-3.0-or-later. Synthetic data and tables are CC0-1.0, and generated figures are CC BY 4.0.

## Workflow

1. Generate the input ensemble by Latin-hypercube sampling and compute Euclidean distances between the synthetic response curves.
2. Run three branches. Estimate main and conditional effects after K-medoids clustering, sweep three cluster counts and three bootstrap budgets, and repeat the main-effect test on responses permuted relative to parameters.
3. Compare the active/inert separation, rank correlations to the 3-cluster, 3,000-draw reference, and results of the selected permutation. Plot the ensembles, effects, and sensitivity to configuration.

Scores greater than one exceed the package's nominal threshold for this setup. This one permutation is a negative control, not an estimate of false-positive rates or a multiplicity correction. The confidence-width plot uses the magnitude of the signed width returned by pyDGSA. This is a synthetic method adaptation, not a reproduction of the paper's application. Only one successful run is reported, without hash or cross-profile comparisons.

## Input and results

![Example time series and cluster means](assets/input.png)

![Main effects, conditional effects and permuted control](assets/effects.png)

![Sensitivity of ranks and interval widths to settings](assets/sweep.png)

## Reproduce

Generate the definition with `python3 scripts/create_workflow.py` and import it into AkôFlow. Each activity uses a CPU-only image.

## Measured results

All six AkôFlow activities completed. 4 of 5 scientific checks passed. The minimum sweep rank correlation was 0.371. The highest score under the permuted control was 0.729. The conditional effects table contains 15 finite rows out of 15. Criteria not met: rank_stable.

[Validation details](results/validation.json) · [Sweep results](results/sweep.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 5.54 | 48.4 | 1 |
| null | 16.95 | 84.9 | 2 |
| sweep | 60.21 | 85.2 | 6 |
| baseline | 24.71 | 84.8 | 2 |
| report | 3.14 | 55.5 | 1 |
| render | 6.10 | 60.4 | 1 |
