# Synthetic wrist-sensor spectra with ParaDigMa

Can the ParaDigMa feature extractor recover planted tremor and arm-swing frequencies, and does tremor-band power rise as expected when the input amplitude grows? This reproducible signal-processing benchmark uses synthetic triaxial gyroscope traces and contains no patient data.

![Synthetic three-axis gyroscope traces for tremor, swing, and stationarity](assets/signals.png)

The three inputs show a 5 Hz oscillation, an independent 1 Hz swing, and stationary noise. The plot shows the first two seconds of recordings that each span 180 seconds at 100 Hz. Angular-velocity amplitudes are in degrees per second.

## Workflow

Stage generates the signals with NumPy seed 20260326 and exports the input archive. A zero-phase 0.3–20 Hz bandpass is applied before feature extraction. The baseline uses ParaDigMa's tremor extractor on four-second windows and separately measures the planted swing frequency with its dominant-frequency function. Two independent branches vary the 5 Hz component's X-axis amplitude from 5 to 60 °/s and evaluate a noise-only rest control. Report checks recovered frequencies, monotonic power, finite feature values, and rest suppression. Render produces the three figures.

![Welch spectra of the three synthetic conditions](assets/spectra.png)

The shaded band marks 3–7 Hz, where the tremor feature is measured. The spectrum is summed across axes for comparison.

![Tremor power versus planted angular velocity amplitude](assets/amplitude.png)

The dashed reference shows quadratic power scaling. The report counts windows above a fixed feature threshold of 1. This is a benchmark-only flag, not a calibrated detection threshold or the upstream clinical classifier.

## Run and inspect

Import the v1 publication from the AkôFlow Hub and run on Docker. No external data or service credentials are needed by the workflow. Inspect the [input signals](results/signals.npz), [window features](results/baseline.csv), [amplitude sweep](results/sweep.csv), and [validation](results/validation.json).

## Authors and reference

Erik Post, Kars I. Veldkamp, Nienke A. Timmermans, Diogo C. Soriano (UFABC, Brazil), Vedran Kasalica, Peter Kok, Hayriye Cagnan, Bastiaan R. Bloem, Max A. Little, Yordan P. Raykov, Twan van Laarhoven, and Luc J. W. Evers (2026), “ParaDigMa: a Python toolbox for extracting Parkinson’s disease digital biomarkers from daily life wrist sensor data,” *Journal of Open Source Software* 11(119), 9502. [Paper and DOI](https://doi.org/10.21105/joss.09502) · [Source repository](https://github.com/biomarkersParkinson/paradigma) · [Software archive](https://doi.org/10.5281/zenodo.19207320).

The [Apache 2.0 license](source/PARADIGMA-LICENSE) for ParaDigMa accompanies the build. This adaptation validates planted frequencies and relative power under known conditions. It does not establish clinical accuracy or reproduce the paper’s patient analyses.

## Measured results

4 of 4 scientific checks passed. Recovered median tremor peak: 5.00 Hz. Swing peak: 1.00 Hz. Power increased 143.57× from 5 to 60 °/s. Rest power was 0.0046% of baseline, with 0 flagged windows.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| baseline | 9.67 | 65.6 | 1 |
| null | 8.74 | 56.4 | 1 |
| render | 7.08 | 61.3 | 1 |
| report | 3.31 | 45.6 | 1 |
| stage | 9.39 | 33.6 | 1 |
| sweep | 9.12 | 45.8 | 2 |
