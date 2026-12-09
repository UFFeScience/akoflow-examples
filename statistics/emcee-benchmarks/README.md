# Ensemble MCMC benchmarks with emcee

This workflow compares how ensemble Markov chain Monte Carlo moves recover known targets. A noisy straight-line regression tests parameter recovery. A correlated 5D Gaussian tests covariance recovery. An equal-weight 2D mixture tests whether the ensemble samples both modes. All three inputs are synthetic.

![Synthetic regression measurements and the known mean](assets/inputs.png)

The points show the reported measurement errors. The generator also adds scatter proportional to the absolute value of the true mean. The regression branch infers that scatter alongside slope and intercept.

## Authors and references

Daniel Foreman-Mackey, Will M. Farr, Manodeep Sinha, Anne M. Archibald, David W. Hogg, Jeremy S. Sanders, Joe Zuntz, Peter K. G. Williams, Andrew R. J. Nelson, Miguel de Val-Borro, Tobias Erhardt, Ilya Pashchenko, and Oriol Abril Pla (2019), “emcee v3: A Python ensemble sampling toolkit for affine-invariant MCMC,” *Journal of Open Source Software* 4(43), 1864. [DOI 10.21105/joss.01864](https://doi.org/10.21105/joss.01864).

Daniel Foreman-Mackey, David W. Hogg, Dustin Lang, and Jonathan Goodman (2013), “emcee: The MCMC Hammer,” *Publications of the Astronomical Society of the Pacific* 125(925), 306–312. [DOI 10.1086/670067](https://doi.org/10.1086/670067).

This is a method adaptation, not an empirical replication. The recipe pins [emcee 3.1.6](https://pypi.org/project/emcee/3.1.6/) and preserves its [upstream MIT license](https://github.com/dfm/emcee/blob/v3.1.6/LICENSE). There are no third-party data or images. The fixed base seed is `20261209`, offset by target.

## Workflow

1. Generate the synthetic observations and the target manifest.
2. Run five independent sampling activities. Fit the regression with StretchMove. Compare StretchMove and DEMove on the 5D Gaussian (pairwise correlation 0.9), then compare StretchMove against an 80% DEMove and 20% DESnookerMove mixture on the two-mode target.
3. Aggregate posterior errors, acceptance, integrated autocorrelation estimates, occupancy and sign crossings, along with the proposed numerical checks. Each target uses 32 walkers and drops the first 500 steps. Move variants on the same target start at the same coordinates. Mixture ensembles start with half the walkers at each mode, so occupancy alone is not evidence of mixing. A sign crossing counts crossings of the midpoint and is not proof of an independent transition.

Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow with the Docker runtime. The workflow has seven activities and was planned for four slots on the installed daemon. It requires no network access at runtime.

## Measured results

Run `emcee-four-slot-v1` completed all seven activities. The posterior median slope was **-1.041** (truth −0.9594), intercept **4.634** (truth 4.294), and log fractional scatter **-0.927** (truth approximately −0.627). Mean acceptance was **64.6%**.

![Synthetic data with fitted posterior mean functions](assets/linear.png)

Blue lines are selected posterior mean functions, not predictive intervals for new observations.

![Analytic and recovered 5D covariance matrices](assets/gaussian.png)

Both estimates use the same color scale as the analytic matrix. The table reports errors against the known Gaussian.

| Move | Max absolute mean error | Max absolute covariance error | Acceptance |
| --- | ---: | ---: | ---: |
| StretchMove | 0.0095 | 0.0319 | 55.3% |
| DEMove | 0.0069 | 0.0160 | 28.9% |

![Six example walker traces for each bimodal move configuration](assets/mixture.png)

Occupancy and crossings below use all 32 walkers and every post-burn-in step, not just the downsampled subset in the figure.

| Move | Left occupancy | Midpoint sign crossings | Walkers with crossings |
| --- | ---: | ---: | ---: |
| StretchMove | 51.2% | 961 | 32 / 32 |
| DEMove + DESnookerMove | 50.1% | 8207 | 32 / 32 |

Proposed checks not met: none. Finite autocorrelation estimates alone do not establish convergence. No second scheduling profile was run.
