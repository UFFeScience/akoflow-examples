# Sawnwood carbon stocks with aiphoria

How much carbon remains in wood products when timber stays in buildings for longer, or when more sawnwood goes to construction rather than furniture? This example solves the sawnwood workbook distributed with aiphoria 1.1.1 and perturbs two of its assumptions. The workbook is an illustrative scenario, not a national inventory or forecast.

![Annual wood product carbon stocks and net CO₂ removal](assets/stocks.png)

The top panel shows carbon in each in-use pool. The lower panel shows annual net removal inferred from the change in product-pool carbon, using the magnitude of the workbook’s carbon-to-CO₂ conversion, with positive values denoting removal. This is not a whole-system greenhouse gas balance and excludes substitution benefits and forest ecosystem changes.

## Inputs, method, and parallel branches

The stage activity copies the original workbook, prepares nine scenario workbooks, and creates a zero-flow control. Three independent activities then solve the original, the sensitivity grid, and the control using the aiphoria flow and dynamic stock solver. The grid varies construction lifetime (0.5×, 1× and 2× the workbook's 10 years) and construction's share of sawnwood (45%, 60% and 75%). Furniture receives the remaining share. Other stock and distribution parameters are unchanged.

The report checks annual carbon conservation in each product pool using inflow minus outflow minus stock change, scaled by the larger of absolute inflow and 1 Mt C. The zero-flow control sets every absolute flow to zero, so no fixed downstream throughput can manufacture an input. The report also checks that longer construction lifetimes increase final-year stock at each allocation. Render uses these outputs for the figures.

![Carbon stock trajectories for the lifetime sweep at 60 percent construction allocation](assets/sensitivity.png)

The curves hold the construction share at the workbook baseline and show how persistence changes when the assumed construction lifetime changes.

![Final-year carbon stocks by sawnwood share and lifetime assumption](assets/allocation.png)

Each cell sums the construction and furniture pools for one combination. Compare rows for the allocation effect and columns for the lifetime effect.

## Run and inspect

Import this workflow's v1 from the AkôFlow Hub and run it with Docker. The build context includes the pinned aiphoria version and the recipe. No external data service or runtime credentials are needed. See the [baseline](results/baseline.csv), [sensitivity grid](results/sweep.csv), [control](results/zero.csv), and [validation](results/validation.json).

## Authors and reference

Timokleia Orfanidou and Janne Järvikylä, European Forest Institute, “aiphoria: A Python package for dynamic wood material flow and carbon stock analysis,” *Journal of Open Source Software* 11(126), 11039 (2026). [Paper and DOI](https://doi.org/10.21105/joss.11039) · [aiphoria source and example workbook](https://github.com/EuropeanForestInstitute/aiphoria) · [Software archive](https://doi.org/10.5281/zenodo.23372599).

The bundled workbook and aiphoria source are credited to the European Forest Institute. The package ships under the MIT license. The [upstream notice](source/AIPHORIA-LICENSE) accompanies the workflow build context.

## Measured results

3 of 3 scientific checks passed. Maximum relative carbon balance residual: 2.4e-15. Zero-input maximum absolute stock/removal: 0. Final stock in 2030: 45% / 0.5x = 56.525 Mt C, 45% / 1x = 67.281 Mt C, 45% / 2x = 67.725 Mt C, 60% / 0.5x = 58.892 Mt C, 60% / 1x = 73.208 Mt C, 60% / 2x = 73.800 Mt C, 75% / 0.5x = 61.273 Mt C, 75% / 1x = 79.135 Mt C, 75% / 2x = 79.875 Mt C.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| baseline | 11.27 | 49.9 | 1 |
| null | 6.86 | 56.4 | 1 |
| render | 6.81 | 49.5 | 1 |
| report | 4.81 | 28.5 | 1 |
| stage | 12.03 | 22.6 | 1 |
| sweep | 12.16 | 60.5 | 1 |
