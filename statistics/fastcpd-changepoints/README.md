# Finding changes in well logs, room temperature, and road casualties

A change-point model asks where a time series switches between regimes. This workflow exercises fastcpd 1.0.0 on three packaged datasets and two simulated controls. It compares exact segment fitting with sequential gradient updates on the same well-log model, tests how the penalty affects the number of temperature changes, and compares two fits of the same AR(1) model to seasonally differenced British road casualties. Detected changes in the real series are model estimates, not labeled ground truth or evidence of causation.

![Input time series for the well log, room temperature and drivers](assets/input.png)

## Workflow

Prepare loads the three datasets packaged with fastcpd and generates a seeded series with two known level shifts plus a white-noise control. Three independent activities then run in parallel. Baseline compares PELT and SeGD on an intercept-only well-log regression and separately fits a mean-change model and compares exact versus sequential fits for the road casualty AR(1). Sweep compares BIC, mBIC and MDL and three numeric penalties on the well log and temperature series. Controls check the known simulated breaks and count false detections in white noise. Report evaluates the checks, while Render draws the input and result figures.

![Well-log PELT and SeGD breakpoints overlaid on the same series](assets/detections.png)

![Temperature penalty sensitivity and recovery of two simulated breaks](assets/sensitivity.png)

## Authors and references

- Xingchi Li and Xianyang Zhang (2026), “fastcpd: Fast Change Point Detection in R,” *Journal of Statistical Software* 116(6), 1–53. The workflow uses the authors’ Apache-2.0-licensed R package. [Article and DOI](https://doi.org/10.18637/jss.v116.i06)
- Xianyang Zhang and Trisha Dawn (2023), “Sequential Gradient Descent and Quasi-Newton’s Method for Change-Point Analysis,” *AISTATS*. [Method paper](https://proceedings.mlr.press/v206/zhang23b.html)
- The well log is attributed to Ruanaidh and Fitzgerald’s *Numerical Bayesian Methods Applied to Signal Processing* and sourced through the Alan Turing Institute’s TCPD collection, identified by fastcpd as MIT-licensed. [TCPD collection](https://github.com/alan-turing-institute/TCPD)
- Room temperature is taken from fastcpd’s packaged subset of Luis Candanedo’s *Occupancy Detection* dataset (UCI, 2016, CC BY 4.0). The original study is by Luis Candanedo and Véronique Feldheim. This workflow analyzes temperature shifts, not the occupancy labels. [UCI dataset and attribution](https://doi.org/10.24432/C5X01N)
- The driver casualty series comes from R’s *Seatbelts* data covering 1969–1984, credited there to A. C. Harvey’s book and the work of Durbin and Koopman. Harvey and Durbin analyzed these data in their seat-belt legislation study. [R dataset documentation](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/UKDriverDeaths.html) · [Harvey and Durbin (1986)](https://doi.org/10.2307/2981553)

## Scope of this benchmark

fastcpd 1.0.0 forces exact fitting for its dedicated mean-change family. To compare algorithms without silently running exact fitting twice, the well-log comparison uses Gaussian regression with an intercept and no covariates. The dedicated mean-change result is included separately. The penalty sweep covers the well log and room temperature separately. Both simulated controls use 1,000 observations, seed 42, unit-variance Gaussian noise and the mBIC criterion. This run does not compare slot configurations or test bitwise reproducibility.

## Measured results

All six AkôFlow activities completed. 3 of 4 scientific checks passed. The simulated series has breaks after samples 250 and 600. The detector returned [250, 600] and reported 0 breaks in the white-noise series. Checks not met include well numeric penalty monotonic.

[Validation details](results/validation.json) · [Baseline breakpoints](results/baseline.csv) · [Penalty sweep](results/sweep.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| community-fastcpd1150-v5-prepare | 8.49 | 32.8 | 1 |
| community-fastcpd1150-v5-null | 3.36 | 131.4 | 1 |
| community-fastcpd1150-v5-baseline | 18.80 | 205.8 | 2 |
| community-fastcpd1150-v5-sweep | 7.51 | 131.5 | 1 |
| community-fastcpd1150-v5-render | 11.33 | 131.0 | 1 |
| community-fastcpd1150-v5-report | 3.46 | — | 0 |
