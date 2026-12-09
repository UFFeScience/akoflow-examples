# Nonlinear dynamics across four synthetic time series

Can nonlinear diagnostics distinguish a chaotic logistic map, white noise, a Brownian random walk, and a periodic sine wave? The benchmark generates 2,000 samples of each process, then measures short-term divergence, scaling, and irregularity.

![Segments from the four synthetic input processes](assets/regimes.png)

The first activity creates the seeded inputs. Three independent activities then estimate Lyapunov exponents with the Rosenstein and Eckmann methods, measure scaling with detrended fluctuation analysis (DFA) and rescaled-range Hurst estimates, and compute sample entropy and correlation dimension. The final two activities validate numerical targets and render the plots.

![Log separation versus forward step and fluctuation amplitude versus window size](assets/fits.png)

![Sample entropy and correlation dimension across the four regimes](assets/complexity.png)

The logistic map has an analytical Lyapunov exponent of ln 2 per iteration. White noise and Brownian motion have asymptotic DFA exponents of 0.5 and 1.5. The reported values are finite-sample estimates with explicitly fixed fit and embedding settings. Lyapunov estimates on noise are descriptive, not evidence of deterministic chaos. R/S values on the integrated series and correlation dimensions on stochastic series are similarly descriptive. No second execution profile is compared.

## Authors and references

Christopher Schölzel (2019), *Nonlinear measures for dynamical systems*, Version 0.5.2, Zenodo, [DOI 10.5281/zenodo.3814723](https://doi.org/10.5281/zenodo.3814723). This workflow uses the MIT-licensed [nolds 0.6.3 release](https://pypi.org/project/nolds/0.6.3/) and follows the [nolds estimator documentation](https://nolds.readthedocs.io/en/stable/nolds.html).

This is a method benchmark on original synthetic input rather than an experimental dataset. The generated series, tables and figures may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import the definition with the local Docker runtime. The pinned CPU-only image requires no runtime network access.

## Measured results

7 of 8 scientific checks passed. Rosenstein estimates were 0.692 for the logistic map and 0.171 for the periodic control. DFA exponents were 0.479 for white noise and 1.507 for the Brownian walk. Checks outside target: periodic_exponent.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| complexity | 9.76 | 38.2 | 1 |
| lyapunov | 12.89 | 42.7 | 1 |
| render | 4.60 | 40.4 | 1 |
| report | 2.59 | 34.3 | 1 |
| scaling | 5.88 | 35.5 | 1 |
| stage | 4.07 | 23.2 | 1 |
