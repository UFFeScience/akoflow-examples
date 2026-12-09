# Optical emission-line recovery and resampling with specutils

How accurately can a spectral analysis pipeline recover known emission lines after subtracting a fitted continuum? This benchmark generates an optical spectrum at 1 Å intervals from 4000 to 7000 Å. It injects Gaussian Hβ, [O III] and Hα profiles with 3 Å standard deviation into a smooth quadratic continuum. The noise uses seed 42, and the line-free control uses the same noise. No telescope spectrum is used.

![Synthetic optical spectrum and fitted continuum](assets/spectrum.png)

The line-free control and the spectrum with injected emission share the same underlying continuum.

## Workflow

The first activity stages the spectra. Three analyses then run independently:

- **Line recovery** estimates the continuum with a degree-two Chebyshev fit, excluding the emission windows, and measures each line's flux, centroid, equivalent width and moment-based FWHM.
- **Resampling** compares flux-conserving rebinning and linear interpolation at 2 Å and 0.5 Å spacings. Bin edges cover the same 4000–7000 Å support. A smoothing diagnostic compares the integral on an interior interval to avoid padding effects.
- **Controls** check whether the line-free flux is consistent with zero under the injected noise and whether doubling the input flux doubles measured line flux without changing the centroids or equivalent widths.

The report checks the tolerances and the final activity renders the figures.

![Continuum-subtracted measurements and injected emission profiles](assets/lines.png)

The equivalent-width convention reports emission as negative. The null calculation uses the independent per-pixel noise scale and does not propagate a separate continuum-fit covariance.

![Coarse Hα rebinning detail and matched-support integral error](assets/resampling.png)

The resampling comparison uses a piecewise-constant reference integral over exactly the same wavelength support. It does not establish relative performance on all spectral profiles.

## Run and inspect

Import this revision from the AkôFlow Hub and run in real mode with Docker. The image recipe pins specutils 2.5.0 and Astropy 7.2.0. The CSV contains the line measurements and the validation JSON also records the resampling and control outcomes.

## Authors and reference

Nicholas Earl, Ricky O’Steen, Erik Tollerud, brechmos, Wolfgang Kerzendorf, Ivo Busko, et al. (2026), *astropy/specutils: v2.5.0*, Zenodo. [Version DOI](https://doi.org/10.5281/zenodo.24688639) · [Concept DOI](https://doi.org/10.5281/zenodo.1421356)

The analysis uses the [specutils contributors' library](https://github.com/astropy/specutils), released under BSD-3-Clause. Synthetic inputs and original figures are offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

4 of 5 scientific checks passed. Maximum centroid error was 0.400 Å and maximum relative line-flux error was 1.18%. The maximum null excursion was 1.17 noise standard deviations. Checks outside target: centroids.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| controls | 10.93 | 48.2 | 1 |
| recovery | 16.24 | 28.5 | 1 |
| render | 7.22 | 49.6 | 1 |
| report | 5.13 | 50.5 | 1 |
| resampling | 11.70 | 60.1 | 1 |
| stage | 7.11 | 29.7 | 1 |
