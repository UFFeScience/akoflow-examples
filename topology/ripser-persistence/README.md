# Persistent homology with Ripser.py

Persistent homology tracks which connected components, loops, and cavities
survive as the neighborhood scale grows. This workflow tests those
signatures on noisy manifolds and time-delay embeddings and measures
what changes when the distance filtration is sparsified.

1. Generate seeded point clouds for a circle and a torus, plus
   four-dimensional delay embeddings of a two-tone signal and
   variance-matched white noise.
2. Run four independent branches. Compute circle and torus homology
   through dimension two, compare dimension-one lifetimes for the
   embeddings, and benchmark dense and sparse Rips on a 400-point circle.
3. Compare finite lifetimes, lifetime gaps, stored edges and elapsed
   time. Render the diagrams, delay projections and sparsity trade-off.

Plotted persistence diagrams omit infinite intervals, which are counted
separately in the JSON. The sparse implementation computes a dense
distance matrix during preprocessing. Reported edge reductions therefore
describe the filtration passed to Ripser, not total peak memory. Runtime
includes construction. A single synthetic realization does not establish
a general quasi-periodicity detector or robust Betti-number estimator.

## Authors and references

Christopher Tralie, Nathaniel Saul, and Rann Bar-On (2018),
[Ripser.py: A Lean Persistent Homology Library for Python](https://doi.org/10.21105/joss.00925),
*Journal of Open Source Software*, 3(29), 925. The underlying Ripser
implementation is credited to Ulrich Bauer. The sparse-distance
experiment adapts the greedy insertion-radius and edge-warping procedure
in the [Ripser.py approximation example](https://ripser.scikit-tda.org/en/latest/notebooks/Approximate%20Sparse%20Filtrations.html).
The workflow uses [Ripser.py 0.6.15](https://pypi.org/project/ripser/0.6.15/)
under MIT. Preserve upstream notices if redistributing the library.
All data are generated locally with seed 42.

## Run

Import v1 from the Hub and use the installed CPU Docker environment
`community-docker-4slots`. Four analyses can run in parallel. The
figures and metrics come from one execution without a slot-equivalence replay.

## Measured results

The dominant circle loop lifetime was 1.430. The quasi-periodic-to-noise lifetime ratio was 1.40. At ε=0.10, the sparse filtration used 71.9% fewer edges with 0.0% relative error in the largest finite loop lifetime. 7 of 9 scientific checks passed. Checks outside target: torus_loop_gap, takens_ratio.

![Persistence diagrams for the noisy circle and torus](assets/manifolds.png)

Persistence diagrams for the noisy circle and torus.

![Quasi-periodic and white-noise series, delay embeddings and H1 diagrams](assets/takens.png)

Quasi-periodic and white-noise series, delay embeddings and H1 diagrams.

![Dense versus sparse lifetime, edge count and runtime](assets/sparse.png)

Dense versus sparse lifetime, edge count and runtime.
