# Comparing gravity models around Apophis

This workflow compares three ways of calculating the static gravitational field of (99942) Apophis. A point mass puts all the mass at the center. The Werner polyhedral model uses the full triangular surface at uniform density. A layered mascon model approximates the body by many point masses, with optional radial changes in density. The comparison is in body-fixed coordinates, not a trajectory or encounter simulation.

![Two orthographic projections of the Apophis input mesh](assets/mesh.png)

## Workflow

Prepare checks, centers, aligns and rescales the 2,000-vertex Apophis mesh using a nominal mass of 5.3 × 10¹⁰ kg and bulk density of 1.75 g/cm³. Canonical compares the methods at 12 equatorial azimuths and six normalized radii. Sweep compares one, three and five layers under uniform, core-heavy and crust-heavy density profiles. These density profiles are test cases rather than estimates of the asteroid's interior, and differences from Werner under nonuniform density combine model approximation and changed mass distribution. A separate control compares the numerical methods against Newton's solution on a synthetic sphere. Report and Render collect the comparisons without changing the original mesh or fitting to the validation thresholds.

![Potential and acceleration-magnitude errors by distance from Apophis](assets/radial.png)

![Effect of layer count and spherical control against Newton's law](assets/layered-sphere.png)

## Authors and references

- Safwan Aljbaae, Valerio Carruba, Allan K. de Almeida, Gabriel Antonio Caritá, Antonio F. B. A. Prado, Marcelo L. Mota, and Carlos E. Ferreira Lopes (2026), “GravDyn: A Python Framework for Gravitational Modeling of Irregular Celestial Bodies Using Polyhedral, Mascon, and Series Expansion Methods,” *Journal of Open Research Software*, 14. [Article and DOI](https://doi.org/10.5334/jors.743)
- The solver is [GravDyn 0.1.3](https://pypi.org/project/gravdyn/0.1.3/). The original vertex and face tables are bundled in the [upstream Apophis data directory at the pinned revision](https://github.com/safwanaljbaae/GravDyn/tree/8cbb8e221d16a7df6112a7c9b5cd6e503f2b3fc7/Data/Apophis). The upstream MIT notice is included with the build context.

## Measured results

All six AkôFlow activities completed. The original validation passed five of eight checks. Two of the three reported failures came from comparing opposite potential sign conventions. GravDyn's point-mass routine returns negative potential, while its Werner and mascon routines return positive values. The original outputs and figure are retained as execution evidence and the point-mass potential curve in that figure should not be read as a physical discrepancy.

A post-processing audit of the **same execution**, using potential magnitudes, found a mean point-mass discrepancy of **2.83%** at 1.5 equivalent radii and a maximum discrepancy of **0.126%** at 10 radii. The spherical point-mass potential and acceleration magnitudes both matched Newton's analytical values to the reported precision. This leaves the strict mesh centering and principal-axis tolerance as the remaining discrepancy under a common potential convention.

![Corrected radial potential comparison on the saved results](assets/potential-magnitudes.png)

[Sign convention audit](results/potential-magnitude-audit.json)

[Validation](results/validation.json) · [Field comparison](results/field.csv) · [Layer sweep](results/sweep.csv) · [Spherical control](results/sphere.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| community-gravdyn1142-v3-prepare | 56.69 | 394.8 | 6 |
| community-gravdyn1142-v3-canonical | 14.71 | 67.9 | 1 |
| community-gravdyn1142-v3-sweep | 25.51 | 209.8 | 3 |
| community-gravdyn1142-v3-control | 16.80 | 151.3 | 2 |
| community-gravdyn1142-v3-render | 14.73 | 91.7 | 1 |
| community-gravdyn1142-v3-report | 7.49 | 91.8 | 1 |
