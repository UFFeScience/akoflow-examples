# Small-angle scattering from synthetic spheres

How much does voxel spacing change the scattering curve of a sphere whose analytical form factor is known? This example maps a synthetic sphere's scattering length density (SLD) to Cont2SAS cell weights, computes direction-averaged scattering, and compares it to the analytical sphere. No experimental or proprietary data are required.

## Author / reference

Arnab Majumdar, Martin Müller, and Sebastian Busch, “Cont2SAS: A Python package for calculating small angle scattering parameters from continuum nanostructures,” *Journal of Open Source Software* 11(124), 9772 (2026), [doi:10.21105/joss.09772](https://doi.org/10.21105/joss.09772). The [upstream Cont2SAS source](https://github.com/hereon-GEMS/Cont2SAS/tree/d5a05d512c5cca940601f6497c8fee5b1dc73374) is GPL-3.0. The image retrieves the unmodified upstream mesh and scattering-weight modules and preserves the upstream license. Synthetic inputs and derived tables are CC0-1.0. Workflow figures are CC BY 4.0.

## Workflow

1. Generate three sphere radii (25, 50, 75 Å) at three grid spacings (2, 4, 8 Å) and a zero-contrast grid. Use first-order Cont2SAS elements to evaluate cell scattering lengths.
2. Run the 50 Å baseline, the nine-case radius/spacing sweep, and the zero-contrast control as independent activities. Compare normalized intensity to the analytical form factor and extract a Guinier radius of gyration.
3. Aggregate the checks, then render the input slice, baseline and residuals, resolution sweep, forward scaling, and zero-contrast control.

This is a CPU-only method adaptation. The mesh and weights come from Cont2SAS. The scattering amplitude is summed directly with NumPy and averaged over 96 Fibonacci directions. It does not run Sassena or reproduce the paper's detector pipeline. The reported effective cross-section is a finite-window integral for ideal azimuthal coverage and a 5 Å wavelength, not a particular instrument's measured response. Log-intensity errors exclude analytical intensities below 0.001, where small shifts in deep minima dominate relative error. The Guinier fit uses QR ≤ 0.65.

## Input and results

![Central slice of the input contrast grid](assets/input.png)

![Computed and analytical baseline with residuals](assets/baseline.png)

![Resolution sweep, forward scattering, and null control](assets/sweep.png)

## Reproduce

Generate the workflow definition with `python3 scripts/create_workflow.py` and import the JSON into AkôFlow. The activity images use one BLAS thread. A single successful execution is reported. No repeated hash or speedup comparison is claimed.

## Measured results

All six AkôFlow activities completed. 6 of 6 scientific checks passed. The baseline log-intensity RMSE was 0.0050. The fitted Guinier radius was 38.87 Å versus the analytical 38.73 Å. The worst finest-grid forward-scaling deviation was 1.44%. The zero-contrast maximum intensity was 0 Å².

[Validation details](results/validation.json) · [Sweep results](results/sweep_convergence.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 55.93 | 164.2 | 6 |
| null | 6.92 | 32.9 | 1 |
| sweep | 173.30 | 57.0 | 16 |
| baseline | 39.76 | 54.1 | 4 |
| report | 2.44 | 45.5 | 1 |
| render | 4.94 | 50.1 | 1 |
