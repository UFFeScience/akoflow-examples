# Algebraic multigrid on sparse elliptic systems

Does a multigrid preconditioner still help when a mesh gets finer, when
diffusion has a preferred direction, or when a solid has coupled
displacement components? This CPU workflow examines those questions
with reproducible sparse systems from the PyAMG matrix gallery.

1. Record the solver tolerances, grid sizes and random seed.
2. In separate activities, solve three Poisson grid sizes with and without
   smoothed aggregation, rotated diffusion with Ruge–Stüben and
   evolution-strength aggregation, and linear elasticity with rigid-body
   near-nullspace modes versus a scalar constant candidate.
3. Compare true residuals, iterations and hierarchy complexity, then
   render convergence curves and the displacement magnitude.

Each comparison on a given matrix uses the same synthetic right-hand side
and zero initial guess. Complexity is the sum of the hierarchy's operator
nonzeros divided by the fine operator's nonzeros. The unpreconditioned CG
budget is capped at 500 iterations, so its count at the cap is not a
convergence count. Iteration reductions are not wall-clock speedups.

## Authors and reference

Nathan Bell, Luke N. Olson, and Jacob Schroder (2022),
[PyAMG: Algebraic Multigrid Solvers in Python](https://doi.org/10.21105/joss.04142),
*Journal of Open Source Software*, 7(72), 4142. The
[2023 update](https://doi.org/10.21105/joss.05495) also credits Ben Southworth.
The workflow uses [PyAMG 5.4.1](https://pypi.org/project/pyamg/5.4.1/) under
the MIT license. Preserve upstream notices if redistributing the package.
No external data are required. The experiments are compact adaptations
using synthetic loads, not reported performance on a production mesh.

## Run

Import v1 from the Hub and select the installed Docker environment with
`community-docker-4slots`. The three Poisson grids are separate activities,
so up to four of the five independent numerical branches can run at once.
All results are from one execution, without a separate slot-equivalence test.

## Measured results

At 256×256, SA-CG used 11 iterations, compared with 500 for unpreconditioned CG (solver status code 500). For elasticity, rigid modes used 11 iterations versus 62 for the constant candidate. 8 of 9 scientific checks passed. Checks outside target: Evolution-SA-CG.

![True residual and grid scaling for the two Poisson solvers](assets/poisson.png)

True residual and grid scaling for the two Poisson solvers.

![Rotated diffusion convergence and operator complexity](assets/diffusion.png)

Rotated diffusion convergence and operator complexity.

![Near-nullspace comparison and computed displacement magnitude](assets/elasticity.png)

Near-nullspace comparison and computed displacement magnitude.
