# Adaptive cubature on smooth and singular domains

How much work does integration require when the integrand grows without bound near a face? This benchmark runs HAdaptiveIntegration.jl on triangles, squares, tetrahedra, and cubes with exact reference integrals.

![Boundary singularity on a triangle and growth toward the face](assets/integrands.png)

The inputs are analytic, not measured data. The singular test is x₁ raised to −α with α below one, so the integral is finite even though the integrand diverges at x₁ = 0. The smooth test uses exp(x₁), and the polynomial test uses 1 + x₁² + x₁x₂.

## Workflow

Three root activities run independently. Baseline compares smooth and singular integrals at relative tolerance 10⁻⁸ across four domains. Sweep varies the tolerance from 10⁻³ to 10⁻⁹ and α among 0, 0.5, and 0.8 for the triangle and square. It compares adaptive refinement with a uniform midpoint rule, using a Jacobian-weighted square-to-triangle map for the triangle reference. Polynomial checks low-order exactness on all four domains. Report collects the checks and renderer generates these figures.

![Absolute quadrature error as a function of evaluations](assets/convergence.png)

The horizontal axis counts actual calls to the integrand. The vertical axis measures error against the exact integral, not the embedded rule's error estimate. Repeated points can mean the 12,000-subdivision cap was reached before the desired tolerance. Compare methods at similar evaluation counts, not at the same marker index.

![Baseline error by shape and integrand class](assets/domains.png)

Very small or zero errors use a plotting floor of 10⁻¹⁶. The underlying tables retain their unmodified errors, subdivision counts, and tolerance flags.

## Run and inspect

Import this v1 publication in the AkôFlow Hub and run it with Docker. The image recipe pins the base images and Julia package revision. Activities do not download input data. See the [baseline](results/baseline.csv), [tolerance sweep](results/sweep.csv), [polynomial checks](results/polynomial.csv), and [validation](results/validation.json).

## Authors and reference

Luiz Faria and Zoïs Moitier (2026), “HAdaptiveIntegration.jl: Adaptive numerical integration over simplices and orthotopes,” *Journal of Open Source Software* 11(126), 10833. [DOI](https://doi.org/10.21105/joss.10833) · [Source repository](https://github.com/zmoitier/HAdaptiveIntegration.jl) · [Software archive](https://doi.org/10.5281/zenodo.23188591).

The library's [MIT license notice](source/HADAPTIVE-LICENSE) accompanies the workflow. This example adapts the method to its own synthetic reference cases.

## Measured results

2 of 4 scientific checks passed. 18 of 36 adaptive cases hit the subdivision cap. Worst singular baseline absolute error: 0.01164. Worst polynomial absolute error: 2.22e-16. Checks outside target: singular_accuracy, tightening_improves.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| baseline | 31.91 | 194.2 | 3 |
| polynomial | 33.77 | 197.8 | 3 |
| render | 13.62 | 94.3 | 2 |
| report | 1.38 | 0.0 | 1 |
| sweep | 31.14 | 220.0 | 3 |
