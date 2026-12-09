# Offline UTDF-to-GMNS conversion with one known intersection

Can a signalized corridor be georeferenced from one known intersection without sending addresses to a service? This workflow converts the Bullhead City example distributed with utdf2gmns 1.2.7 and checks how a perturbed reference affects the exported network.

![Source intersection layout and georeferenced corridor](assets/corridor.png)

The left panel shows the upstream Synchro coordinates in feet. The right panel shows exported WGS84 nodes and link endpoints, with the supplied intersection marked. It is a schematic of the converted network, not a basemap.

## Workflow

Stage copies the pinned Bullhead City UTDF file and generates a two-node isolated control. Three parallel branches convert the original to GMNS, test nine reference shifts, and convert the control. The baseline uses intersection 39 at −114.59807666698381°, 35.02605198650903°. The sweep applies longitude and latitude offsets of −0.001°, zero and +0.001°. Report checks link endpoint integrity, anchor recovery, topology and median displacement, and the isolated-node control. The renderer builds the two figures from these outputs.

![Applied anchor offsets, median output displacement and maximum node residual](assets/perturbations.png)

The left panel overlays applied and median observed displacements. The right panel shows the worst absolute residual among nodes, in microdegrees. This measures sensitivity to a reference shift, not the true geolocation error of the source survey.

## Run and inspect

Import this v1 publication in AkôFlow Hub and run with Docker. An explicit anchor removes the need for an online geocoder. This example exports GMNS without running SUMO or simulating traffic. See the [source UTDF](source/bullhead.csv), [GMNS tables including signals](results/gmns.zip), [sweep](results/anchor-sweep.csv), and [validation](results/validation.json).

## Authors and reference

Xiangyong Luo, Yiran Zhang, and Xuesong (Simon) Zhou (2026), “utdf2gmns: A Python Package for Mobility Simulation from UTDF to SUMO,” *Journal of Open Source Software* 11(127), 10619. [Paper and DOI](https://doi.org/10.21105/joss.10619) · [Source repository](https://github.com/xyluo25/utdf2gmns) · [Software archive](https://doi.org/10.5281/zenodo.23817796).

The corridor is the upstream Bullhead City example at commit 35312e64d20688626e493f3c2d38de88798d7633. The upstream [MIT license notice](source/UTDF2GMNS-LICENSE) accompanies the workflow and data copy.

## Measured results

4 of 4 scientific checks passed. Baseline export: 22 nodes and 42 directed links. Reference recovery error: 1.42e-14 degrees. Maximum median displacement residual: 4.21e-09 degrees across nine offsets.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 3.74 | 14.0 | 1 |
| sweep | 28.95 | 66.2 | 3 |
| null | 5.63 | 56.1 | 1 |
| baseline | 7.76 | 56.5 | 1 |
| report | 1.66 | 0.0 | 1 |
| render | 6.53 | 42.3 | 1 |
