# Recovering residence patches from noisy animal tracks

Can a telemetry-processing pipeline recover three known stops from a trajectory with noisy fixes and sudden false displacements? This workflow uses the speed, rolling median and residence-patch kernels from **tools4watlas 2.0.0**, with a deterministic synthetic benchmark that supplies the true stop locations, durations and injected outlier IDs.

![The 3,600 synthetic observations, with injected spikes and known stop locations](assets/input.png)

## Workflow

1. Generate three residence bouts separated by 400 m, joined by transit. The 3,600 fixes have 5 m Gaussian position noise and 180 deliberately displaced fixes. A separate 1,800-fix control moves at a constant 8 m/s.
2. Run three independent branches. The baseline uses a 20 m/s outlier threshold and 50 m patch buffer. The sweep crosses three thresholds (10, 20, 35 m/s) with three buffers (25, 50, 100 m). The null runs the baseline configuration on transit only.
3. Evaluate the scientific checks and render the recovery, sensitivity and control diagnostics.

The spike filter requires excessive incoming and outgoing speeds at the same fix. The median window is 21 fixes and the residence-speed threshold is 3 m/s. Those two thresholds have different roles. The wrapper explicitly returns an empty result when no proto-bout can satisfy the kernel's minimum duration and fixes. It treats an upstream segmentation error as an error when a qualifying bout exists. This workflow uses unmodified, pinned upstream processing functions and their helpers, not the full plotting, mapping or database stack.

The coordinates are local and synthetic. The example is not an analysis of real Wadden Sea animals. The benchmark uses a single measured Docker execution and does not claim repeated-run identity or a cross-profile speedup.

## Results

All six AkôFlow activities completed. 7 of 7 scientific checks passed. The baseline recovered 3 patches matching 3 planted stops. Total residence was 6961 s against 6954 s, and spike removal recall was 100.00%. The uniform transit control yielded 0 patches out of 1800 fixes. Maximum centroid error was 0.344 m.

![Filtered trajectory and recovered versus known stop centroids](assets/patches.png)

![Threshold and buffer sensitivity](assets/sensitivity.png)

![Uniform transit benchmark speed and residence threshold](assets/control.png)

[Validation](results/validation.json) · [Patch durations and centroids](results/patches.csv) · [Baseline scores](results/baseline.json) · [Sensitivity grid](results/sweep.csv) · [Null control](results/null.json) · [Ground truth](results/truth.csv)

To generate the workflow definition, run `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow, or import the published Hub version. Execution is offline after the Docker image is prepared.

## Authors and reference

Johannes Krietsch and Allert I. Bijleveld (NIOZ Royal Netherlands Institute for Sea Research), “tools4watlas: An R package for processing and visualizing high-throughput tracking data,” *Journal of Open Source Software* 11(127), 11010 (2026), [doi:10.21105/joss.11010](https://doi.org/10.21105/joss.11010). Some upstream functions are derived from atlastools by Pratik R. Gupte and colleagues, as documented in the source headers. The pinned tools4watlas source and calling script here are distributed under GPL-3.0-or-later. Synthetic data and result tables are CC0-1.0, and generated figures are CC BY 4.0.

[Pinned upstream revision](https://github.com/allertbijleveld/tools4watlas/tree/609ffc8ccbc35390fdbe750aee76c59f1bb04cbd) · [Upstream license](source/UPSTREAM-LICENSE.md) · [GPL v3 text](source/COPYING)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 2.63 | 66.3 | 1 |
| sweep | 6.32 | 65.3 | 1 |
| null | 4.23 | — | 0 |
| baseline | 4.81 | — | 0 |
| report | 1.37 | — | 0 |
| render | 2.07 | 63.9 | 1 |
