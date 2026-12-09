# Offline change-point detection with ruptures

This benchmark compares algorithms that detect changes in a three-channel time series. Dynamic programming and PELT search the same candidate grid using different formulations. Greedy methods are compared across noise levels, and a stationary control tests spurious detections.

![Three noisy synthetic channels and their known segment means](assets/inputs.png)

The signals contain 1,000 samples with boundaries at 200, 450, 700 and 850. The series endpoint, 1,000, is excluded from detection counts. All three noise levels share one seeded noise realization scaled by its standard deviation (0.2, 0.5, 1.0). A different seed generates the unit-noise stationary control. No observational data are used.

## Authors and reference

Charles Truong, Laurent Oudre, and Nicolas Vayatis (2020), “Selective review of offline change point detection methods,” *Signal Processing* 167, 107299. [DOI 10.1016/j.sigpro.2019.107299](https://doi.org/10.1016/j.sigpro.2019.107299). This adaptation uses [ruptures 1.1.10](https://pypi.org/project/ruptures/1.1.10/) under its [upstream BSD-2-Clause license](https://github.com/deepcharles/ruptures/blob/v1.1.10/LICENSE).

## Workflow

1. Generate synthetic signals with known changes and the stationary control.
2. Run five independent branches. Three compare Dynp and PELT for L2, L1 and RBF costs. Dynp is given the number of changes, while PELT picks a number using a penalty. The approximate branch compares Binseg, BottomUp and Window at each noise level, all given the expected number. The penalty branch sweeps PELT on the middle-noise signal and the stationary control.
3. Aggregate breakpoint counts, Hausdorff distance, Rand index and F1, and plot representative results. All searches use a 20-sample minimum segment and candidate stride of five. F1 uses the library’s ten-sample matching margin. Hausdorff distance is undefined for a prediction with no interior breakpoints.

The purpose is to contrast methods, not to estimate false-positive rates from a single control series. Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow with the Docker runtime. The seven activities require no network access after the image is built.

## Measured results

Run `ruptures-four-slot-v1` completed all seven activities.

![True change points and Dynp/PELT estimates for each cost function](assets/exact.png)

The vertical lines mark changes; identical positions can overlap. Only the first channel is shown, but estimation used all three.

| Cost | Method | Interior changes | Hausdorff distance (samples) | Rand index | F1 |
| --- | --- | ---: | ---: | ---: | ---: |
| l2 | Dynp | 4 | 0.0 | 1.000 | 1.000 |
| l2 | Pelt | 4 | 0.0 | 1.000 | 1.000 |
| l1 | Dynp | 4 | 0.0 | 1.000 | 1.000 |
| l1 | Pelt | 4 | 0.0 | 1.000 | 1.000 |
| rbf | Dynp | 4 | 0.0 | 1.000 | 1.000 |
| rbf | Pelt | 4 | 0.0 | 1.000 | 1.000 |

![Localization and segmentation metrics for three approximate methods](assets/noise.png)

Across the approximate methods, mean Hausdorff distance was **5.0** samples at noise standard deviation 0.2 and **5.0** samples at 1.0.

![PELT detections versus penalty for changing and stationary signals](assets/penalty.png)

At a penalty of 30, PELT L2 identified **4** interior changes in the changing signal and **0** in the stationary control.

Proposed checks not met: greedy_low_noise. No second scheduling profile was run.
