# Recovering spatial dependence with PySAL spreg

Can spatial regression tell whether the outcome depends on its neighbors or whether the unexplained errors do? This workflow generates both processes and an independent-noise control on the same synthetic 20 × 20 grid. The true regression coefficients are (1, 2, −1.5). Spatial dependence is 0.6 when present. Queen adjacency links cells that share an edge or corner, with each row normalized to sum to one.

![Three synthetic response surfaces](assets/lattice.png)

The three input surfaces show the observed response for the spatial lag, spatial error, and independent-noise cases. They represent no real geographic location.

## Workflow

One staging activity generates the inputs with seed 20260192. Three independent fitting activities run in parallel. Each starts with ordinary least squares. The lag branch also fits maximum-likelihood and instrumental-variable lag models, the error branch fits the maximum-likelihood error model, and the null branch fits both maximum-likelihood alternatives. The report activity checks coefficient recovery, likelihood improvement, the direction of robust Lagrange multiplier tests, and specificity under the null. The render activity produces the three figures.

![Recovered model coefficients and spatial dependence](assets/recovery.png)

Points are fitted values and bars show ±1.96 reported standard errors where available. The known coefficients give a direct comparison, but these bars do not establish coverage across repeated simulations.

![OLS residuals compared with spatial-model innovations](assets/residuals.png)

Compare the residual maps for spatial structure before and after fitting the corresponding spatial model. For the error model the plotted innovations are spatially filtered.

## Run and inspect

Import this version from its AkôFlow Hub page, choose a Docker execution environment, and run the workflow in real mode. The source recipe pins the declared Python dependencies, including spreg 1.9.2. The generated validation JSON and coefficient CSV record the numerical results. This is a single-seed demonstration, not a power study or an analysis of observed geography.

## Authors and references

Sergio J. Rey, Luc Anselin, Pedro Amaral, Dani Arribas-Bel, Renan Xavier Cortes, James David Gaboardi, Wei Kang, Elijah Knaap, Ziqi Li, Stefanie Lumnitz, Taylor M. Oshan, Hu Shao, and Levi John Wolf (2022), “The PySAL Ecosystem: Philosophy and Implementation,” *Geographical Analysis* 54(3), 467–487. [DOI](https://doi.org/10.1111/gean.12276)

Credit for the regression implementation goes to the PySAL spreg contributors. See the [spreg documentation](https://pysal.org/spreg/) and the [archived software citation for spreg 1.2.1](https://doi.org/10.5281/zenodo.4421373), which is distinct from the executed version. The upstream library is [BSD-3-Clause](https://github.com/pysal/spreg/blob/main/LICENSE). This workflow's synthetic input and original figures are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

6 of 7 scientific checks passed. ML recovered spatial lag ρ = 0.551 and spatial error λ = 0.596 (true values 0.600). Checks outside target: null_specificity.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| error | 21.16 | 92.4 | 2 |
| lag | 13.18 | 138.2 | 2 |
| null | 14.41 | 33.5 | 1 |
| render | 7.76 | 38.4 | 1 |
| report | 10.27 | 17.8 | 1 |
| stage | 25.90 | 140.0 | 3 |
