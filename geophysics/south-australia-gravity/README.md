# Gravity disturbance over South Australia

Ground stations measure gravity at different locations and elevations. Subtracting the WGS84 normal gravity field yields a disturbance that can be mapped across the region. This workflow fits equivalent sources to the station values, then evaluates the model at one elevation on a regular grid.

![Locations and elevations of the ground gravity stations](assets/station-elevations.png)

The map shows the 14,934 stations admitted by the staging activity of `gravity-four-slot-v5`. Color denotes measured station elevation, which the normal gravity calculation uses before the model predicts at a common elevation.

## Authors, references, and licenses

- Santiago R. Soler and Leonardo Uieda, “Gradient-boosted equivalent sources,” *Geophysical Journal International* 227(3) (2021), 1768–1783. The study's South Australia region and fitting experiment are the basis for this adaptation. [DOI: 10.1093/gji/ggab297](https://doi.org/10.1093/gji/ggab297)
- Wynne (2018), *NetCDF Ground Gravity Point Surveys Collection*, Geoscience Australia. [DOI: 10.26186/5c1987fa17078](https://doi.org/10.26186/5c1987fa17078)
- Leonardo Uieda (2021), processed Australian ground gravity compilation, v1.0. The archive data carry a CC BY 4.0 attribution to Commonwealth of Australia / Geoscience Australia. [DOI: 10.6084/m9.figshare.13643837](https://doi.org/10.6084/m9.figshare.13643837)

The fitting activity uses the BSD-3-Clause [Harmonica implementation](https://github.com/fatiando/harmonica/tree/v0.7.0) from Fatiando a Terra.

## Workflow

1. Read the public NetCDF dataset, project station locations into Mercator coordinates and extract the 300 km × 300 km paper region. Check for 14,934 stations and compute gravity disturbance in mGal.
2. Evaluate seven damping values independently. Each branch scores three source depths with the same six shuffled K-fold splits and records validation RMS in mGal.
3. Select the lowest mean validation RMS, fit the model to all stations, and evaluate it on a 1.8 km grid at the highest observed station elevation. Output the gridded field, station residuals, summary and side-by-side map.

This server configuration evaluates 21 combinations with 60 km fitting windows. The published paper evaluates 105 combinations with 225 km windows. The measured scores characterize this configuration.

## Run locally

Run `python3 scripts/create_workflow.py > workflow.json` and import the definition into an AkôFlow daemon with the `community-docker-local` runtime. The image recipe downloads the public dataset at build time. Allocate one CPU and 512 MiB per task. Up to four fitting branches may run concurrently on the four-slot profile.

## Measured result

Run `gravity-four-slot-v5` completed all nine activities on the local four-slot Docker profile. On 14,934 stations, the selected model used a depth of 3 km and damping 10. Mean validation RMS was 1.372 mGal across six shuffled folds. The station residual RMS after refitting was 0.628 mGal.

![Validation errors across damping values and source depths](assets/validation-scores.png)

Each cell shows one of the 21 measured validation scores. The outline marks the selected pair.

![Observed station gravity disturbance and predicted regional grid](assets/gravity-map.png)

The two panels use the same color scale. The right panel evaluates the fitted model at a constant elevation of 441.91 m on a 1.8 km grid.
