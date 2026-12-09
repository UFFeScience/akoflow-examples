# Bayesian-network inference and structure recovery with pgmpy

What changes when you estimate a posterior from samples instead of computing it exactly? Can two structure-learning methods recover the known dependencies from the same synthetic dataset? This workflow tests both questions on a five-variable Student network with a known four-edge graph and known conditional probability tables.

![Known Student network and graphs learned by hill climb and PC](assets/structure.png)

The first activity generates 5,000 observations by forward sampling with seed 42. Three independent branches run inference, fit conditional tables, and learn structure. The join checks the recorded thresholds and a final activity produces the plots.

- **Inference:** Variable elimination and belief propagation are compared with ApproxInference over a seeded resample of 10,000 likelihood-weighted observations.
- **Parameter learning:** Maximum likelihood and BDeu (equivalent sample size 10) fit the known graph. L1 error and KL divergence average over the parent configurations.
- **Structure learning:** BIC hill climb and stable PC with a chi-square test at 0.01 recover connections from the samples. Dashed PC edges have unresolved directions. Skeleton scores and directed reversals are distinguished because observational data do not necessarily identify every arrow.

![Exact and approximate posterior probabilities for both queries](assets/posterior.png)

![Parameter estimation errors for each of the five variables](assets/parameter-error.png)

## Authors and references

Ankur Ankan and Abinash Panda (2015), *pgmpy: Probabilistic Graphical Models using Python*, Proceedings of the Python in Science Conference, [DOI 10.25080/Majora-7b98e3ed-001](https://doi.org/10.25080/Majora-7b98e3ed-001). See also Ankur Ankan and Johannes Textor (2024), *pgmpy: A Python Toolkit for Bayesian Networks*, [Journal of Machine Learning Research 25](https://jmlr.org/papers/v25/23-0487.html). The workflow uses the MIT-licensed [pgmpy v1.1.2 release](https://github.com/pgmpy/pgmpy/tree/v1.1.2). The Student network is a teaching example from Daphne Koller and Nir Friedman, *Probabilistic Graphical Models: Principles and Techniques* (MIT Press, 2009).

This is a method adaptation, not reproduction of a paper figure. The observations are generated from categorical tables and contain no real student records. Workflow-generated figures and synthetic data are available under CC BY 4.0 with attribution to the AkôFlow Community Explorer. Only one execution profile is used.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import the definition with a local Docker runtime. The CPU-only container pins the scientific packages and needs no runtime network access.

## Measured results

3 of 4 scientific checks passed. Maximum posterior error versus exact inference was 0.0171. Learned skeleton F1: BIC hill climb 0.889, PC 1.000. Checks outside target: structure.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| inference | 9.22 | 76.1 | 1 |
| parameters | 6.96 | 40.7 | 1 |
| render | 7.90 | 38.2 | 1 |
| report | 5.84 | 40.5 | 1 |
| stage | 13.54 | 158.6 | 2 |
| structure | 9.93 | 42.0 | 1 |
