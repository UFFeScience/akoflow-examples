# Equality-constrained nonlinear optimization checks with DCISolver.jl

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1353-dcisolver-equality-nlp-null?version=1) · `akoflow://hub/publications/0f30d849-97f4-4760-9c78-d3005ca3b15e/versions/1`

## 1. Overview

DCISolver.jl solves smooth optimization problems of the form "minimize f(x) subject to c(x) = 0" with a dynamic control of infeasibility (DCI): it alternates a normal step that reduces the constraint violation ‖c(x)‖ and a tangential step that reduces the objective, with a trust region. A solver is trusted when, at its reported answer, the constraints hold (small ‖c‖∞), the Lagrangian gradient vanishes (small ‖∇L‖∞, the first-order or KKT condition) and the objective matches the known optimum.

This workflow checks those three quantities on **synthetic** benchmark problems whose optima are known in closed form: HS6, HS7, HS28 and HS48 from the Hock–Schittkowski collection, Rosenbrock's function restricted to the circle x1² + x2² = 2, a diagonal quadratic on the hyperplane Σx = 1 and a linear objective on the unit sphere for n = 10, 50 and 100. It also sweeps the tolerance from 1e-3 to 1e-9, and runs two controls: an infeasible pair of constraints (x1² + x2² = 1 and = 4) and an unconstrained quadratic (no constraints, m = 0). The residuals are **recomputed independently** from the returned point, not copied from the solver.

**Main findings.**
- Two of the four measured criteria are met: on the infeasible system DCISolver reports `infeasible` with ‖c‖∞ = 1.5, and the unconstrained quadratic is solved to 7e-17.
- The baseline criterion is **not met**, for two reasons:
  - On Rosenbrock-on-circle, the solver converges to the other first-order point, x ≈ (−1, 1), with f ≈ 3.996 instead of the global minimum f* = 0. That point is a genuine KKT point: ‖∇L‖∞ = 3e-8.
  - On HS7, the dual residual is 1.46e-6, just above 1e-6.
- The tolerance-sweep criterion is also **not met**:
  - HS48 ends at ‖∇L‖∞ = 2.1e-8 when 1e-9 is requested, above 10 × atol.
  - The remaining failures of the "strictly lower at 1e-9" rule are problems already solved to round-off (≤ 1e-12) at every tolerance.
- Two side findings:
  - From the start point (0, 0) on the infeasible system, the solver stops with an exception (NaN in the trust-region step) instead of a status.
  - The multipliers it returns do not satisfy ∇f ± Jᵀy ≈ 0 on most problems, so ‖∇L‖ is measured with least-squares multipliers.

## 2. Provenance and credits

