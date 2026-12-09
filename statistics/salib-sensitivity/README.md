# Global sensitivity benchmarks with SALib

This workflow compares Sobol, Morris and eFAST on two analytical response functions. Ishigami has a strong interaction that disappears if only main effects are considered. The six-parameter Sobol G-function provides a second check on parameter ranking and weak inputs.

![Ishigami response as x1 and x3 vary with x2 fixed](assets/inputs.png)

This slice is a visualization of the deterministic test function, not the sampling grid. The estimators use the full parameter space. No observational data or third-party images are used.

## Authors and references

Jon Herman and Will Usher (2017), “SALib: An open-source Python library for Sensitivity Analysis,” *Journal of Open Source Software* 2(9), 97. [DOI 10.21105/joss.00097](https://doi.org/10.21105/joss.00097).

Takuya Iwanaga, William Usher, and Jonathan Herman (2022), “Toward SALib 2.0: Advancing the accessibility and interpretability of global sensitivity analyses,” *Socio-Environmental Systems Modelling* 4, 18155. [DOI 10.18174/sesmo.18155](https://doi.org/10.18174/sesmo.18155). The workflow pins [SALib 1.6.0](https://pypi.org/project/SALib/1.6.0/) under its [upstream MIT license](https://github.com/SALib/SALib/blob/v1.6.0/LICENSE.md).

## Workflow

1. Store the function bounds and analytical variance-based indices.
2. Run three independent activities on both test functions. Use a scrambled Sobol design with 4,096 base points and second-order estimates, Morris with 200 trajectories at four levels, and eFAST with 2,048 evaluations per parameter.
3. Compare indices and rankings, record numerical criteria, and render the results.

Sobol and eFAST estimate fractions of variance. Morris estimates elementary effects in the model’s output units and is used here for ranking, not a matching fraction. A large Morris dispersion can indicate nonlinear effects, interactions, or both. The bootstrap bars are the estimators’ nominal 95% intervals, not uncertainty in the analytical reference.

Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow with the Docker runtime. The five activities run offline once the image is built.

## Measured results

Run `salib-four-slot-v1` completed all five activities.

![Sobol and eFAST estimates of Ishigami first and total effects](assets/ishigami.png)

| Method | Maximum absolute first-order error | Maximum absolute total-order error | Ishigami evaluations |
| --- | ---: | ---: | ---: |
| Sobol | 0.0015 | 0.0015 | 32,768 |
| eFAST | 0.0063 | 0.0206 | 6,144 |

![Estimated Ishigami pairwise Sobol interactions](assets/interactions.png)

The estimated x₁–x₃ interaction was **0.2409**, versus the analytical **0.2437**. The color shows a pair’s variance contribution under the independent input design.

![Morris screening plane for the six-parameter G-function](assets/morris.png)

Morris μ* rank correlation against the analytical total effects was **0.500** for Ishigami and **0.986** for the G-function.

Proposed checks not met: morris_ishigami. No second scheduling profile was run.
