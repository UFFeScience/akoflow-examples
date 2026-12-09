# Evolutionary computation with DEAP

This workflow compares evolutionary methods on problems whose targets
are known. The continuous tasks minimize Sphere and Rastrigin. The
multiobjective task approximates a Pareto front. The symbolic task
evolves an expression for a quartic from sampled values.

1. Record the fixed seed, populations, dimensions, and generation budgets.
2. Run four independent tasks. On Sphere and Rastrigin, compare a
   covariance-adapting strategy (CMA-ES) and a real-coded GA with the
   same objective-call budget. Use NSGA-II for the two-objective ZDT1
   problem, and height-limited tree-based genetic programming for
   symbolic regression.
3. Validate final objectives and front coverage, measure in-sample
   prediction error, and render convergence, Pareto and residual plots.

CMA-ES uses an unconstrained search and a fixed starting centroid.
The GA initializes uniformly and applies bounded variation. The
comparison is illustrative and not an optimizer ranking across random
seeds or identical initial populations. A small error on the GP training
grid does not prove algebraic equivalence or generalization outside it.

## Authors and reference

Félix-Antoine Fortin, François-Michel De Rainville, Marc-André Gardner,
Marc Parizeau, and Christian Gagné (2012),
[DEAP: Evolutionary Algorithms Made Easy](https://jmlr.org/papers/v13/fortin12a.html),
*Journal of Machine Learning Research*, 13, 2171–2175. This example uses
[DEAP 1.4.4](https://pypi.org/project/deap/1.4.4/) under LGPL-3.0.
Preserve upstream notices when redistributing the package. The problems
are analytical and no external data are used.

## Run

Import v1 from the Hub and select the installed CPU Docker profile
`community-docker-4slots`. Four tasks can run in parallel. The evidence
comes from one execution without a slot-equivalence replay.

## Measured results

CMA-ES reached 1.48e-18 on Sphere versus 0.000125 for the GA. The ZDT1 front had IGD 0.0065. The evolved expression had height 10 and training RMSE 0.0000. 7 of 7 scientific checks passed.

![Best-so-far objectives on Sphere and Rastrigin under equal evaluation budgets](assets/convergence.png)

Best-so-far objectives on Sphere and Rastrigin under equal evaluation budgets.

![Evolved and analytical ZDT1 Pareto fronts](assets/pareto.png)

Evolved and analytical ZDT1 Pareto fronts.

![Evolved predictions and residuals on the quartic training grid](assets/symbolic.png)

Evolved predictions and residuals on the quartic training grid.