Software: [JuliaSmoothOptimizers/DCISolver.jl](https://github.com/JuliaSmoothOptimizers/DCISolver.jl), version 0.5.2, by Tangi Migot, Dominique Orban and Abel Soares Siqueira. It implements the method of R. H. Bielschowsky and F. A. M. Gomes, "Dynamic Control of Infeasibility in Equality Constrained Optimization", *SIAM Journal on Optimization* 19(3), 1299–1325 (2008), [doi:10.1137/070679557](https://doi.org/10.1137/070679557). Software paper: T. Migot, D. Orban and A. S. Siqueira, *Journal of Open Source Software* 7(70), 3991 (2022), [doi:10.21105/joss.03991](https://doi.org/10.21105/joss.03991). This is a **method adaptation** on synthetic problems, not a reproduction of a figure of the papers. The HS problems follow W. Hock and K. Schittkowski, *Test Examples for Nonlinear Programming Codes* (Springer, 1981).

Licenses and terms: DCISolver.jl, ADNLPModels.jl (0.8.15), NLPModels.jl (0.21.12) and SolverCore.jl (0.3.11) are MPL-2.0. The image is the digest-pinned official `julia:1.11`, with Debian bookworm Python and Matplotlib used only for the figures. The resolved Julia dependency versions are recorded in the image (`/opt/julia-manifest.toml`). The problems are defined in code here and carry no third-party data terms.

Issue: [UFFeScience/akoflow-community-explorer#1353](https://github.com/UFFeScience/akoflow-community-explorer/issues/1353).

## 3. Workflow

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes the benchmark catalog (problem sizes, start points, closed-form optima; seed 42 for the random instances). |
| `baseline` | `generate` | Solves every problem at atol = rtol = ctol = 1e-6. It also repeats each solve with only atol/rtol set (the default `ctol` of 1e-5) for comparison. |
| `sweep` | `generate` | Solves every problem at tolerances 1e-3, 1e-5, 1e-7 and 1e-9. Each solve is repeated 5 times for timing. |
| `controls` | `generate` | Solves the infeasible pair of circles from 5 start points and the unconstrained quadratic for n = 2, 10, 50 and 100. |
| `aggregate` | the three branches | Evaluates the pre-declared criteria and writes the validation report. |
| `render` | all upstream results | Draws the figures (Python) and re-emits every result file in one archive, because intermediate workspaces are released after use. |

Implementation notes:
- `baseline`, `sweep` and `controls` are independent branches.
- Each activity uses 1 CPU, a 960 MiB memory limit and one thread, with no network or credentials at run time.
- Each Julia activity first solves two small problems, so that compilation time (20–40 s per process) does not end up in the measured solves.
- DCISolver has a feasibility tolerance `ctol` that is separate from `atol`/`rtol` and defaults to 1e-5. The workflow passes `ctol` equal to the requested tolerance.
- ‖∇L‖∞ is computed as ‖∇f + Jᵀy‖∞ with the least-squares multipliers y = −(Jᵀ)⁺∇f. This is the part of the gradient that no choice of multipliers can cancel. The residual with the solver's own multipliers is also reported.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/0f30d849-97f4-4760-9c78-d3005ca3b15e/versions/1`. The image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)). Package installation and the two precompilation layers take several minutes (the build time was not measured separately); it is not counted in the makespan below. If a first attempt stops on a build deadline or queue lease, run again: completed layers are cached.

To run it from a checkout:
- With the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight. Set `AKOFLOW_SUBMIT=1` to submit.
- Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml).
- Build registration: [`evidence/build-registration.json`](evidence/build-registration.json).
- Prerequisites: Docker, about 1 GiB of free memory and about 4 GiB of free disk.

## 5. Inputs and outputs

Inputs: none to download. Every problem is defined in [`source/study.jl`](source/study.jl); the catalog is [`results/benchmarks.csv`](results/benchmarks.csv), with the settings in [`results/benchmarks.json`](results/benchmarks.json).

Outputs, all in [`results/`](results/):
- [`baseline_metrics.csv`](results/baseline_metrics.csv), [`sweep_metrics.csv`](results/sweep_metrics.csv) and [`control_metrics.csv`](results/control_metrics.csv): status, ‖c‖∞, ‖∇L‖∞, objective and solution errors, iterations, evaluations and time for each solve.
- [`summary_metrics.csv`](results/summary_metrics.csv) and [`validation_report.json`](results/validation_report.json): the criteria.

`outputs/results-bundle.tar.gz` is the archive produced by the run. The figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

**Execution:**
- The installed AkôFlow daemon ran `community-dcisolver-one-slot-r2`: 6 of 6 activities completed, makespan 658.8 s.
- An earlier attempt, `community-dcisolver-one-slot-r1` (recipe v1), failed during image preparation, before any activity ran, when the queue lease expired during Julia precompilation. The recipe was then split into cached layers. That attempt is not published.
- **Only one slot was measured.** Runs with 2 or more slots were not made, so criterion 5 (1-slot vs 2-slot agreement within 1e-10) was **not evaluated**.

**Scientific criteria** ([`results/summary_metrics.csv`](results/summary_metrics.csv)):

| Criterion (from the issue) | Observed | Result |
| --- | --- | --- |
| 1. At 1e-6, every problem: `first_order`, ‖c‖∞, ‖∇L‖∞ and \|f − f*\| ≤ 1e-6 | All `first_order`. Worst ‖c‖∞ 7.6e-8. Worst ‖∇L‖∞ 1.46e-6 (HS7). Worst \|f − f*\| 3.996 (Rosenbrock on circle, at the other KKT point). | **not met** |
| 2. Sweep 1e-3 → 1e-9: residual ≤ 10 × atol at each level and strictly lower at 1e-9 than at 1e-3 | 10 failing problem/residual pairs, broken down below. | **not met** |
| 3. Infeasible circles: not `first_order` and ‖c‖∞ ≥ 0.5 | `infeasible`, ‖c‖∞ = 1.5 from (1, 0.5). | met |
| 4. Unconstrained quadratic (n = 10): `first_order`, ‖x − x*‖∞ ≤ 1e-8 | `first_order`, 6.9e-17 | met |
| 5. 1 slot vs 2 slots within 1e-10 | not measured | **not evaluated** |

The 10 failing pairs in criterion 2:
- HS48 ‖∇L‖∞ is 2.1e-8 at 1e-9, above 10 × atol.
- HS7 ‖c‖∞ rises by 4e-13 between 1e-5 and 1e-7.
- The other 8 pairs are quadratic and sphere problems whose residual is ≤ 1e-12 at every tolerance, so "strictly lower" cannot hold. They are flagged `all_at_roundoff` in the report.

Other observations:
- **Rosenbrock on the circle.** From (−1.2, 1), DCISolver reaches x ≈ (−0.999, 1.000) with ‖c‖∞ = 1e-9 and ‖∇L‖∞ = 3e-8. That is a valid first-order point with f ≈ 3.996, not the global minimum (1, 1). The status `first_order` is correct; the criterion "\|f − f*\| ≤ 1e-6" assumes a global solution, which a local method does not promise.
- **Default `ctol`.** With only atol = rtol = 1e-6 set (`ctol` left at 1e-5), the results here are the same, because every problem already satisfied the constraints far below 1e-5.
- **Infeasible system.** From 4 of 5 start points, DCISolver stops at a point with x1² + x2² = 2.5, the least-squares compromise between radius² 1 and 4, and reports `infeasible` with ‖c‖∞ = 1.5. From (0, 0), where the constraint Jacobian is zero, it raises "outside of the trust region: ‖x‖² = NaN" instead of returning a status.
- **Unconstrained quadratic.** It is solved in 1 iteration for n = 2 to 100, with errors ≤ 7e-17.
- **Returned multipliers.** On 7 of 11 baseline problems the multipliers returned by DCISolver leave a Lagrangian residual of 0.27 to 3.3, and on 2 more (HS28, the n = 10 quadratic) the returned vector is all zeros, while the least-squares multipliers give ≤ 1.5e-6. The solver's own `dual_feas` agrees with the least-squares value, so the returned vector seems not to be the one used internally. The cause was not investigated.
- **Repeatability.** A run of the same code in a scratch container before the daemon run gave the same statuses, iterations and objective and solution errors. Residuals differed only at round-off (≤ 4e-16 relative change, plus one evaluation count differing by 1 on an infeasible start). The returned-multiplier column differed on 2 problems.

**Resources** ([`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv)):
- The four Julia activities took 109 to 167 s each at about 0.9 to 1.0 CPU core, with observed memory of 503 to 631 MiB. Most of that time is package loading and compilation; the solves themselves take milliseconds to seconds.
- `aggregate` and `render` took about 10 to 12 s with 1 to 2 samples, so their CPU seconds read 0 (too short to estimate).
- Memory values are samples, not true peaks.

**Limitations:**
- One run only, with no 2-slot or larger run.
- Synthetic problems only, with n ≤ 100.
- One start point per problem, except the infeasible control.
- The causes of the multiplier mismatch and of the (0, 0) exception were not investigated.

## 7. Images and walkthrough

![Baseline residuals](assets/baseline_residuals.png)

‖c‖∞, ‖∇L‖∞ and \|f − f*\| at 1e-6 for each problem, against the 1e-6 limit (dashed). The Rosenbrock-on-circle objective error and the HS7 dual residual are the bars above the line. Synthetic problems.

![Tolerance sweep](assets/tolerance_sweep.png)

Residuals against the requested tolerance, with 10 × atol as a dashed line. Flat lines near 1e-16 are problems already solved to round-off.

![Dimension sweep](assets/dimension_sweep.png)

Iterations and function/constraint/derivative evaluations at tolerance 1e-7 for n = 10, 50 and 100. The iteration count stays at 2 to 4.

![Controls](assets/controls.png)

Left: the constraint violation reported on the infeasible pair from each start point. The red bar is the (0, 0) start, which ended in an exception, plotted at its start-point violation. Right: the solution error of the unconstrained quadratic, against the 1e-8 limit.

The DAG and timeline at the top come from the measured run. No figure is illustrative.
