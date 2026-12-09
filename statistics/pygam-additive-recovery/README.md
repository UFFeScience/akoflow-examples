# Nonlinear additive recovery and controls with pyGAM

Can penalized splines recover known nonlinear effects while avoiding spurious fits to noise? This benchmark generates 600 samples per synthetic dataset, with 480 used for training and 120 held out. The Gaussian response combines a sine, a quadratic and a linear effect. Separate fixtures use Poisson counts, a noisy increasing curve and independent Gaussian noise. Seeds 42, 43 and 44 reproduce the inputs.

![Estimated Gaussian smooths and their known generating effects](assets/gaussian.png)

The plots centre each smooth and analytical component over the same grid. The shaded regions are nominal pointwise 95% intervals and should not be interpreted as simultaneous bands.

## Workflow

The staging activity generates the datasets. Three analyses then run independently:

- **Gaussian recovery** fits a LinearGAM with a shared penalty selected by generalized cross-validation and compares it with default and weak smoothing.
- **Counts and shape** estimates a Poisson mean-rate surface and compares monotone and unconstrained smooths on the increasing fixture.
- **Controls** assesses held-out performance on a pure-noise target and tests whether doubling the Gaussian response doubles predictions at a fixed penalty.

The report evaluates the specified thresholds and the final activity renders the gallery.

![Estimated count rate and constrained versus unconstrained fit](assets/counts.png)

The rate comparison uses the known Poisson expectation, not a single noisy count. The monotonicity check is evaluated on a dense grid rather than inferred from the plot.

![Penalty sweep, effective degrees of freedom and scaling residuals](assets/controls.png)

The pure-noise fixture is an out-of-sample negative control. These examples test one seed per data generator, not statistical performance in general.

## Run and inspect

Import this revision from the AkôFlow Hub and run in real mode with Docker. The recipe pins pyGAM 0.12.0. The validation JSON contains results and thresholds, and the summary CSV records the primary measurements.

## Authors and reference

Daniel Servén, Charlie Brummitt, Franz Király, JodesL, Denise Schmitz, Zachariah Carmichael, Alejandro Ouslan, Fräntz Miccoli, IlyesD, Jonathan Taylor, Joseph Egan, Luc Lapenta, Lucas Servén Marín, Shishin Mo, Shushank Ranjan, Stephen Anthony Rose, Thomas Kraxner, Umberto Fasci, Viktor Szépe, Yasser El Haddar, hlink, Hassan Abedi, and nicoleta-kyo (2025), *dswah/pyGAM: v0.12.0*, Zenodo. [Version DOI](https://doi.org/10.5281/zenodo.17981758) · [Concept DOI](https://doi.org/10.5281/zenodo.1208723)

Credit for the model fitting goes to the [pyGAM contributors](https://github.com/dswah/pyGAM), under Apache-2.0. The generated inputs and original figures are offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

5 of 6 scientific checks passed. Gaussian held-out R² was 0.918, rate correlation was 0.861, and the null R² was -0.077. The maximum response-scaling residual was 0.00e+00. Checks outside target: poisson_rate.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| controls | 6.43 | 59.8 | 1 |
| counts | 5.75 | 63.0 | 1 |
| gaussian | 5.76 | 35.9 | 1 |
| render | 7.58 | 31.3 | 1 |
| report | 4.44 | 32.5 | 1 |
| stage | 4.44 | 31.5 | 1 |
