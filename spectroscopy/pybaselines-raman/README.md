# Raman baseline correction with pybaselines

A broad fluorescence background can obscure peaks and distort their heights
and areas. This benchmark compares nine correction algorithms against a
known background in a synthetic Raman-like spectrum.

1. Generate 1,000 channels from 200 to 1,800 cm⁻¹, five Gaussian and
   Lorentzian peaks, a smooth fluorescence background and Gaussian noise.
2. Fit the same input in three independent branches. Compare Whittaker
   smoothing (AsLS, airPLS, arPLS), polynomial fitting (ModPoly, IModPoly,
   PenalizedPoly), and morphology or penalized splines (Mor, IMor,
   P-spline AsLS).
3. Rank by baseline RMSE and measure each method's peak-height and area
   errors, smoothness, and integrated corrected signal.

The proposed `zhang_fit` is not exposed by pybaselines 1.2.1. The third
polynomial method here is the supported `penalized_poly`; airPLS is
already included in the Whittaker branch. Peak-height error compares
local maxima within one planted width of each peak. Area uses three
widths and compares against the clean combined signal in the same
window, so neighboring tails are included consistently. Parameters are
fixed, not tuned per method against the truth. Rankings apply to this
synthetic spectrum and do not establish a universal best method.

## Author and reference

Donald Erb (2025),
[pybaselines: A Python library of algorithms for the baseline correction of experimental data](https://doi.org/10.5281/zenodo.5608581),
Zenodo software archive. This workflow uses
[pybaselines 1.2.1](https://pypi.org/project/pybaselines/1.2.1/) under
BSD-3-Clause. Preserve the upstream notices when redistributing it.
The inputs are synthetic, seeded with 20261209, and require no
external dataset.

## Run

Import v1 from the Hub and select the installed Docker profile
`community-docker-4slots`. The three method families can run in
parallel. Figures and metrics come from one execution, without a
slot-equivalence replay.

## Measured results

The lowest baseline RMSE in each family was achieved by arpls (0.0147), penalized_poly (0.0085), mor (0.0304). 13 of 14 scientific checks passed. Checks outside target: pspline_rmse.

![Synthetic Raman spectrum, planted peaks and baseline estimates](assets/overlay.png)

Synthetic Raman spectrum, planted peaks and baseline estimates.

![Baseline estimation errors by method family](assets/residuals.png)

Baseline estimation errors by method family.

![Baseline RMSE and maximum peak-height errors across nine methods](assets/ranking.png)

Baseline RMSE and maximum peak-height errors across nine methods.
