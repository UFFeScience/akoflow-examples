# Recovering a double-well free-energy profile with dcTMD

Can a dissipation correction recover the equilibrium profile from work measured during simulated pulling? This benchmark probes dcTMD 1.0.0 on a synthetic one-dimensional system whose equilibrium energy and friction are known.

![Synthetic pulling traces and equilibrium curve](assets/worklines.png)

Individual pulling traces are shown against the known double-well potential. The benchmark draws Gaussian work traces at 300 K with the mean shifted by the integrated drag and variance proportional to that drag. Each trace reuses the same standard-normal draw along the coordinate. This gives controlled Gaussian marginals and smooth traces, but it is not an integration of Langevin dynamics or an atomistic experiment.

## Workflow

Stage creates a 201-point grid and 200 work traces at each of 0.5, 1 and 2 nm/ps. Three independent activities fit the baseline, sweep velocity and ensemble size, and test the reversible limit. Report checks absolute free-energy error, barrier improvement, friction, finite-sample scaling and the reversible null. Render turns the archived work and estimates into figures.

![Exact and recovered free energy with dissipation correction, and friction](assets/profiles.png)

The left panel compares the mean work to the second-cumulant estimate and the exact equilibrium profile. Shading is one bootstrap standard deviation, not a confidence interval. The right panel compares inferred friction to its analytic reference. The first estimate is zero by the package's finite-difference convention.

![Error and bootstrap variability by velocity and ensemble size](assets/sweep.png)

The subsamples at each velocity are nested. Bootstrap variability and realized error are different quantities, and a larger sample does not guarantee smaller realized error in every finite draw. The scaling check at 1 nm/ps allows an adjacent increase of up to 0.05 kBT.

## Run and inspect

Import the v1 Hub publication and run on CPU with Docker. No credentials or external datasets are required for the activities. See the [baseline profiles](results/profiles.csv), [velocity and size sweep](results/sweep.csv), and [validation summary](results/validation.json).

## Authors and reference

Miriam Jäger, Victor Tänzel, Daniel Nagel, and Steffen Wolf (2026), “dcTMD: a Python package for performing dissipation-corrected targeted molecular dynamics,” *Journal of Open Source Software* 11(126), 10244. [DOI](https://doi.org/10.21105/joss.10244) · [Source](https://github.com/moldyn/dcTMD) · [Software archive](https://doi.org/10.5281/zenodo.22650055).

The code credits and [MIT license notice](source/DCTMD-LICENSE) accompany the build. The ensemble is generated from the equations in the benchmark and is not data from the paper.

## Measured results

1 of 4 scientific checks passed. The reversible limit had a maximum free-energy error of 4.99 × 10⁻¹⁵ kBT. At the barrier, the correction reduced absolute bias by 82.6%, and the interior friction relative MAE was 9.7%.

The first coordinate is analytically zero integrated drag. Floating-point evaluation of sin(−π) left a tiny negative residue there, which made the square root non-finite. As a result, full-grid free-energy MAE, minimum friction, and sweep RMSE are unavailable for this run. The raw result files preserve the recorded NaN values, and the right-hand bootstrap panel should not be read as an RMSE substitute. No replacement execution was used for this publication.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| baseline | 8.06 | 48.8 | 1 |
| null | 8.26 | 43.0 | 1 |
| render | 5.34 | 40.7 | 1 |
| report | 1.89 | 0.0 | 1 |
| stage | 3.24 | 32.9 | 1 |
| sweep | 8.45 | 48.5 | 1 |
