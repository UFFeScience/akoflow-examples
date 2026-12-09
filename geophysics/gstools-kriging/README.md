# Anisotropic variograms, kriging and conditional fields with GSTools

A synthetic Matérn field gives a known orientation and correlation structure. This benchmark asks whether directional semivariograms recover that structure, whether allowing linear drift improves predictions at held-out stations, and whether conditional simulations honor every station value.

![Synthetic field with 250 irregular station locations](assets/inputs.png)

The surface combines a seeded anisotropic field and a linear drift. The observations at the 250 marked locations also include independent Gaussian nugget noise. This is not a real-world dataset. The synthetic surface and point pattern use seeds 20220420 and 20220421.

## Authors and reference

Sebastian Müller, Lennart Schüler, Alraune Zech, and Falk Heße (2022), “GSTools v1.3: a toolbox for geostatistical modelling in Python,” *Geoscientific Model Development* 15, 3161–3182. [DOI 10.5194/gmd-15-3161-2022](https://doi.org/10.5194/gmd-15-3161-2022). This workflow is a method adaptation using [GSTools 1.7.0](https://pypi.org/project/gstools/1.7.0/) under the [upstream LGPL license](https://github.com/GeoStat-Framework/GSTools/blob/v1.7.0/LICENSE).

## Workflow

1. Generate the seeded Matérn field on a 100 × 100 grid, add drift, and sample 250 irregular locations.
2. Estimate two directional semivariograms after removing a fitted linear trend. Fit shared variance and nugget with separate directional scales. Independently compute ordinary and universal kriging leave-one-out errors from their augmented kriging inverses. Both prediction branches use the known synthetic covariance rather than a covariance estimated from the complete observed data. This isolates the effect of the drift model.
3. Produce 32 seeded conditional realizations in four independent batches. The conditional simulations use universal kriging with exact observation conditioning and the known covariance. Their uncertainty is assessed between stations, not inferred from an independent observed field.
4. Combine the diagnostics, check the numerical criteria, and plot an example draw, the ensemble mean and the variance.

Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow using the Docker runtime. There are nine activities, and four can execute simultaneously on the tested profile. The workflow needs no external data after the image is built.

## Measured results

Run `gstools-four-slot-v1` completed all nine activities.

![Directional experimental semivariances and fitted Matérn curves](assets/variogram.png)

The fitted scales along the 30° and 120° directions were **29.81** and **10.93**, giving a ratio of **2.73** versus the model ratio of 2.5. Estimated variance and nugget were **1.445** and **0.183**.

| Held-out prediction method | RMSE | R² |
| --- | ---: | ---: |
| Ordinary kriging | 0.4439 | 0.9425 |
| Universal kriging with linear drift | 0.4431 | 0.9427 |

![One conditional field, ensemble mean, and variance across 32 fields](assets/ensemble.png)

For the **32** conditional realizations, the largest residual at any station was **6.64e-07**. Mean empirical variance was **0.157** within 1.5 units of a station and **0.343** farther than 5 units. The ensemble mean differed from the kriging mean by **0.078 RMSE** over the grid. Reproducing supplied observations exactly is a conditioning property, not an out-of-sample accuracy claim.

Proposed checks not met: none. No second scheduling profile was run.
