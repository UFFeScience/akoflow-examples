# Compressing a multi-scale signal with quantics tensor trains

A quantics tensor train (QTT) writes the index of a length-`2^R` vector using `R` binary digits, then represents the resulting tensor as a sequence of small cores. The bond dimensions connecting those cores determine how many parameters the representation needs. This experiment uses trainsum 0.0.5 to measure the relationship between reconstruction error and storage on a smooth synthetic signal and a seeded white-noise control.

![Analytic multi-scale signal and a window of the seeded noise control](assets/inputs.png)

## Workflow

Prepare samples a combination of Gaussian envelopes and a localized oscillation on midpoint grids and generates independent Gaussian noise. Three branches run independently. Baseline contracts the QTT with itself and compares that sum of squares with the dense NumPy reference. Sweep measures the reconstruction error, largest bond and storage at four SVD cutoffs on three grids. The control applies the same decomposition to white noise and a smooth signal at the same grid depth and cutoff. Report aggregates those tests and Render creates the figures. A compression ratio below one means that the core arrays store more scalars than the original dense vector.

![Baseline reconstruction residual and grid-resolution error curves](assets/accuracy.png)

![Bond size, storage ratios and the tolerance-resolution sweep](assets/compression.png)

## Authors and references

- Paul Haubenwallner and Matthias Heller (2026), “trainsum – A Python package for quantics tensor trains,” *SciPost Physics Codebases*, 82. [Article and DOI](https://doi.org/10.21468/SciPostPhysCodeb.82)
- This workflow calls the unmodified [trainsum 0.0.5 package](https://pypi.org/project/trainsum/0.0.5/), distributed under the EUPL-1.2. See the [upstream source and license](https://github.com/fh-igd-iet/trainsum). The signal, noise and plots are generated for this experiment.

## Measured results

All six AkôFlow activities completed. 4 of 4 scientific checks passed. Baseline reconstruction and contraction relative errors were 6.4e-13 and 3.74e-16. The finest smooth grid compressed by 11.3× at the 1e-8 cutoff. At the matched control setting, white noise had largest bond 64 and ratio 0.375× vs. 12 and 3.99× for the smooth signal.

[Validation](results/validation.json) · [Sweep](results/sweep.csv) · [Noise control](results/null.json)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 8.76 | 9.5 | 1 |
| null | 3.40 | 46.0 | 1 |
| sweep | 3.65 | — | 0 |
| baseline | 3.30 | — | 0 |
| render | 7.03 | 55.6 | 1 |
| report | 2.56 | — | 0 |
