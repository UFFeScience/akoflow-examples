# Separating overlapping synthetic SEC-SAXS peaks

How much do component count and baseline choice change the fit when two elution peaks overlap? This example uses a synthetic 120-frame by 150-q-bin matrix, with known radii, mild baseline drift, and deterministic noise. It has no biological samples and makes no claim about a particular molecule.

## Author / reference

Masatsuyo Takahashi and Nobutaka Shimizu, “Molass Library: A Python Package for SEC-SAXS Data Analysis,” *Journal of Open Source Software* 11(124), 10403 (2026), [doi:10.21105/joss.10403](https://doi.org/10.21105/joss.10403). The workflow uses [Molass v1.4.1](https://github.com/biosaxs-dev/molass-library/tree/v1.4.1), GPL-3.0, archived at [Zenodo](https://doi.org/10.5281/zenodo.21765736). Synthetic data and derived tables are CC0-1.0. Figures are CC BY 4.0.

## Workflow

1. Generate overlapping exponentially modified Gaussian elution peaks with known Guinier curves, then add a drift and measurement noise. Generate a flat reference with no elution peak.
2. Fit the two-component baseline, sweep one to three components with linear, integral, and linear-plus-minimum baseline corrections, and run the flat reference. These three branches can run independently.
3. Compare the reconstructed peak centers, fitted radii of gyration, and residuals with the known inputs. Render the matrix, decomposed peaks and spectra, and sensitivity curves.

This is a method adaptation. It uses Molass's EGH peak model, integral and LPM baseline routines, and Guinier slope regression, with a small SciPy variable-projection driver rather than the full automated Molass pipeline. The linear baseline uses endpoint least squares. Radii are estimated from positive low-q points only. The flat reference is an exact known negative control, not a test of noisy detection limits.

## Input and results

![Synthetic elution intensity matrix](assets/input.png)

![Recovered peaks and component scattering curves](assets/decomposition.png)

![Residual error versus component count for each baseline](assets/sweep.png)

## Reproduce

Generate the workflow definition with `python3 scripts/create_workflow.py`, then import it into AkôFlow. The image is CPU-only and each activity uses one compute thread. This report records one successful run, without cross-profile benchmarking.

## Measured results

All six AkôFlow activities completed. 6 of 6 scientific checks passed. The maximum peak-center error was 0.50 frames. Recovered radii were [18.028630102793176, 29.96429410947156] Å versus [18.0, 30.0] Å. RMS residual fell from 0.043482 to 0.00062291 with two components. The flat reference returned 0 peaks.

[Validation details](results/validation.json) · [Sweep results](results/sweep.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 12.56 | 19.5 | 1 |
| null | 8.16 | 50.7 | 1 |
| sweep | 10.60 | 61.0 | 1 |
| baseline | 7.38 | 36.4 | 1 |
| report | 4.14 | 47.2 | 1 |
| render | 6.03 | 53.0 | 1 |
