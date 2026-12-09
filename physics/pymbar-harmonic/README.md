# Harmonic free-energy benchmark with PyMBAR

How well can several equilibrium ensembles recover a known free-energy difference? This benchmark compares multistate Bennett acceptance ratio (MBAR), adjacent-pair BAR, and forward-only exponential averaging (EXP) on samples drawn from six harmonic states.

![Sampled position distributions for the six harmonic states](assets/inputs.png)

Each distribution contains 2,000 independent synthetic samples drawn with seed 2026. Each potential is quadratic, with separate center and stiffness. The exact reduced free energy relative to state zero is one half of the logarithm of the stiffness ratio. No molecular or experimental datasets are used.

## Authors and reference

Michael R. Shirts and John D. Chodera (2008), “Statistically optimal analysis of samples from multiple equilibrium states,” *The Journal of Chemical Physics* 129(12), 124105. [DOI 10.1063/1.2978177](https://doi.org/10.1063/1.2978177). This is a method adaptation using [PyMBAR 4.0.3](https://pypi.org/project/pymbar/4.0.3/) under its [upstream MIT license](https://github.com/choderalab/pymbar/blob/4.0.3/LICENSE).

## Workflow

1. Generate the six position ensembles, evaluate every sample in each state's potential, and save the analytical reference.
2. Run three independent activities. Calculate MBAR free energy, uncertainties and overlap. Compare MBAR, two-sided BAR and forward EXP on adjacent states. Compute position moments and a histogram potential of mean force (PMF) using normalized state-zero MBAR weights.
3. Aggregate numerical checks and outputs. A single seeded sample does not establish estimator optimality. The raw histogram minimum is also affected by bin width and finite sampling.

Generate the portable definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow using the Docker runtime. Once the image is built, the five activities need no network access.

## Measured results

Run `pymbar-four-slot-v1` completed all five activities.

![MBAR relative free energies with error bars and the state overlap matrix](assets/free.png)

The largest relative free-energy error was **0.01154**, and the largest standardized residual was **1.17**. Overlap row sums differed from one by at most **1.11e-15**. The smallest adjacent overlap was **0.1879**.

![Adjacent-pair errors for MBAR, BAR and forward EXP](assets/estimators.png)

The RMSE across the five adjacent state pairs was **0.005501** for MBAR, **0.007142** for BAR and **0.01207** for forward EXP. These errors are for this single seeded experiment.

![Reweighted state-zero potential of mean force compared with the exact quadratic](assets/pmf.png)

The maximum errors in position mean and second moment were **0.02108** and **0.03943**, respectively. The minimum of the binned PMF was at **x = -0.1875**, compared with the analytical value of zero.

Proposed numerical checks not met: none. No second scheduling profile was run.
