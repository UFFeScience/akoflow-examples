# Removing sun glint from synthetic multispectral water scenes

This workflow uses DroneWQ 1.0.1 to recover water-leaving reflectance from five-band scenes modeled after a MicaSense RedEdge camera. The inputs are calibrated synthetic radiances, not raw drone captures. They isolate the correction and retrieval stages and do not test camera calibration, stitching, georeferencing or field accuracy.

![Synthetic water-leaving reflectance, observed radiance normalized by irradiance, and the imposed glint mask](assets/inputs.png)

## Workflow

Prepare creates a known reflectance gradient and imposes three strengths of sun glint. Baseline runs Hedley deglinting at moderate glint and computes OCx chlorophyll-a and Nechad total suspended matter proxies. Sweep compares Hedley, Blackpixel, and fixed-rho Mobley correction against uncorrected reflectance at all three strengths. The river and coastal water properties are not inferred from measurements. The reference proxy maps are the same algorithms applied to the known, uncontaminated reflectance. The clear-water null has constant NIR and no imposed glint, so its undefined Hedley regression is bypassed and the irradiance conversion is still applied. Report records the error and control checks, and Render produces the gallery.

![Recovered and reference chlorophyll-a and suspended-matter proxy fields with residuals](assets/retrieval.png)

![Glint-correction performance by method and contamination level](assets/glint.png)

## Authors and references

- Anna E. Windle, Patrick C. Gray, Alejandro Román, Sergio Heredia, Gabriel Navarro, Temuulen Enkhtamir, Kurtis Kwan, Nidhi Khiantani, and Greg M. Silsbe (2026), “DroneWQ: A Python package for processing MicaSense multispectral drone imagery for aquatic remote sensing,” *Journal of Open Source Software*, 11(125), 10900. [Article and DOI](https://doi.org/10.21105/joss.10900)
- This workflow calls the MIT-licensed [DroneWQ 1.0.1 release](https://pypi.org/project/dronewq/1.0.1/); the spatial scenes, glint and irradiance are synthetic. See the [upstream repository](https://github.com/aewindle110/DroneWQ) for field and sensor workflows.

## Measured results

All six AkôFlow activities completed. 6 of 6 scientific checks passed. Moderate-glint mean visible relative RMSE was 0.00%. Under high glint, visible RMSE fell by 100.00% with Hedley and 96.72% with Blackpixel. The clear-water maximum absolute bias was 0 sr⁻¹.

[Validation](results/validation.json) · [Glint sweep](results/sweep.csv) · [Clear-water control](results/null.json)
