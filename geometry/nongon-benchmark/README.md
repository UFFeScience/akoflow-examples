# Smooth-shape collision and distance with NON-GON

How closely do analytical proximity and shortest-distance queries agree with a GJK/EPA reference on smooth shapes? This workflow evaluates three random collision pairs and three random distance pairs, then repeats the assessment on hand-crafted boundary cases and a synthetic guaranteed-separation control.

## Author / reference

Ivo Roupa, Rodrigo Damasceno, Aasam Karim, Lourenço Mourão, João Afonso, Pedro Campos, and Daniel Simões Lopes (2026), “non-gon: A Non-Polygonal Collision Detection Library for Real-Time Queries Between Smooth Convex Shapes,” *Journal of Open Research Software* 14(1), 61, [doi:10.5334/jors.585](https://doi.org/10.5334/jors.585). This workflow builds the [NON-GON library](https://github.com/NON-GON/NON-GON-Library/tree/e5f2cf4834436e95cf266ea2cd7063cf5556efd9), MIT. The source [GJK/EPA benchmark CSVs](https://github.com/NON-GON/Testing-Dataset/tree/0cc5e07007ba91ec3fa5aedbef63c8a3331ae60b) are read from their pinned public source and are not bundled or redistributed here. Newly generated summaries and synthetic control settings are CC0-1.0. Figures are CC BY 4.0.

## Workflow

1. Record benchmark provenance and the selected query families.
2. Run three independent branches. Recompute queries for 12,000 random reference rows, evaluate eight case sets at geometric boundaries, and generate 500 synthetic configurations for each control family.
3. Compare collision classifications and computed point-pair distances with the published reference. Record separated and overlapping cases independently before rendering results.

The library's distance routines provide closest point pairs, not necessarily signed penetration depths. Aggregate RMSE against a signed target can therefore diverge for overlapping shapes. The report includes a separated-only RMSE and counts all failed or nonfinite queries, including any that hit the adapter's diagnostic iteration guard. The source CSVs are fetched by the two reference activities during execution. The synthetic null does not need network access. No repeated-run hash or slot profile comparison is claimed.

## Input and results

![Synthetic examples illustrating overlap and separation](assets/input.png)

![Random proximity agreement and distance error against reference](assets/baseline.png)

![Edge cases, with distance discrepancies split by overlap status](assets/edges.png)

## Reproduce

Generate the definition with `python3 scripts/create_workflow.py` and import it into AkôFlow. The Node.js activities call the original compiled library and the Python activities provide aggregation and figures.

## Measured results

All six AkôFlow activities completed. 1 of 5 scientific checks passed. The random benchmark evaluated 12,000 rows. The edge benchmark evaluated 246 rows. The measured family-by-family agreements, signed-reference RMSEs, and separated-only errors are in the validation table. These are reproduction diagnostics for the pinned adapter, not proof of package-wide defects. The separation control reported 500 ellipse and 156 ellipsoid collision positives and is not a validated collision oracle. Criteria not met: pq_target, sd_target, edge_pq_target, null_positive.

[Validation details](results/validation.json) · [Sweep results](results/edges.json)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 2.01 | — | 0 |
| edges | 7.84 | — | 0 |
| null | 3.53 | — | 0 |
| baseline | 6.91 | — | 0 |
| report | 0.86 | 0.0 | 1 |
| render | 6.03 | 21.3 | 1 |
