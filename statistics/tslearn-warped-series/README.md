# Clustering time-shifted waveforms with tslearn

Can elastic distances recover waveform families even when their peaks arrive at different times? This benchmark generates 90 series of 64 observations across three classes: a single pulse, a double pulse and a damped oscillation. Independent shifts range from −10 to +10 samples, with additive Gaussian noise. A separate white-noise dataset provides a negative control. The generator uses seed 20260401.

![Synthetic waveform inputs before alignment](assets/inputs.png)

Each panel shows the 30 series generated from one known waveform. Labels are used only for evaluation, not for training the clusters.

## Workflow

After staging the series, three activities run independently:

- **Clustering** runs Euclidean, DTW and Soft-DTW time-series k-means and evaluates adjusted Rand index (ARI), normalized mutual information and silhouette.
- **Prototypes** compares the arithmetic mean, DTW barycenter averaging (DBA), and Soft-DTW barycenters across three smoothing parameters on shifted single pulses.
- **Controls** fits DTW clusters on white noise with independently assigned labels and checks DTW identity, symmetry, amplitude scaling and common-offset invariance.

The report evaluates the stated thresholds. The last activity renders the gallery. Each clustering fit uses one initialization with a fixed seed and a finite iteration budget.

![Prototype shapes and the true unshifted pulse](assets/prototypes.png)

Peak height and DTW distance measure different aspects of the prototype. The true pulse is not given to the fitting algorithm.

![Learned centres and clustering scores](assets/clustering.png)

ARI and normalized mutual information compare labels across methods. Silhouettes use the respective method's distance and are not directly comparable as a common absolute metric. This synthetic run does not estimate average performance across seeds or prove that DTW satisfies all metric axioms.

## Run and inspect

Import this revision from the AkôFlow Hub and run in real mode with Docker. The image recipe pins tslearn 0.10.0. The validation JSON and summary CSV report the clustering scores, prototype distances and controls. The CPU and memory CSVs describe one execution.

## Authors and reference

Romain Tavenard, Johann Faouzi, Gilles Vandewiele, Felix Divo, Guillaume Androz, Chester Holtz, Marie Payne, Roman Yurchak, Marc Rußwurm, Kushal Kolar, and Eli Woods (2020), “Tslearn, A Machine Learning Toolkit for Time Series Data,” *Journal of Machine Learning Research* 21(118), 1–6. [Paper](https://www.jmlr.org/papers/v21/20-091.html)

Credit for the algorithms goes to the [tslearn contributors](https://github.com/tslearn-team/tslearn) under BSD-2-Clause. Synthetic inputs are offered under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) and original figures under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

5 of 6 scientific checks passed. ARI (Euclidean, DTW, Soft-DTW) was 0.116, 1.000, 0.767. The mean and DBA peak amplitudes were 0.399 and 0.897, and null ARI was 0.005. Checks outside target: elastic_recovery.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| clustering | 51.68 | 241.9 | 5 |
| controls | 36.87 | 224.0 | 3 |
| prototypes | 41.90 | 241.2 | 4 |
| render | 8.08 | 39.4 | 1 |
| report | 6.92 | 34.8 | 1 |
| stage | 11.40 | 14.5 | 1 |
