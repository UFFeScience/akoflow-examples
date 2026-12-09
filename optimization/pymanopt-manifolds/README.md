# Riemannian optimization with Pymanopt

Can constrained optimizers recover known answers on three different
manifolds? This benchmark compares numerical results with independent
spectral and geometric references.

1. Generate deterministic inputs with seed 42 and compute the reference
   answers: the dominant eigenpair, orthogonal Procrustes solution, and
   geometric mean of commuting positive-definite matrices.
2. Run three branches in parallel. On the sphere, compare trust regions and
   steepest descent for the Rayleigh quotient. On the Stiefel manifold,
   use trust regions with an orthonormality constraint. On the
   positive-definite cone, use conjugate gradient and the affine-invariant
   metric to find the Karcher mean.
3. Aggregate validation and render objective gaps and Riemannian gradient
   norms by gradient evaluation, plus the sphere solvers' iteration counts
   and wall times.

## Authors and references

James Townsend, Niklas Koep, and Sebastian Weichwald (2016),
[Pymanopt: A Python Toolbox for Optimization on Manifolds using Automatic
Differentiation](https://www.jmlr.org/papers/v17/16-177.html),
*Journal of Machine Learning Research*, 17(137), 1–5. The workflow uses
[Pymanopt 2.2.1](https://github.com/pymanopt/pymanopt/tree/2.2.1)
under BSD-3-Clause. Retain its notices when redistributing upstream code.
The workflow uses analytical derivatives and the NumPy backend. All data
are synthetic and generated locally. The closed-form SPD reference
applies only to the commuting matrix ensemble used here.

## Run

Import v1 from the Hub and run on the installed CPU Docker daemon using
`community-docker-4slots`. The three branches each use one worker thread.
One execution supplies the results below. Solver time is descriptive, not
a slot-equivalence or speedup experiment.

## Measured results

Sphere trust regions took 9 iterations, versus 75 for steepest descent. Stiefel orthogonality error was 5.71e-16. The SPD mean relative Frobenius error was 1.98e-09. 13 of 13 numerical checks passed.

![Riemannian gradient norms and objective gaps on the three manifolds](assets/manifolds.png)

Riemannian gradient norms and objective gaps on the three manifolds.

![Trust regions and steepest descent iteration counts and elapsed time](assets/sphere-solvers.png)

Trust regions and steepest descent iteration counts and elapsed time.
