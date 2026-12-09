# Spatial interpolation and uncertainty with PyKrige

How much do drift and directional structure matter when estimating a spatial field from sparse observations? This workflow samples four known, deterministic synthetic fields and compares kriging estimates to their held-out truth. Kriging variance describes uncertainty under the specified model, not measured prediction error.

![Stationary input field with sparse observation locations, its prediction, and model variance](assets/field.png)

The first activity produces the dataset with seed 42. Four independent branches compare spherical, exponential, and Gaussian 2D Ordinary Kriging, test a regional-linear Universal Kriging drift, compare isotropic and rotated anisotropic fits, and estimate a 3D field. The final activity renders results and records acceptance checks. Five fixed folds give each sample one held-out prediction. The volume has a 15×15×15 evaluation grid. The benchmark does not compare slot profiles.

![Held-out prediction against known observations, by model and field](assets/cross-validation.png)

![Comparison of directional residual maps and a slice through the 3D prediction](assets/anisotropy-volume.png)

## Authors and references

The scientific implementation uses **PyKrige 1.7.3**, credited to Benjamin Murphy, Roman Yurchak, and Sebastian Müller (2025), *GeoStat-Framework/PyKrige v1.7.3*, a software release archived on [Zenodo](https://doi.org/10.5281/zenodo.17372225). See the [source release](https://github.com/GeoStat-Framework/PyKrige/tree/v1.7.3) and [PyKrige documentation](https://geostat-framework.readthedocs.io/projects/pykrige/en/stable/). Upstream code uses BSD-3-Clause.

The Community Explorer adapts the methods into an original synthetic benchmark rather than reproducing a paper figure or using an external dataset. The generated data and figures may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer. The PNGs depict outputs from this workflow, not upstream illustrations.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import the definition into AkôFlow with a local Docker runtime. The build bundles the source and pins the Python package versions. The activities run without downloading input data.

## Measured results

Regional-linear drift changed held-out RMSE from 0.4997 to 0.0250. Directional scaling changed held-out RMSE from 0.0781 to 0.0381. 3D ordinary kriging achieved held-out R² of 0.9884. 6 of 6 scientific checks passed.
