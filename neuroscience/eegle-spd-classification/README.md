# Riemannian covariance classification with Eegle.jl

This benchmark tests whether an EEG-style synthetic dataset with known spatial patterns can be classified from channel covariances. It uses **Eegle.jl 0.3.0**, its covariance estimator, and its re-exported PosDefManifoldML minimum-distance-to-mean classifier with the Fisher (affine-invariant) metric.

![Example synthetic epochs for the two classes](assets/input.png)

## Workflow

1. Generate 120 balanced synthetic epochs, each with 16 channels and 500 samples at 250 Hz. Both classes have the same nominal mu and beta component amplitudes but different planted spatial fields. Gaussian channel noise and an unrelated 50 Hz component are added. No participant or clinical EEG data are used.
2. Run three independent analyses. The baseline uses 8–30 Hz filtering and 0.05 shrinkage. The sweep combines three bandpasses with three shrinkage values. The null repeats the baseline after randomly permuting the labels.
3. Aggregate the results and render the class covariance means and held-out classification scores.

Each epoch is individually filtered with a zero-phase fourth-order Butterworth design and channel-centred. Shrinkage blends the sample covariance with an equal-variance diagonal matrix. Five stratified folds are used. In each fold only training trials determine the class means. The output includes each held-out prediction and independently computed Fisher distances. Displayed means are from the first training fold only.

This is an intentionally controlled synthetic classification benchmark, not evidence of real motor-imagery decoding or clinical performance. The implementation uses one measured Docker run rather than a repeated-run or cross-profile comparison. The two runtime images keep Julia classification and Python plotting separate. The scientific activities run offline after image preparation.

## Results

All six AkôFlow activities completed. 4 of 4 scientific checks passed. Held-out balanced accuracy was 100.0% with true labels and 47.5% after label permutation. The baseline minimum eigenvalue over trial covariances and training-fold class means was 0.0415. Mean distance to the true class was 1.74, compared with 4.78 to the other class.

![Training-fold class Riemannian means](assets/means.png)

![Bandpass/shrinkage grid and true-label versus shuffled-label held-out accuracy](assets/accuracy.png)

[Specification](results/spec.json) · [Validation](results/validation.json) · [Baseline](results/baseline.json) · [Predictions](results/baseline-predictions.csv) · [Sweep](results/sweep.csv) · [Shuffled null](results/null.json)

Generate the portable workflow definition with `python3 scripts/create_workflow.py > workflow.json`, or import the published Hub version.

## Authors and reference

Marco Congedo and Fahim Doumi, “Eegle: An open-source Julia integrative package for EEG data analysis and machine learning,” *Journal of Open Source Software* 11(124), 10388 (2026), [doi:10.21105/joss.10388](https://doi.org/10.21105/joss.10388). Eegle.jl is MIT-licensed. This Community Explorer adaptation's synthetic epochs and derived tables are CC0-1.0 and generated figures are CC BY 4.0.

[Pinned upstream source](https://github.com/Marco-Congedo/Eegle.jl/tree/fb6cab54ad3e940852a846d1ff419799c190200b) · [Software archive](https://doi.org/10.5281/zenodo.21718881)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| community-eegle-v3-stage | 57.45 | 823.3 | 6 |
| community-eegle-v3-sweep | 92.99 | 793.5 | 5 |
| community-eegle-v3-baseline | 92.85 | 896.5 | 5 |
| community-eegle-v3-null | 90.63 | 1015.0 | 9 |
| community-eegle-v3-report | 22.58 | 525.4 | 2 |
| community-eegle-v3-render | 22.82 | 38.3 | 2 |
