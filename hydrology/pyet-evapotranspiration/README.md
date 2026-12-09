# Potential evapotranspiration and CO₂ sensitivity with PyEt

How much do potential evapotranspiration formulas differ across seasons,
and how does the modeled response to warming change when surface
resistance also responds to CO₂? This workflow compares deterministic
synthetic forcing for two climates inspired by Graz and Rio de Janeiro.
It does not use observed station data or produce forecasts.

1. Generate 365 days of temperatures, solar radiation, humidity and wind
   for each of the two climates.
2. Run four independent activities. Compare FAO-56, ASCE, Penman and
   Priestley–Taylor, compare five temperature and radiation methods,
   run three warming and CO₂ scenarios, and verify the FAO-56 formula
   against a published worked example.
3. Compare annual totals and seasonal co-variation, then render the
   method spread and perturbation responses.

For the warming scenarios, humidity, wind and incoming solar radiation
are held fixed. The CO₂-sensitive experiment uses the general `pyet.pm`
method because `pm_fao56` in version 1.5.0 does not expose a CO₂ input.
The nine-method comparison includes the standard FAO-56 estimator.
This is potential evapotranspiration sensitivity, not a measurement
of actual evapotranspiration or a climate projection.

## Authors and references

Matevž Vremec, Raoul A. Collenteur, and Steffen Birk (2024),
[PyEt v1.3.1: a Python package for the estimation of potential evapotranspiration](https://doi.org/10.5194/gmd-17-7083-2024),
*Geoscientific Model Development*, 17, 7083–7103. This example uses
[PyEt 1.5.0](https://pypi.org/project/pyet/1.5.0/) under MIT. Preserve
upstream notices when redistributing the package. The Bangkok worked
reference is from Allen, Pereira, Raes and Smith, FAO Irrigation and
Drainage Paper 56, Chapter 4, as reproduced in the
[NCAR NCL example](https://www.ncl.ucar.edu/Document/Functions/Crop/refevt_penman_fao56.shtml).
The simulation inputs are synthetic and generated offline with seed 42.

## Run

Import v1 and use the installed CPU Docker profile
`community-docker-4slots`. Four scientific branches can overlap. The
results come from one execution without a slot-equivalence replay.

## Measured results

The FAO worked example gave 5.715 mm/day versus 5.72 mm/day in the reference. Graz: warming changed annual PET by +50.9 mm, and elevated CO₂ changed the warmed case by -23.4 mm. Rio: warming changed annual PET by +79.6 mm, and elevated CO₂ changed the warmed case by -32.2 mm. 6 of 6 scientific checks passed.

![Monthly mean potential evapotranspiration across nine methods](assets/seasonal.png)

Monthly mean potential evapotranspiration across nine methods.

![Annual totals by method and synthetic climate](assets/methods.png)

Annual totals by method and synthetic climate.

![Monthly response to warming at constant and elevated CO₂](assets/sensitivity.png)

Monthly response to warming at constant and elevated CO₂.
