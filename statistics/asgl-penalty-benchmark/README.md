# Grouped regression and penalty paths with ASGL

How do individual and group penalties trade prediction error for sparsity? This workflow compares Lasso, group Lasso, sparse group Lasso, and adaptive sparse group Lasso across linear, quantile, and logistic regression, then checks the behavior of the penalties on synthetic independent noise.

## Author / reference

Alvaro Mendez-Civieta, M. Carmen Aguilera-Morillo, and Rosa E. Lillo (2026), “asgl: A Python Package for Penalized Quantile, Linear, and Logistic Regression,” *Journal of Statistical Software* 117(3), [doi:10.18637/jss.v117.i03](https://www.jstatsoft.org/article/view/v117i03). This workflow uses [asgl 2.2.0](https://pypi.org/project/asgl/2.2.0/) and the [pinned upstream fixture and test revision](https://github.com/alvaromc317/asgl/tree/7ee3284bc1a3816f29e4c6c8da1e9e2fa354d90e). The original source and fixtures retain the upstream GPL-3.0 license. Generated summaries and synthetic noise are CC0-1.0. Figures are CC BY 4.0.

## Workflow

1. Load the upstream continuous and binary fixtures and generate 200 observations of independent noise over 40 features in eight groups.
2. Run three independent branches. Compare five-fold held-out errors, fit 60 quantile/penalty/strength combinations, and run a high-penalty noise control and the selected upstream tests.
3. Check sparsity and loss against Lasso, inspect the median coefficient path and quantile crossing, and render the input and comparison figures.

The fixtures are small test datasets, not evidence of practical generalization across populations. The quantile crossing estimate is calculated on a fixed held-out split. The canonical loss comparison uses the fixed penalty strength of 0.1, without hyperparameter selection. Tests report their actual exit status and any failures. One successful workflow execution is reported, not a hash or slot-profile comparison.

## Input and results

![Continuous fixture predictor matrix and response](assets/input.png)

![Held-out loss versus number of active features](assets/canonical.png)

![Regularization paths and crossing on the held-out split](assets/sweep.png)

## Reproduce

Generate the definition with `python3 scripts/create_workflow.py` and import into AkôFlow. The Docker image pins the upstream fixture revision and runs activities with one numerical thread.

## Measured results

All six AkôFlow activities completed. 4 of 6 benchmark checks passed. ASGL linear held-out MSE was 114 vs. 113 for Lasso. The smallest zero-coefficient fraction in the pure-noise control was 100%. Upstream tests recorded 38 tests, 1 failures, 0 errors and 0 skips. Criteria not met: asgl_sparse, upstream_tests.

[Validation details](results/validation.json) · [Sweep results](results/sweep.csv)
