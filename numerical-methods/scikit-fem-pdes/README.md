# Poisson, eigenmodes, and elasticity with scikit-fem

This workflow verifies finite-element solutions against three independent
analytical references. It compares mesh convergence, the spectrum of a
square membrane, and the tip deflection of a clamped beam.

1. Define the meshes, boundary conditions, and reference values.
2. Run six numerical branches. Four compare linear and quadratic triangles
   at successive refinements for a manufactured Poisson solution. One
   solves the generalized stiffness–mass eigenproblem for the first six
   Dirichlet modes. One solves plane-stress elasticity with quadratic
   quadrilaterals and a uniform tip traction.
3. Check errors and invariants, then render the convergence plot, modes,
   and deformed beam.

The horizontal axis of the convergence plot is grid-axis spacing, not the
triangle diameter. Repeated eigenvalues define a subspace, so the plotted
individual modes in a degenerate pair are not unique. The beam uses a
unit out-of-plane thickness. Its comparison is with Timoshenko beam
theory, an approximation to plane-stress elasticity near the clamp.
Displacements are exaggerated fivefold in the stress figure.

## Authors and reference

Tom Gustafsson and G. D. McBain (2020),
[scikit-fem: A Python package for finite element assembly](https://doi.org/10.21105/joss.02369),
*Journal of Open Source Software*, 5(52), 2369.
This benchmark uses [scikit-fem 12.0.2](https://pypi.org/project/scikit-fem/12.0.2/)
under BSD-3-Clause. Preserve upstream notices when redistributing the
package. All geometry and loads are generated locally and no external
dataset is required.

## Run

Import v1 from the Hub and use the installed CPU Docker environment
`community-docker-4slots`. The independent numerical activities are
scheduled up to four at a time. The evidence comes from one execution
and does not include a slot-equivalence replay.

## Measured results

Poisson convergence slopes were 1.989 for P1 and 2.998 for P2. The largest relative eigenvalue error was 0.002%. Cantilever tip deflection differed from Timoshenko theory by 0.19%. 11 of 11 scientific checks passed.

![Poisson convergence against second- and third-order reference slopes](assets/poisson.png)

Poisson convergence against second- and third-order reference slopes.

![First six Dirichlet eigenmodes with numerical and exact eigenvalues](assets/eigen.png)

First six Dirichlet eigenmodes with numerical and exact eigenvalues.

![Cantilever von Mises stress and centerline deflection](assets/elastic.png)

Cantilever von Mises stress and centerline deflection.
