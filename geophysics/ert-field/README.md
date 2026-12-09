# Electrical resistivity tomography with field topography

Electrical resistivity tomography uses electrical measurements at surface electrodes to estimate how resistivity varies underground. This workflow compares two inversions of the same slag-dump profile, one using measured elevations and numerical geometric factors and one using a flat surface and analytical factors. A separate coastal survey shows how much repeated measurements change when the current and voltage electrode pairs are exchanged.

![Measured surface profile at the slag-dump electrode locations](assets/surface.png)

The points show the 38 electrode locations and measured elevations used for the terrain-aware inversion. The flat control uses the same measurements and horizontal locations.

## Authors, references, and licenses

- Carsten Rücker, Thomas Günther, and Florian M. Wagner, “pyGIMLi: An open-source library for modelling and inversion in geophysics,” *Computers & Geosciences* 109 (2017), 106–123. The workflow uses pyGIMLi under Apache 2.0. [DOI](https://doi.org/10.1016/j.cageo.2017.07.011)
- Thomas Günther, Carsten Rücker, and Klaus Spitzer, “Three-dimensional modelling and inversion of dc resistivity data incorporating topography — II. Inversion,” *Geophysical Journal International* 166(2) (2006), 506–517. Profile 11 supplies the slag-dump measurements. [DOI](https://doi.org/10.1111/j.1365-246X.2006.03011.x)
- Suwimon Udphuay, Thomas Günther, Mark E. Everett, Robert R. Warden, and Jean-Louis Briaud, “Three-dimensional resistivity tomography in extreme coastal terrain amidst dense cultural signals: application to cliff stability assessment at the historic D-Day site,” *Geophysical Journal International* 185(1) (2011), 201–220. This study supplies the reciprocal measurements. [DOI](https://doi.org/10.1111/j.1365-246X.2010.04915.x)

The recipe downloads both field data files from the [pyGIMLi example-data repository](https://github.com/gimli-org/example-data/tree/3bab9c6b96a606e2ca12cbdafc8c7da4f1b73c67/ert) at a fixed revision. The published figures are derived from the field records.

## Workflow

The terrain-aware inversion, flat control, and reciprocal analysis are independent CPU activities. Both inversions use regularization strength λ=10 and the same error estimates. They emit PNG sections with a common resistivity scale and JSON summaries. The reciprocal activity identifies forward and reverse quadrupoles and fits a power law in log space. An aggregate waits for all three activities and checks the expected field sample counts. This initial workflow covers the paired inversion control and a descriptive reciprocal fit. It does not run a regularization sweep.

## Run through AkôFlow

Generate the portable definition with `python3 scripts/create_workflow.py > workflow.json`. Import it into an AkôFlow daemon with a local Docker runtime named `community-apls-local`. The pinned base image and pyGIMLi dependency are resolved at build time along with the two public input files. The three scientific branches each request one CPU and 512 MiB of memory. A one-slot plan runs them sequentially. A two-slot plan can overlap the independent branches.

## Observed results

Run `ert-one-slot-v1` completed four activities using the two field datasets. For the 222 slag-dump measurements, the terrain-aware inversion produced χ² = 0.832 and the flat control produced χ² = 1.611. The analytical-to-numerical geometric factor ratio ranged from 0.649 to 1.344 over the profile. In the cliff survey, 16,476 readings yielded 6,143 reciprocal pairs, of which 6,142 contributed to the log-space fit.

![Terrain-aware resistivity section from the measured slag-dump profile](assets/topography.png)

The section shows the modeled subsurface resistivity in Ω·m, fitted with the measured electrode elevations and regularization λ=10.
