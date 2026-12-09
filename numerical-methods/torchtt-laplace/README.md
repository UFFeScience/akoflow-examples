# Solving a high-dimensional discrete Laplace system in tensor-train format

This example measures how accurately **torchTT 0.6.0** solves a manufactured Dirichlet problem using its alternating minimal energy (AMEn) algorithm. The exact solution is a weighted sum of two separable sine eigenmodes of the Kronecker-sum stencil. A small second mode makes tolerance and truncation effects visible without requiring a dense high-dimensional operator.

![Normalized one-dimensional basis vectors used to manufacture the inputs](assets/input.png)

## Workflow

1. Generate the analytical input specification and plot the two one-dimensional modes. Each axis has eight interior grid points and homogeneous Dirichlet boundaries. The unscaled stencil has diagonal 2 and off-diagonals −1 in each direction.
2. Run three independent activities. The order-six baseline solves at tolerance 1e−6 and cross-checks the residual with an independent dense stencil. The sweep evaluates nine dimension/tolerance combinations using TT-only residuals. The control decomposes and rounds a dense rank-one outer product and a dense zero tensor at order four.
3. Validate the error and compression targets, then render the residual, solution slice and storage comparison.

The operator uses TT-matrix ranks of at most two. The exact right-hand side is assembled from analytical eigenvalues, independently of the TT matrix multiplication. All calculations use float64, CPU PyTorch and one numerical thread per activity. The reported compression factor counts scalar entries in the dense solution divided by scalar entries in the TT cores. It is not the ratio of process memory or disk use.

Only the 6-D baseline expands the solution for dense verification. The 8-D sweep never materializes its 16,777,216-element vector or its dense operator. The workflow reports one measured Docker execution and does not claim byte-identical repeated runs or a cross-profile speedup.

## Results

All six AkôFlow activities completed. 4 of 4 scientific checks passed. The relative baseline residual was 2.007e-15, confirmed by the separate dense stencil (3.126e-15). The solution used 160 entries for 262,144 dense values, a 1638.4× reduction. The rank-one control recovered rank 1 with relative error 9.597e-16; the zero control norm was 0.

![Residual versus requested tolerance and the order-six analytical solution slice](assets/convergence.png)

![Dense-to-TT storage ratio and maximum TT rank](assets/compression.png)

[Input specification](results/spec.json) · [Validation](results/validation.json) · [Baseline](results/baseline.json) · [Central slice](results/slice.csv) · [Sweep](results/sweep.csv) · [Rank-one and zero controls](results/null.json)

Generate the workflow definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow, or import the published Hub version. The six scientific activities run offline after Docker preparation.

## Author and reference

Ion Gabriel Ion, “torchTT: A PyTorch-based Tensor-Train Toolbox,” *Journal of Open Source Software* 11(128), 11204 (2026), [doi:10.21105/joss.11204](https://doi.org/10.21105/joss.11204). The upstream toolbox is MIT-licensed. The manufactured benchmark is a Community Explorer adaptation, not a result from the paper. The synthetic inputs and output tables are CC0-1.0 and generated figures are CC BY 4.0.

[Upstream source](https://github.com/ion-g-ion/torchTT/tree/v0.6.0) · [PyPI release](https://pypi.org/project/torchTT/0.6.0/)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 25.37 | 47.0 | 2 |
| sweep | 13.60 | 44.6 | 1 |
| null | 13.00 | 37.7 | 1 |
| baseline | 12.40 | 34.6 | 1 |
| report | 8.69 | 17.2 | 1 |
| render | 7.82 | 42.5 | 1 |
