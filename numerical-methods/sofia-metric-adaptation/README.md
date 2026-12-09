# SOFIA metric-based triangular mesh adaptation

A mesh may need tiny triangles across a boundary layer but much wider triangles along it. This workflow uses **SOFIA 1.0.0** to adapt the same seeded 512-triangle unit-square input to a boundary-layer metric, nine constant anisotropic metrics, and an isotropic reference.

![Seeded unit-square input mesh](assets/input.png)

## Workflow

1. Generate a 16-by-16 perturbed square grid and split each cell into triangles.
2. Run five independent activities. The baseline uses horizontal target length 0.08 and vertical target length 0.01 + 0.10y. Three sweep branches each test three target lengths (0.05, 0.08 and 0.12) for one anisotropy ratio (2, 5 and 10), with vertical target h₀/R. The isotropic control uses target 0.10 in both directions.
3. Check and compare all eleven meshes and render the evidence.

Each case uses SOFIA's local remeshing driver with a two-iteration work budget and no global smoothing pass. The split and collapse thresholds are 1.5 and 0.5 in metric space. The budget is fixed across cases. Reaching it does not certify convergence. The independent diagnostics count active vertices, edges, and triangles, check signed area, edge incidence, Euler characteristic, and outer boundary geometry, and compare the metric-space edge lengths against the target band. Physical aspect is longest edge divided by shortest edge. Normalized quality is 4√3 times signed area divided by the sum of the squared edge lengths.

The GIF compares four final configurations, not successive time steps of one simulation. This benchmark uses a single measured Docker execution. It makes no claim of byte-identical repeats or cross-profile speedup.

## Results

All eight AkôFlow activities completed. 2 of 7 scientific checks passed. The boundary-layer mesh had 715 triangles and 81.8% of edges in the target band. The near-to-far median physical aspect ratio was 0.978. The baseline mesh had minimum signed area 0, Euler characteristic -2, and perimeter 4.6297 against the expected 4. The isotropic control had median aspect 1.499 and 78.2% of triangles at normalized quality at least 0.60. The meshes are diagnostic outputs and must not be treated as validated simulation meshes. Checks outside the declared limits: all meshes orientation and topology; all meshes square boundary; baseline boundary layer aspect; sweep aspect increases with ratio; isotropic quality.

![Initial, boundary-layer and isotropic meshes](assets/meshes.png)

![Triangle count and physical aspect across the parameter grid](assets/sweep.png)

![Initial mesh and three anisotropy ratios at the same base target](assets/adaptation.gif)

[Validation](results/validation.json) · [Baseline diagnostics](results/baseline.json) · [Metric edge lengths](results/metric-edges.csv) · [Sweep](results/sweep.csv) · [Isotropic diagnostics](results/null.json) · [Initial mesh](results/initial.npz) · [Boundary-layer mesh](results/baseline.npz) · [Isotropic mesh](results/null.npz)

Generate a portable definition with `python3 scripts/create_workflow.py > workflow.json`, or import the published Hub version. The scientific activities run offline once Docker preparation is complete.

## Author and reference

Youssef Mesri (MINES Paris – PSL), “SOFIA: A Python Library for High-Quality 2D Triangular Mesh Adaptation,” *Journal of Open Source Software* 11(121), 9729 (2026), [doi:10.21105/joss.09729](https://doi.org/10.21105/joss.09729). SOFIA is MIT-licensed. This Community Explorer example uses synthetic unit-square inputs, not an experimental or upstream demonstration dataset. Synthetic meshes and tables are CC0-1.0 and generated figures are CC BY 4.0.

[Pinned upstream source](https://github.com/youssef-mesri/sofia-mesh/tree/ec7bda7af42804297718127db0715c5a91b10e8b) · [Software archive](https://doi.org/10.5281/zenodo.20053887)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 11.25 | 19.3 | 1 |
| sweep5 | 68.57 | 84.9 | 6 |
| sweep2 | 53.39 | 85.6 | 4 |
| sweep10 | 80.43 | 86.0 | 7 |
| baseline | 16.82 | 84.8 | 2 |
| null | 8.33 | 32.2 | 1 |
| report | 3.17 | 40.6 | 1 |
| render | 7.92 | 40.5 | 1 |
