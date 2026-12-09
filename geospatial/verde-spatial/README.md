# Spatial gridding and blocked validation with Verde

Random folds can make spatial predictions look better than they are by
putting neighboring observations in both training and test sets. This
workflow compares random and spatial folds and checks both against a
known synthetic anomaly field.

1. Generate irregular scalar survey lines and scattered vector readings
   over a 100 km square, with a noiseless 50×50 evaluation grid.
2. Run four independent analyses. Compare a trend–BlockMean–spline chain
   with raw splines and linear interpolation. Tune the same spline
   parameter grid separately with spatially blocked and random folds.
   Compare two independent scalar splines with elastic coupling via
   `VectorSpline2D`.
3. Report common-coverage scalar errors, cross-validation scores and
   vector errors, then render the survey and reconstructed maps.

The scalar survey contains line-level noise as well as point noise.
Linear interpolation is evaluated where it is finite. The grid oracle
is only used after fitting to quantify selection error, not as a
cross-validation input. The `mindist` parameter is part of the historical
experiment and is deprecated in this version. Coupled splines need not
outperform independent ones on a field that does not follow their
elastic assumptions.

## Author and reference

Leonardo Uieda (2018),
[Verde: Processing and gridding spatial data using Green's functions](https://doi.org/10.21105/joss.00957),
*Journal of Open Source Software*, 3(30), 957. Verde is part of the
[Fatiando a Terra](https://www.fatiando.org/) project. This workflow uses
[Verde 1.9.0](https://www.fatiando.org/verde/latest/) under BSD-3-Clause.
Preserve upstream notices if redistributing it. All survey data are
generated locally with seed 2018.

## Run

Import v1 from the Hub and use the installed Docker environment
`community-docker-4slots`. Four analyses can run in parallel. The
evidence comes from one execution without a slot-equivalence replay.

## Measured results

Block reduction retained 382 points and reduced sample count by 54.1%. Best random-fold R² was 0.9866, versus 0.9206 for blocked folds. Coupled and separate vector RMSE were 0.0801 and 0.0533. 4 of 9 scientific checks passed. Checks outside target: block_r2, block_normalized_rmse, block_vs_linear, spatial_vs_oracle, vector_vs_separate.

![Synthetic survey, gridded scalar anomaly, and residual](assets/scalar.png)

Synthetic survey, gridded scalar anomaly, and residual.

![Comparison of random and spatial folds against noiseless grid error](assets/cv.png)

Comparison of random and spatial folds against noiseless grid error.

![True and elastically coupled vector fields with error magnitude](assets/vector.png)

True and elastically coupled vector fields with error magnitude.
