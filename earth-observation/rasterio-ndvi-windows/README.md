# Block-wise NDVI and raster reprojection with Rasterio

Does processing a GeoTIFF block by block change the result, and what errors does a round trip between coordinate reference systems introduce? The workflow generates a 512 × 512, four-band, tiled raster with vegetation, water, bare or urban land, and masked pixels. It is located near Rio de Janeiro in WGS 84 / UTM zone 23S (EPSG:32723), the southern-hemisphere CRS. The image is synthetic and not an observation of Rio.

![Synthetic RGB source and block-wise vegetation index](assets/scene.png)

The scene has a 10 m pixel spacing and 128 × 128 blocks. The vegetation index is (near infrared − red) divided by their sum. The output retains the −9999 nodata sentinel.

## Workflow

After input generation, three activities work independently:

- **Windowed index** writes NDVI block by block and compares the result with an in-memory array calculation, including class means and exact equality of nodata masks.
- **Reprojection** transforms NDVI to geographic WGS 84 (EPSG:4326) and back to the original grid using nearest, bilinear and cubic resampling. A separate continuous test field isolates interior interpolation error from sharp scene boundaries. The geometry check transforms the corner coordinates independently, because explicitly requesting the original output grid does not independently validate its bounds.
- **Constant control** checks that equal red and infrared reflectance yield zero and that every masked pixel survives windowed write and read. Any mask changes under reprojection are counted separately.

A report records the scientific checks. The final activity renders the gallery.

![NDVI round-trip errors for nearest, bilinear and cubic resampling](assets/errors.png)

Pixels that are missing from either grid are excluded from the error maps. Coverage and mask-change counts are available in the numerical results.

![Round-trip error on the smooth field and the patchy scene](assets/comparison.png)

A smoother interpolation method can perform well on continuous fields and still blur sharp transitions between land-cover classes.

## Run and inspect

Import this revision from the AkôFlow Hub and execute it in real mode with Docker. The image recipe pins Rasterio 1.5.2. The validation JSON and summary CSV report the measured differences. The resource CSVs describe one Docker execution.

## Authors and reference

Sean Gillies and the Rasterio contributors, *Rasterio: geospatial raster I/O for Python programmers*, version 1.5.2. [Release](https://github.com/rasterio/rasterio/releases/tag/1.5.2) · [Documentation](https://rasterio.readthedocs.io/)

Credit for raster I/O and reprojection goes to the [Rasterio contributors](https://github.com/rasterio/rasterio) and [GDAL](https://gdal.org/). Rasterio is BSD-3-Clause. Synthetic raster data and original figures are offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

5 of 5 scientific checks passed. The block-wise calculation differed from full-array NDVI by at most 0.00e+00. Smooth interior RMSE (nearest, bilinear, cubic) was 0.00026, 0.00001, 0.00000.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| controls | 8.67 | 31.9 | 1 |
| ndvi | 4.88 | 32.2 | 1 |
| render | 7.45 | 33.7 | 1 |
| report | 3.27 | 34.4 | 1 |
| stage | 7.49 | 27.8 | 1 |
| warp | 8.85 | 32.2 | 1 |
