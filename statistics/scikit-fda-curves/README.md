# Functional data analysis with scikit-fda

When observations are curves, noise, amplitude and timing variation can
obscure the structures of interest. This workflow verifies three ways of
separating them using synthetic curves with known ground truth.

1. Generate noisy periodic curves, a three-mode Karhunen–Loève process,
   and smoothly warped bimodal curves on a common 101-point grid.
2. Run three independent branches. Compare penalized B-spline and Fourier
   smoothing, estimate functional principal components, and register the
   phase-warped curves using the Fisher–Rao metric.
3. Aggregate the validation tests and render the fitted curves and modes.

The registration template is estimated from the input curves by the
library's default Karcher mean. The generating template is used only to
score the result, not to fit it. Component signs are adjusted for display
against the reference. Orthonormality is evaluated with Simpson
quadrature on the workflow's grid.

## Authors and reference

Carlos Ramos-Carreño, José Luis Torrecilla, Miguel Carbajo-Berrocal, Pablo
Marcos, and Alberto Suárez (2024),
[scikit-fda: A Python Package for Functional Data Analysis](https://doi.org/10.18637/jss.v109.i02),
*Journal of Statistical Software*, 109(2), 1–37. The workflow uses
[scikit-fda 0.10.1](https://pypi.org/project/scikit-fda/0.10.1/) under
BSD-3-Clause. Retain upstream notices when redistributing the package.
The synthetic data are generated with seed 42 and are not the datasets
reported in the article.

## Run

Import v1 from the Hub and select the installed Docker environment with
`community-docker-4slots`. The three analyses can overlap. The reported
results come from one execution. No slot-equivalence replay is claimed.

## Measured results

B-spline and Fourier smoothing reduced RMSE by 66.4% and 65.7%. Three functional components explained 99.84% of observed variance. Registration reduced average peak-location variance by 99.0%. 9 of 9 scientific checks passed.

![Noisy samples, known curve and B-spline or Fourier reconstructions](assets/smoothing.png)

Noisy samples, known curve and B-spline or Fourier reconstructions.

![Reference modes, estimated eigenfunctions and explained variance](assets/fpca.png)

Reference modes, estimated eigenfunctions and explained variance.

![Bimodal curves before and after Fisher–Rao registration](assets/registration.png)

Bimodal curves before and after Fisher–Rao registration.
