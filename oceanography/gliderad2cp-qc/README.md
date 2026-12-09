# Reconstructing glider current profiles after quality control

How does a stricter correlation cutoff change the number of usable measurements and the error in the reconstructed ocean current? This example benchmarks gliderad2cp 1.0.0 on eight synthetic dives over 0–200 m, using known eastward and northward velocity profiles.

![Synthetic correlation scores for one measurement channel across dives and depth](assets/quality.png)

The low-correlation samples carry extra noise and a positive bias. Four synthetic measurement channels exercise the package's quality masks. They are proxies for gridded shear, not native Nortek instrument files or physical beam rotations.

## Workflow

Stage produces a deterministic mission with NumPy seed 20261209. Three independent branches reconstruct the nominal profiles at threshold 80, compare thresholds 50, 70, 80 and 90, and run a stationary zero-current control. Each uses the package's beam-QC kernel and then averages paired proxy channels, interpolates gaps in depth, and calls the package's vertical integration and dive-average current referencing kernels. The prescribed reference is the exact depth-bin dwell-time-weighted mean of the synthetic velocity. It is not a GPS-derived estimate.

Report checks baseline RMSE against 0.02 m/s, closure of the dwell-time-weighted mean, monotonic retention, and the quiescent limit. Render produces the figures. This isolated comparison does not test raw-file decoding, attitude corrections, or field shear-bias regression.

![Known velocity profiles and reconstructed profiles for three dives](assets/profiles.png)

Solid curves show truth and dashed curves show reconstructions. The horizontal axes are in m/s and depth increases downward.

![Retention and error against correlation threshold](assets/sweep.png)

The left panel counts measurements surviving the masks before interpolation. The right panel shows the east/north profile RMSE after integration and referencing. A stricter threshold can reduce noise while also removing measurements needed for accurate reconstruction.

## Run and inspect

Import this v1 publication and run it with Docker. No field data, instrument conversion program, or service credentials are needed. See the [synthetic input archive](results/mission.npz), [velocity profiles](results/profiles.csv), [QC sweep](results/sweep.csv), and [validation](results/validation.json).

## Authors and reference

Bastien Y. Queste, Callum Rollo, Estel Font, and Martin Mohrmann (2026), “gliderad2cp: A Python package to process Nortek AD2CP velocity profiles from gliders,” *Journal of Open Source Software* 11(127), 8342. [Paper and DOI](https://doi.org/10.21105/joss.08342) · [Source repository](https://github.com/bastienqueste/gliderad2cp) · [Software archive](https://doi.org/10.5281/zenodo.23010182).

The [MIT license notice](source/GLIDERAD2CP-LICENSE) accompanies the workflow. This example uses self-generated synthetic data and does not reproduce the paper's field missions.

## Measured results

4 of 4 scientific checks passed. Baseline profile RMSE: 0.00135 m/s at 79.5% retention. Maximum dwell-time-weighted reference residual: 3.47e-17 m/s. Quiescent maximum absolute current: 0 m/s.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| baseline | 7.80 | 51.3 | 1 |
| null | 6.98 | 50.6 | 1 |
| render | 7.70 | 65.4 | 1 |
| report | 4.66 | 43.7 | 1 |
| stage | 11.57 | 22.0 | 1 |
| sweep | 7.42 | 65.1 | 1 |
