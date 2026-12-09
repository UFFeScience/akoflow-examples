# Approximating Pareto fronts with pymoo

A multiobjective problem rarely has one best answer. This CPU benchmark
measures how closely evolutionary solvers recover the set of trade-offs
when the shape of that set is already known.

1. Record the seed, software version, generation limits and hypervolume
   reference points.
2. Run four independent branches. NSGA-II approximates the continuous
   ZDT1 front and the five disconnected ZDT3 segments. NSGA-III uses
   91 Das–Dennis directions on the three-objective DTLZ2 sphere. A
   constraint-aware NSGA-II run checks feasibility and hypervolume on BNH.
3. Compare final fronts with analytical references, save metrics by
   generation, and render the recovered and reference fronts together.

Inverted generational distance measures how far the reference points are
from the closest recovered solutions. Hypervolume measures the objective
space dominated by the returned solutions and bounded by a fixed reference
point. Compare hypervolume only within a problem. The BNH curve uses an
absolute hypervolume reference of (150, 70), not normalized coordinates.

## Authors and reference

Julian Blank and Kalyanmoy Deb (2020),
[pymoo: Multi-Objective Optimization in Python](https://doi.org/10.1109/ACCESS.2020.2990567),
*IEEE Access*, 8, 89497–89509. The benchmark uses
[pymoo 0.6.2](https://pypi.org/project/pymoo/0.6.2/) under Apache-2.0 and
its built-in analytical problem definitions. Preserve the upstream notices
when redistributing the package. There is no external dataset. This is a
fixed-seed demonstration, not a comparison across independent seeds.

## Run

Import v1 from the Hub and choose the installed Docker environment with
`community-docker-4slots`. Four independent searches can overlap with
one worker thread each. The plots and metrics come from one execution.
No separate slot-equivalence or speedup run is claimed.

## Measured results

ZDT1 IGD was 0.005143, and ZDT3 IGD was 0.005599. ZDT3 recovered points in 5 of five front segments. DTLZ2 radial error was 0.0003534. BNH had 99 distinct returned objectives and maximum constraint violation 0. 9 of 9 scientific checks passed.

![Recovered ZDT1 and ZDT3 fronts against their analytical reference points](assets/zdt.png)

Recovered ZDT1 and ZDT3 fronts against their analytical reference points.

![The three-dimensional DTLZ2 front on the positive unit sphere](assets/dtlz2.png)

The three-dimensional DTLZ2 front on the positive unit sphere.

![BNH feasible Pareto front and hypervolume over generations](assets/bnh.png)

BNH feasible Pareto front and hypervolume over generations.
