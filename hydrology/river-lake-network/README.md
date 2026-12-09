# Integrating lakes into a river-routing network

This workflow uses RiverLakeNetwork 1.0.0 to represent lakes explicitly within an illustrative vector river network. The algorithm changes routing based on how lake polygons intersect channels and how those channels are connected. It uses river lines, basin polygons and lake polygons rather than a terrain raster.

![Illustrative input network, with basin boundaries, river segments and candidate lake IDs](assets/inputs.png)

## Workflow

Prepare reconstructs the paper's illustrative network. Baseline applies the notebook's BurnLakes settings, including single-segment processing. Sweep removes candidate lakes below each of five minimum planar areas, then applies the same topology algorithm to the remaining lakes. This threshold is an input filter, not a tuning parameter exposed by BurnLakes. A parallel river-only control audits the unchanged network. Report checks for cycles, invalid links, area conservation and changes in the number of resolved lakes. Render compares the original and integrated networks.

The geometries are schematic. Their CRS label and planar area convention follow the upstream notebook, and the plotted coordinates and audited areas should not be interpreted as measurements of a real watershed.

![Original and integrated river–lake networks](assets/comparison.png)

![Lake counts and routed outlet area across the threshold sweep](assets/thresholds.png)

## Author and reference

- Shervan Gharari (2026), “RiverLakeNetwork: A python package for integrating lakes and reservoirs into river networks,” *SoftwareX*, 35, 102941. [Article and DOI](https://doi.org/10.1016/j.softx.2026.102941)
- The fixture geometry is adapted from Gharari's [illustrative notebook at the pinned revision](https://github.com/ShervanGharari/RiverLakeNetwork/blob/152694a595455ecae35d87cd1191150da265960f/examples/Case01_IllustrativeExample/IllustrativeExample.ipynb). The upstream [RiverLakeNetwork 1.0.0 package](https://pypi.org/project/riverlakenetwork/1.0.0/) and extracted fixture are distributed under GPL-3.0-only. The build context includes the license text and the source for the adapted fixture.

## Measured results

All six AkôFlow activities completed. 5 of 5 scientific checks passed. The baseline represented 4 lakes explicitly. Across the five thresholds the resolved-lake counts were [4, 4, 4, 1, 1]. Routed areas summed to 64 in the baseline and 64 in the river-only control. The maximum relative difference from the control across configurations was 0.

[Validation](results/validation.json) · [Sweep](results/sweep.csv) · [Integrated network](results/integrated-rivers.geojson)
