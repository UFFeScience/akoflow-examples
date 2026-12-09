# Right-censored survival analysis with lifelines

This synthetic benchmark asks how well common survival estimators recover
known survival curves and associations when some event times are censored.
It has no patient data, and the simulated group labels have no clinical
meaning.

1. Generate two cohorts of 2,000 observations. One has two Weibull groups
   with a known scale ratio. The other has three known log-hazard
   coefficients under a Weibull proportional-hazards process. Both use
   independent right-censoring.
2. Compare Kaplan–Meier estimates and log-rank separation, recover Cox
   coefficients and check scaled Schoenfeld residuals, compare three
   parametric AFT families, and score the Weibull model on five held-out
   folds. These four analyses use independent activities.
3. Check the targets and render survival curves, coefficient intervals
   and parametric model comparisons.

Pointwise Kaplan–Meier confidence bands are not simultaneous intervals.
Cox and full-cohort AFT concordance are descriptive in-sample scores.
The five-fold AFT score uses test folds and carries a separate criterion.
AIC compares likelihood-based models fitted to the same observations.
The simulations assume fixed covariates and no competing risks.

## Author and reference

Cameron Davidson-Pilon (2019),
[lifelines: survival analysis in Python](https://doi.org/10.21105/joss.01317),
*Journal of Open Source Software*, 4(40), 1317. This example uses
[lifelines 0.30.3](https://pypi.org/project/lifelines/0.30.3/) under the
MIT license. Preserve upstream notices when redistributing the package.
The data are generated locally with seed 42.

## Run

Import v1 from the Hub and use the installed Docker environment
`community-docker-4slots`. Four analyses can run in parallel. The
results come from one execution, without a slot-equivalence replay.

## Measured results

Log-rank p was 1.08e-37. Cox concordance was 0.725, while the five-fold held-out Weibull AFT concordance was 0.725. The fitted Weibull shape was 1.518, versus true shape 1.5. 10 of 10 scientific checks passed.

![Kaplan–Meier estimates, confidence bands and analytical survival](assets/km.png)

Kaplan–Meier estimates, confidence bands and analytical survival.

![Estimated and generating Cox log-hazard coefficients](assets/cox.png)

Estimated and generating Cox log-hazard coefficients.

![AFT survival curves and AIC comparison](assets/aft.png)

AFT survival curves and AIC comparison.
