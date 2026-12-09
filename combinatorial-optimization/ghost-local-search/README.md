# GHOST local search under CPU time budgets

This example uses GHOST's C++20 `ModelBuilder` and `Solver` to find an N-Queens placement, optimize a binary knapsack, and attempt a provably impossible assignment. Each returned candidate is checked by an independent Python verifier, rather than trusting the solver's reported cost alone.

![Weight and profit of all twenty items in the input](assets/items.png)

## Workflow

1. Generate a fixed 20-item knapsack, compute its exact optimum by dynamic programming, and record the problem instances and solver seeds.
2. Run three independent activities. The baseline solves 16 queens and optimizes the knapsack at 200 ms each. The sweep solves 12, 20 and 32 queens at 50, 200 and 500 ms, each with five seeds. The null tries to place five pigeons in four holes under an AllDifferent constraint.
3. Validate and render the results. The Python verifier checks queen coordinates pairwise, recomputes binary knapsack weight and profit, and enumerates all 1,024 pigeonhole assignments to establish a minimum of one violating pair.

The queen model puts one variable in each row. Permutation search enforces one queen per column and explicit diagonal constraints enforce non-attack. For knapsack, the solver searches over binary choices with a weight constraint and profit objective. A timeout is not a proof of infeasibility. Only the separate exhaustive pigeonhole verifier proves the control has no solution.

The workflow uses one measured Docker execution with single-threaded solver calls and independent AkôFlow branches. Wall-clock budgets can change the solver trajectory under different load, even with fixed seeds. No byte-identical repeat or cross-profile speedup is claimed.

## Results

All six AkôFlow activities completed. 5 of 5 scientific checks passed. The independent 16-queens verifier counted 0 conflicts. GHOST obtained knapsack profit 481 against an exact optimum of 481 and weight 92 under capacity 94. At 500 ms the verified feasible counts for boards of 12, 20 and 32 were 5/5, 5/5 and 5/5. The separate exhaustive control found a lower bound of 1 conflict.

![Sixteen-queens candidate and independently checked conflicts](assets/queens.png)

![Feasible fraction and median solver wall time by size and budget](assets/sweep.png)

![Exact knapsack optimum versus the GHOST witness](assets/knapsack.png)

[Input specifications](results/instances.json) · [Validation](results/validation.json) · [Baseline witnesses](results/baseline.json) · [Sweep metrics](results/sweep.csv) · [Sweep witnesses](results/sweep-solutions.json) · [Unsatisfiable control](results/null.json)

Run `python3 scripts/create_workflow.py > workflow.json` and import the workflow definition, or import the published version from AkôFlow Hub. The scientific activities require no network access after the Docker image is prepared.

## Author and reference

Florian Richoux (Artificial Intelligence Research Center, AIST), “GHOST: A C++ framework to model and solve combinatorial optimization problems,” *Journal of Open Source Software* 11(128), 11351 (2026), [doi:10.21105/joss.11351](https://doi.org/10.21105/joss.11351). The pinned GHOST source and linked example are under GPL-3.0-or-later. The synthetic instance specifications and output tables are CC0-1.0 and generated figures are CC BY 4.0. The benchmark was developed for Community Explorer and is not an upstream result from the paper.

[Pinned GHOST source](https://github.com/richoux/GHOST/tree/fecc77a1e7496103b5f5cbd024bcba4e3f1994c1) · [GHOST license](source/GHOST-LICENSE)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 2.84 | 38.1 | 1 |
| sweep | 4.75 | 31.3 | 1 |
| null | 4.35 | 39.8 | 1 |
| baseline | 4.19 | 39.4 | 1 |
| report | 2.39 | 40.6 | 1 |
| render | 3.30 | 41.5 | 1 |
