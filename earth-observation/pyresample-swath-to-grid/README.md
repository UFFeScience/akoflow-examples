# Resampling a synthetic satellite swath to an equal-area grid

When does Gaussian weighting improve on nearest-neighbour sampling? This benchmark generates a 256 × 180 swath over the South American corridor between roughly 65°W and 35°W and 25°S and 5°N. Values come from a smooth analytic brightness-temperature field with several spatial scales. These are generated samples, not satellite observations.

![Synthetic source swath samples over South America](assets/swath.png)

Each coloured point represents a sampled brightness temperature. The source is slightly warped and jittered with seed 42.

## Workflow

The first activity generates the source samples and evaluates the same analytic field on a 160 × 160 Lambert azimuthal equal-area grid. Three branches run independently. The first resamples by nearest neighbour, the second uses Gaussian weights, and the third reruns both operators on a constant 280 K input and on a reversed scanline order. Both methods use a 75 km search radius. Gaussian weighting uses a 25 km sigma and at most 128 neighbours. The report compares errors on a common valid-pixel mask and the final activity produces the maps.

![Analytic target, nearest-neighbour result and Gaussian-weighted result](assets/maps.png)

The panels share a colour scale. The in-footprint mask is the source sample convex hull in longitude and latitude. This compact comparison tests pointwise error and mean bias, not strict conservation of an extensive quantity.

![Resampling error maps and error distributions](assets/errors.png)

The errors subtract the exact analytic value at each target pixel. Identical colour limits make map differences directly comparable.

## Run and inspect

Import this revision from the AkôFlow Hub and run in real mode with Docker. The image pins pyresample 1.35.0. The validation JSON and summary CSV report errors, coverage and invariance residuals. Results describe this generated field, projection and choice of kernel.

## Authors and reference

Martin Raspaud, David Hoese, Adam Dybbroe, Panu Lahtinen, Abhay Devasthale, Mikhail Itkin, Ulrich Hamann, Lars Ørum Rasmussen, Esben Stigård Nielsen, Thomas Leppelt, Alexander Maul, Christian Kliche, and Hrobjartur Thorsteinsson (2018), “PyTroll: An Open-Source, Community-Driven Python Framework to Process Earth Observation Satellite Data,” *Bulletin of the American Meteorological Society* 99(7), 1329–1336. [DOI](https://doi.org/10.1175/BAMS-D-17-0277.1)

The resampling code is provided by the [PyTroll pyresample contributors](https://github.com/pytroll/pyresample), under LGPL-3.0-or-later. Original synthetic inputs and figures are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

5 of 5 scientific checks passed. Nearest and Gaussian RMSE on the common pixel mask were 0.0892 K and 0.0112 K. In-footprint coverage was 100.00% and 100.00%, respectively.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| gaussian | 12.71 | 34.5 | 1 |
| invariance | 15.18 | 32.2 | 1 |
| nearest | 17.53 | 41.5 | 2 |
| render | 6.08 | 39.0 | 1 |
| report | 4.01 | 18.7 | 1 |
| stage | 15.49 | 70.9 | 2 |
