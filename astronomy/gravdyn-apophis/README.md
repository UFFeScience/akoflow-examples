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

All six AkôFlow activities completed. 5 of 8 scientific checks passed. Mean point-mass potential discrepancy at 1.5 equivalent radii was 198.333%. The largest discrepancy at 10 equivalent radii was 200.040%. Checks not met include mesh center and axes, far point mass, sphere newton.

[Validation](results/validation.json) · [Field comparison](results/field.csv) · [Layer sweep](results/sweep.csv) · [Spherical control](results/sphere.csv)
