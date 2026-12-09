# Trajectory simplification, stops and segmentation with MovingPandas

How much can a trajectory be simplified before it loses important geometry, and how well can a detector recover planted stops? The workflow generates five synthetic tracks: a noisy sinusoidal path, a three-stop path, constant-speed transit and stationary controls, and a piecewise-speed path with two observation gaps. These are projected metric coordinates in EPSG:3857, not real GPS records. The samples use seed 42 and a nominal 10-second cadence.

![Original synthetic stop track and separate speed fixture with observation gaps](assets/stops-speed.png)

The upper panel marks the detected stops. The shaded gaps in the lower panel belong to the separate kinematic fixture. They are excluded from estimates of the nominal segment speeds.

## Workflow

The staging activity creates the tracks. Three analyses then run independently:

- **Generalization** compares Douglas–Peucker, Top-Down Time Ratio and minimum-distance simplification at tolerances of 10, 25, 50 and 100 m. It measures vertex retention, path length and Hausdorff distance to the noiseless path.
- **Stops** uses a 20 m diameter and 100 s minimum duration to recover planted dwell locations and test both transit and stationary controls.
- **Kinematics** estimates speed and bearing, splits the track at observation gaps and isolates the faster segments with a speed cutoff.

The report evaluates the benchmark thresholds and the final activity renders the gallery.

![Simplified traces against the noisy input at two tolerances](assets/generalization.png)

The methods can retain different vertices even when their plotted paths are close.

![Vertex retention and geometric error across tolerances](assets/tradeoffs.png)

Distance is measured in the projected coordinate plane. These synthetic cases are not a validation of GPS accuracy in real terrain.

## Run and inspect

Import this revision from the AkôFlow Hub and run in real mode with Docker. The bundled recipe pins MovingPandas 0.23.0. The validation JSON records the stop, speed, order and geometric checks, and the summary CSV contains the generalization sweep.

## Author and reference

Anita Graser (2019), “MovingPandas: Efficient Structures for Movement Data in Python,” *GI_Forum* 1, 54–68. [DOI](https://doi.org/10.1553/giscience2019_01_s54)

The algorithms come from the [MovingPandas contributors](https://github.com/movingpandas/movingpandas), under BSD-3-Clause. The generated tracks and original figures are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

6 of 6 scientific checks passed. Detected 3 planted stops, 0 stops in the transit control, and 3 gap-delimited segments. Held-segment speed estimates were 2.00 and 10.00 m/s.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| generalization | 7.87 | 63.8 | 1 |
| kinematics | 6.37 | 69.5 | 1 |
| render | 5.94 | 63.6 | 1 |
| report | 3.78 | 66.4 | 1 |
| stage | 5.71 | 56.4 | 1 |
| stops | 6.39 | 63.5 | 1 |
