# Numerical inverse Laplace transforms with NILT

Where do Stehfest, Talbot and de Hoog lose accuracy, and does a larger truncation order help? This workflow uses the NILT 4.0.1 Python bindings to evaluate analytical transform pairs with known time-domain solutions.

![Exact and reconstructed curves for diffusion, oscillation and a delayed step](assets/inversions.png)

The benchmarks are 1/√s → 1/√(πt), s/(s² + 4) → cos(2t), and exp(−2s)/s → H(t − 2). The reconstruction view omits non-finite results and absolute magnitudes above 50 for readability. The unmodified values remain in the result table.

## Workflow

Stage writes the sample grids and exact curves. Baseline evaluates all three cases at the methods' defaults. Sweep tests three native order settings per method on diffusion and oscillation and measures one call on a 1,000-point grid for each setting. The control branch checks zero and unit reconstructions. These three branches run independently. Report compares errors with the analytical references and render plots the results.

![Pointwise errors across the three cases](assets/errors.png)

An exact zero error is plotted at a floor of 10⁻¹⁶. Missing segments can indicate non-finite estimates. The delayed-step check excludes the immediate neighborhood of the jump.

![Runtime and RMSE for the order sweep](assets/cost.png)

Labels are the method's own order parameter, N for Stehfest and Talbot and M for de Hoog. They are not directly comparable across methods. Timing is an observed batch time on this host and includes callback overhead. Cases with non-finite results are not shown as finite RMSE points.

## Run and inspect

Import this v1 from AkôFlow Hub and run with Docker. The recipe builds the pinned upstream source in a separate image stage. No external data or runtime credentials are needed. Inspect the [benchmark grid](results/grid.npz), [reconstructions](results/profiles.csv), [order sweep](results/sweep.csv), [controls](results/null.json), and [validation](results/validation.json).

## Author and reference

Rodolfo Oliveira (2026), “NILT: Numerical Inverse Laplace Transform Methods,” *Journal of Open Source Software* 11(124), 10605. [Paper and DOI](https://doi.org/10.21105/joss.10605) · [Source repository](https://github.com/roliveira/nilt) · [Software archive](https://doi.org/10.5281/zenodo.21479983).

The [upstream MIT license](source/NILT-LICENSE) accompanies the build. The benchmark inputs are analytical, not measured transport data.

## Measured results

3 of 5 scientific checks passed. Maximum absolute oscillatory error through time 10: Stehfest 1.02, Talbot 0.994, DeHoog 1.39e-08. The order sweep recorded 0 non-finite estimates. Checks outside target: oscillation, null.

Talbot did not meet the oscillation error target and produced non-finite estimates on the delayed step. De Hoog was accurate on the oscillatory and delayed-step benchmarks, but returned non-finite values at all 100 points of the zero-transform control. Stehfest returned zero for that control but missed the unit-step tolerance with maximum error 3.81 × 10⁻⁶.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 1.06 | 0.0 | 1 |
| baseline | 1.76 | — | 0 |
| sweep | 2.53 | — | 0 |
| null | 2.26 | — | 0 |
| report | 2.34 | 0.0 | 1 |
| render | 5.69 | 39.4 | 1 |
