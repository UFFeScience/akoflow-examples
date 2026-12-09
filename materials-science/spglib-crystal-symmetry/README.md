# Crystal symmetry recovery and tolerance with Spglib

How much displacement can a symmetry search tolerate before it stops identifying a crystal's parent structure? This benchmark constructs five ideal prototypes by hand: FCC Cu, diamond Si, rutile TiO₂, HCP Mg and cubic SrTiO₃. It also generates rotated cells, displaced 2 × 2 × 2 supercells and a triclinic control with no nontrivial symmetry. These are synthetic geometries, not measured structures or a model of temperature.

![Five ideal crystal unit cells used as inputs](assets/prototypes.png)

Positions show the fractional basis mapped to Cartesian coordinates. Colours distinguish species within each panel.

## Workflow

Staging writes the structures with seed 42. Three branches run independently:

- **Canonical** identifies space groups and Wyckoff letters and runs primitive and conventional cell standardization.
- **Tolerance** adds Cartesian Gaussian displacements with 0.005 Å standard deviation per coordinate and tests five `symprec` values between 1e-5 and 0.1 Å.
- **Invariance** checks the triclinic null and tests whether a proper 3D rotation preserves group numbers, operation counts and Niggli-reduced cell volumes.

The report evaluates the stated targets and the final activity renders the figures. Unique rotational parts are counted separately from full operations, which can differ by translations in a conventional cell.

![Detected group numbers for each displaced structure and tolerance](assets/recovery.png)

A green square means that the inferred group matches the known parent, not that the displaced input has exact symmetry.

![Full operations, distinct rotations and primitive volume fractions](assets/reduction.png)

## Run and inspect

Import this version from the AkôFlow Hub and execute it in real mode with Docker. The image recipe pins Spglib 2.8.0. The summary CSV contains the tolerance sweep, and the validation JSON records the numerical checks and their outcomes. The resource measurements describe one run.

## Authors and reference

Atsushi Togo, Kohei Shinohara, and Isao Tanaka (2024), “Spglib: a software library for crystal symmetry search,” *Science and Technology of Advanced Materials: Methods* 4(1). [DOI](https://doi.org/10.1080/27660400.2024.2384822)

The symmetry algorithms are provided by the [Spglib contributors](https://github.com/spglib/spglib), under BSD-3-Clause. The synthetic structures and original figures are offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

6 of 6 scientific checks passed. Detected canonical group numbers were 225, 227, 136, 194, 221. Groups detected at 0.1 Å on the displaced inputs were 225, 227, 136, 194, 221.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| canonical | 4.64 | 32.1 | 1 |
| invariance | 4.41 | 48.6 | 1 |
| render | 4.54 | 39.9 | 1 |
| report | 2.68 | 38.3 | 1 |
| stage | 3.84 | 32.5 | 1 |
| sweep | 4.60 | 47.6 | 1 |
