# Numerical differentiation of noisy signals with PyNumDiff

Differentiation can amplify small observation errors. This benchmark compares four numerical differentiators against the exact derivative of a damped sinusoid sampled from 0 to 4 seconds. It uses four Gaussian noise levels and two sampling intervals. The data are synthetic and generated with seed 42. Within each sampling interval the noise levels share a standardized draw so the sweep isolates noise amplitude.

![Noisy input, clean signal and derivative estimates](assets/derivatives.png)

The baseline uses 0.01 s sampling and noise standard deviation 0.05. The unregularized first-order difference provides a reference for how much regularization suppresses noise.

## Workflow

Staging generates the signals and analytical references. Three branches run independently:

- **Baseline** compares first-order differences, Savitzky–Golay, a Rauch–Tung–Striebel smoother, and iterative total variation.
- **Sweep** evaluates the same methods across two sampling intervals and four noise levels. The regularization parameters are specified before fitting rather than optimized against the analytical derivative.
- **Polynomial control** tests whether the cubic Savitzky–Golay fit recovers the derivative of a noiseless cubic.

The report evaluates the stated thresholds. The final activity renders the figures. All error metrics use the same interior time interval, 0.2–3.8 s, to separate differentiation accuracy from edge handling.

![Interior derivative error versus the standard deviation of input noise](assets/sweep.png)

The curves describe this damped sinusoid with fixed settings, not a general ranking of the methods.

![Noiseless cubic derivative and numerical residual](assets/cubic.png)

## Run and inspect

Import this revision from the AkôFlow Hub and run in real mode with Docker. The recipe pins PyNumDiff 0.3. Its iterative total-variation method uses SciPy and does not require CVXPY for this workflow. The validation JSON records the checks and the summary CSV contains the full noise sweep.

## Authors and reference

Pavel Komarov, Floris van Breugel, Maria Protogerou, and J. Nathan Kutz (2026), “PyNumDiff: Practical Numerical Differentiation for Noisy Data,” *Journal of Open Source Software* 11(127), 11172. [DOI](https://doi.org/10.21105/joss.11172)

The differentiators are provided by the [PyNumDiff contributors](https://github.com/florisvb/PyNumDiff) under the MIT license. Synthetic signals are offered under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) and original figures under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

4 of 4 scientific checks passed. Baseline derivative RMSE (finite difference, Savitzky–Golay, Kalman, total variation) was 6.523, 0.456, 0.084, 0.359. The cubic control RMSE was 1.31e-14.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| baseline | 8.36 | 36.5 | 1 |
| polynomial | 5.66 | 39.1 | 1 |
| render | 6.46 | 39.6 | 1 |
| report | 3.63 | 34.6 | 1 |
| stage | 4.03 | 32.1 | 1 |
| sweep | 19.39 | 79.4 | 2 |
