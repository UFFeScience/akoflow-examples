# Learning surfaces with an adaptive neuro-fuzzy model

This workflow measures how ANFIS-Toolbox 0.2.2 learns a known quadratic surface and separates two Gaussian clusters. An ANFIS model represents inputs with fuzzy membership functions, combines those memberships into rules, and fits an output for each rule. The examples are synthetic and use fixed 320/80 training/test splits from 400 observations per task.

![Synthetic quadratic regression and Gaussian classification inputs](assets/inputs.png)

## Workflow

Prepare creates the two datasets and a permuted version of the regression targets. Three independent activities then fit baseline regression and classification models, test nine regression combinations, and train the same baseline regressor with permuted targets. The sweep compares hybrid SGD/least squares, hybrid Adam/least squares and pure Adam across Gaussian, bell and triangular membership functions for 50 epochs. Report evaluates the held-out results and Render produces the gallery. The null keeps the predictors and split fixed and permutes the regression targets before training.

![Predicted regression surface with reference contours, classification boundary and learned membership functions](assets/models.png)

![Held-out error grid, per-epoch training losses and structured-versus-permuted test R²](assets/benchmark.png)

## Authors and references

- Daniel França, Manuella Aschoff, Tiago França, Danniel Macedo, Vitor França, Lucidio Cabral, Alisson Brito, Clauirton Siebra, and Tiago Araujo (2026), “ANFIS-Toolbox: A Python Package for Adaptive Neuro-Fuzzy Inference Systems,” *Journal of Open Research Software*, 14. [Article and DOI](https://doi.org/10.5334/jors.638)
- The experiment adapts the synthetic examples in the [MIT-licensed ANFIS-Toolbox 0.2.2](https://pypi.org/project/anfis-toolbox/0.2.2/). [Upstream code and license](https://github.com/dcruzf/anfis-toolbox)

## Measured results

All six AkôFlow activities completed. 4 of 5 scientific checks passed. Baseline test R² was 0.9997, RMSE 0.0294, and classification accuracy 97.5%. The permuted control had test R² -0.1316 and RMSE 1.7245. Checks not met include classification accuracy.

[Validation](results/validation.json) · [Sweep](results/sweep.csv) · [Training curves](results/convergence.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 1.05 | 0.0 | 1 |
| sweep | 16.39 | 19.9 | 2 |
| null | 4.39 | 19.3 | 1 |
| baseline | 4.54 | 19.3 | 1 |
| report | 1.19 | 0.0 | 1 |
| render | 5.92 | 41.1 | 1 |
