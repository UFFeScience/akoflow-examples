# Reconstructing a nanograting from synthetic CD-SAXS

This workflow estimates the height, bottom width and sidewall angle of a symmetric trapezoid from its synthetic critical-dimension small-angle X-ray scattering pattern. It uses the CPU forward model from **cdsaxs 0.0.2**, DEAP's CMA-ES and an emcee posterior. Because the geometry is planted, recovery can be checked directly.

![Synthetic input intensities over six Bragg orders](assets/input.png)

## Workflow

1. Generate intensities on six nonzero in-plane Bragg orders and 34 vertical reciprocal-space points. Pitch is fixed at 100 nm. Seeded Gaussian noise has a pointwise standard deviation proportional to intensity plus a small common floor.
2. Run three independent branches. The baseline fits three geometric parameters at 1% noise and samples each marginal posterior. The sweep compares three relative noise levels and three compute budgets. The null sets both contrast and background to zero in the forward intensity model.
3. Evaluate the error and uncertainty criteria and render the reconstructed profile, posterior, and sensitivity figures.

The benchmark fits only geometry. Pitch, intensity scale, damping, symmetry, and background are fixed. The model uses known per-point noise scales, uniform bounded parameter priors and a locally whitened MCMC parameterization. Short MCMC chains in the sweep measure budget sensitivity and are not evidence of universally calibrated coverage. The constant noise draw across noise levels isolates the effect of noise amplitude. The best objective so far is retained across CMA generations, so the residual cannot increase by construction. The sweep varies **noise and compute budget**, not the number of stacked layers. The zero-contrast check tests the forward model, not the identifiability of a no-signal inverse fit.

The workflow represents one measured Docker execution. It does not claim repeated-run byte identity or cross-profile speedup. This synthetic benchmark is not a reconstruction from a synchrotron experiment.

## Results

All six AkôFlow activities completed. 6 of 6 scientific checks passed. The optimum reconstructed height 22.998 nm, bottom width 38.950 nm, and sidewall angle 79.073 degrees, against 23 nm, 39 nm, and 79 degrees. The reduced chi-squared was 1.095. The zero-contrast model returned maximum absolute intensity 0.

![True and fitted geometry with scattering curves](assets/profile.png)

![Marginal posteriors and paired projections with planted geometry marked](assets/posterior.png)

![Sensitivity to noise and compute budget](assets/sweep.png)

[Input grid and intensities](results/input.csv) · [Input specification](results/spec.json) · [Validation](results/validation.json) · [Baseline](results/baseline.json) · [Fit](results/fit.csv) · [Posterior samples](results/posterior.csv) · [Sweep](results/sweep.csv) · [Null](results/null.json)

Generate a portable workflow definition with `python3 scripts/create_workflow.py > workflow.json`, or import the published Hub version. The scientific run is offline after the Docker image has been prepared.

## Authors and reference

Nischal Dhungana, Guillaume Freychet, and Matthew Bryan, “cdsaxs: A model fitting package for CD-SAXS data analysis,” *Journal of Open Source Software* 11(121), 7559 (2026), [doi:10.21105/joss.07559](https://doi.org/10.21105/joss.07559). The package is MIT-licensed. The synthetic input and derived tables of this Community Explorer adaptation are CC0-1.0 and generated figures are CC BY 4.0.

[Upstream repository](https://github.com/CEA-MetroCarac/cdsaxs) · [PyPI release](https://pypi.org/project/cdsaxs/0.0.2/)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 5.00 | 34.6 | 1 |
| null | 6.42 | 68.6 | 1 |
| baseline | 46.00 | 98.9 | 4 |
| sweep | 108.41 | 99.0 | 10 |
| report | 5.06 | 36.4 | 1 |
| render | 6.39 | 40.2 | 1 |
