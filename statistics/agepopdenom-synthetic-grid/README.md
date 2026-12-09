# AgePopDenom on a synthetic 5-km population grid

Can sparse surveys recover where children under five account for a larger share of a population? This offline workflow generates a synthetic population surface and compares a geostatistical Gamma age model with a homogeneous Gamma control. Three nested samples with 18, 36 and 56 survey clusters provide a common test of sampling density.

## Authors and reference

Mohamed A. Yusuf, Victor A. Alegana, Chibuzor Christopher Nnanatu and Andrew Tatem, [AgePopDenom: Geostatistical Modeling for Fine-Scale Population Age-Structures](https://doi.org/10.21105/joss.10335), *Journal of Open Source Software* 11 (2026), 10335. The Docker recipe compiles the [original AgePopDenom TMB objective](https://github.com/truenomad/AgePopDenom/blob/b0f2984db7f2db16fe2dc47c834f6caa8b19e02a/R/setup.R), with its [MIT license](source/LICENSE-AgePopDenom.md). The synthetic data and the compact driver are specific to this workflow. No DHS, WorldPop or other external data are used.

## Workflow

**Prepare** produces the 20 × 20 grid, the underlying spatial age parameters and individual synthetic survey ages. **Baseline**, **sparse**, **dense** and **null** are independent branches. The three spatial fits optimize the original bivariate Gaussian likelihood on cluster-level log Gamma parameters. The null pools the baseline surveys. **Report** scores predictions on the same unsampled cells, and **render** draws the gallery.

Import the workflow from the Hub and run it with Docker. Each activity runs with one numerical thread. The synthetic age distribution is conditioned on ages below 100. The intervals reflect uncertainty in the conditioned latent spatial field at fitted parameters. They do not account for estimation uncertainty in the covariance or regression parameters. This is not a real demographic estimate or a complete reproduction of the package's national raster pipeline.

## Inputs and evidence

![Population counts and synthetic survey clusters](assets/synthetic-inputs.png)

The urban mask and cluster locations show the sampling design before fitting.

![True, predicted and homogeneous under-five maps](assets/age-proportion-maps.png)

All three panels use the same color range. The control is constant by construction.

![Population-weighted age profiles](assets/age-structure.png)

The five-year age bins compare fitted and known populations separately for rural and urban cells.

![Holdout RMSE and interval coverage by cluster count](assets/density-sweep-rmse.png)

The dashed lines show the homogeneous RMSE and nominal 95% coverage, respectively.

## Measured results

All seven activities completed. 3 of 4 scientific checks passed. With 36 survey clusters, held-out under-5 MAE was 0.88%. The spatial RMSE was 1.30%, versus 2.13% for the homogeneous control. Interval coverage was 86.05%. Baseline optimizer convergence code: 0 (zero indicates convergence). Targets not met: sweep.

[Metrics](results/metrics.csv) · [Density sweep](results/density-sweep.csv) · [Validation](results/validation.csv) · [Synthetic grid](results/synthetic-grid.csv) · [Predicted age proportions and intervals](results/age-proportions.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 4.49 | 67.1 | 1 |
| dense | 13.95 | 111.8 | 1 |
| sparse | 7.44 | 120.4 | 1 |
| baseline | 8.95 | 100.0 | 1 |
| null | 2.00 | 0.0 | 1 |
| report | 1.86 | 0.0 | 1 |
| render | 4.47 | — | 0 |
