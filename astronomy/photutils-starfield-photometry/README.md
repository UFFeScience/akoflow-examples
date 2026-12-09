# Stellar aperture and PSF photometry with Photutils

How accurately can photometry recover known stellar fluxes on a spatially varying sky? This benchmark injects 25 stars into a synthetic 256 × 256 frame. The stars have a pixel-integrated Gaussian profile with 3-pixel FWHM and fluxes from 500 to 15,000 ADU. The background includes a gradient and Gaussian read noise with a standard deviation of 3 ADU. A matched sky-only image tests false positives. No telescope data are used.

![Injected star field and matched sky-only image](assets/starfield.png)

Cyan circles mark injected stars, not detections. The images share a display stretch.

## Workflow

The staging activity builds the images and injected catalogue with seed 42. Three analyses then run independently:

- **Aperture photometry** estimates the sky using Background2D, finds sources with DAOStarFinder and measures each detected flux with a circular aperture and local sky annulus. The aperture correction uses the response of a unit-flux pixel-integrated Gaussian.
- **PSF photometry** repeats sky subtraction and source detection, then fits stellar fluxes and positions with a fixed-width circular Gaussian PRF.
- **Controls** run DAOStarFinder and segmentation on the sky-only image, then test flux scaling with fixed starting positions on noiseless isolated sources.

The report cross-matches measured and injected positions within one pixel. The final activity renders the diagnostic figures.

![Background estimation error and image residuals after PSF fitting](assets/residuals.png)

The panels use different colour scales in ADU. Strong residuals around close stars can indicate contamination from neighbours in individual fits.

![Relative flux error as a function of injected stellar flux](assets/flux.png)

The two methods use detected positions as starting information. The use of the same PRF family for injection and fitting makes this a controlled recovery benchmark, not a test of how well the model handles an unknown telescope PSF.

## Run and inspect

Import this version from the AkôFlow Hub and run in real mode with Docker. The image recipe pins Photutils 3.1.1. The injected catalogue, validation JSON and summary CSV document the generated inputs and quantitative results.

## Authors and reference

Larry Bradley, Brigitta M. Sipőcz, T. P. Robitaille, E. J. Tollerud, Zé Vinícius, Christoph Deil, Kyle Barbary, Tom J. Wilson, Ivo Busko, Axel Donath, Hans Moritz Günther, Mihai Cara, P. L. Lim, Sebastian Meßlinger, Simon Conseil, Michael Droettboom, K. Azalee Bostroem, E. M. Bray, Lars Andersen Bratholm, Zach Burnett, William Jamieson, Adam Ginsburg, Dan Taranu, Geert Barentsen, Matthew W. Craig, Brett M. Morris, Marshall Perrin, and Shivangee Rathi, *Photutils*. [Zenodo concept DOI](https://doi.org/10.5281/zenodo.596036) · [ASCL](https://ascl.net/1609.011)

The [Photutils contributors](https://github.com/astropy/photutils) provide the library under BSD-3-Clause. The generated inputs and plots are offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

8 of 8 scientific checks passed. Aperture and PSF matched 24 and 24 of 25 injected sources. Relative flux RMSE was 1.68% and 1.38%, respectively. The null returned 0 DAO and 0 segmentation detections.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| aperture | 20.43 | 77.2 | 2 |
| controls | 20.51 | 101.7 | 2 |
| psf | 20.71 | 78.0 | 2 |
| render | 8.61 | 32.1 | 1 |
| report | 5.92 | 31.0 | 1 |
| stage | 11.06 | 21.0 | 1 |
