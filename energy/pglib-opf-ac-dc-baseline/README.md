# PGLib-OPF IEEE 14- and 30-bus AC and DC optimal power flow baseline audit

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-77-pglib-opf-ac-dc-baseline?version=1) · `akoflow://hub/publications/2ebbd256-06a8-42b2-81ea-2cd229e1df59/versions/1`

## 1. Overview

Optimal power flow (OPF) asks how much each generator should produce, at the lowest cost, so that demand is met without breaking voltage, generation or line limits. The exact AC formulation is non-convex; the DC formulation is a linear approximation, so its cost is lower and its difference from the AC cost is a modelling gap, not a certified optimality gap. This workflow solves both formulations on two small public test grids, the IEEE 14-bus and 30-bus cases from the PGLib-OPF library, and then checks each solution with a separate Python program that does not use the solver's own model.

The data are the real benchmark cases (published by the library, not simulated). You can see the computed and published costs side by side, how small the independent power-balance residuals are, where the time goes inside the Julia branches, a map of the 14-bus network with its DC flows and the measured one-slot and two-slot timelines. Result tables and the four full solutions are downloadable.

## 2. Provenance and credits

IEEE PES PGLib-OPF Task Force contributors, including Sogol Babaeinejadsarookolaee, Adam Birchfield, Richard D. Christie and Carleton Coffrin, “The Power Grid Library for Benchmarking AC Optimal Power Flow Algorithms,” [arXiv:1908.02788](https://arxiv.org/abs/1908.02788). Solver framework: Carleton Coffrin, Russell Bent, Kaarthik Sundar, Yeesian Ng and Miles Lubin, “PowerModels.jl: An Open-Source Framework for Exploring Power Flow Formulations,” PSCC 2018. Published reference costs: the library's [BASELINE.md](https://github.com/power-grid-lib/pglib-opf/blob/dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3/BASELINE.md) at the pinned commit.

Data: PGLib-OPF v23.07 at commit `dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3`, Typical Operations cases `pglib_opf_case14_ieee.m` (SHA-256 `bd5c5686…8106`) and `pglib_opf_case30_ieee.m` (SHA-256 `cae32906…6c70`), CC BY 4.0 with the original case-header attributions (as recorded in the source issue). They are downloaded while the image is built and the build fails on a hash mismatch; the files are not copied into this repository.

What was adapted: this reproduces the published AC and DC objective values on two cases and adds an independent verification. Software: Julia 1.10, PowerModels.jl 0.19.9, Ipopt.jl 1.4.1 (the baseline's versions; remaining Julia dependencies are resolved at image preparation and recorded in each solution file), plus Debian bookworm Python 3, NumPy and Matplotlib for the audit. Licences are those of the packages (PowerModels, JuMP and Ipopt.jl are open source; Ipopt is EPL).

Issue: [UFFeScience/akoflow-community-explorer#77](https://github.com/UFFeScience/akoflow-community-explorer/issues/77).

## 3. Workflow

Eight activities form four independent solver branches after case validation:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `validate` | none | Checks both file hashes and the case dimensions against the issue and writes the case manifest (units, active elements, cost models, limits). |
| `ac-case14`, `dc-case14`, `ac-case30`, `dc-case30` | `validate` | One Julia process each: loads PowerModels and Ipopt, parses the case, solves AC or DC OPF with fixed options (`tol` 1e-8, `max_iter` 3000, quiet) and exports bus state, dispatch, branch flows, termination status and objective. The solve is repeated once to separate compilation from solving time. |
| `audit` | all solvers | Independently reconstructs branch flows and bus balances (taps, phase shifts, shunts), checks every bound, recomputes the cost from dispatch and the cost polynomials, compares with the published values, and tests that the checker catches a deliberate perturbation. |
| `aggregate` | all of the above | Evaluates the pre-declared checks and writes the validation report. |
| `render` | all upstream results | Draws the figures and re-emits every result in one archive, because intermediate workspaces are released after use. |

Files move between activities through the AkôFlow execution workspace. The four solver branches can run concurrently. Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access or Hub credentials at run time.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/2ebbd256-06a8-42b2-81ea-2cd229e1df59/versions/1`. The image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)): a digest-pinned `julia:1.10-bookworm` with the pinned Julia packages precompiled and the two cases downloaded and hash-verified; this needs network access during image preparation and takes several minutes. Use the 1-slot plan as the reference and the 2-slot plan to place `dc-case14` and `ac-case30` on a second slot.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit and `AKOFLOW_PROFILE=two-slot` for the 2-slot plan. Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 4 logical CPUs and about 1 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Inputs: the two Typical Operations cases above (14 buses and 20 branches; 30 buses and 41 branches), unchanged and used for both formulations. The manifest ([`inputs/case-manifest.json`](inputs/case-manifest.json)) records hashes, dimensions, generator and branch counts, cost models and the number of branches with ratings and with taps or phase shifts.

Outputs: [`results/`](results/) holds the comparison with the published costs, the independent residuals, the audit details, the timing breakdown, the four complete solutions (`solution-*.json`, in per-unit with base MVA recorded) and the validation report; `outputs/results-bundle.tar.gz` is the archive produced by the run; the figures are in [`assets/`](assets/) and `outputs/`. [`results/determinism.csv`](results/determinism.csv) compares result checksums between the two independent runs for the audit files and the full-precision objectives; the solution files and timings are not compared because they contain elapsed times.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-pglib-one-slot-r1` (8 of 8 activities completed, makespan 344.9 s) and `community-pglib-two-slot-r1` (8 of 8 completed, makespan 188.2 s). The 1-slot run is the reference and the published one; both were first attempts, after development tests outside the daemon.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)): **all 6 pre-declared checks passed**, and the audit files and objectives are identical across the two runs (5 of 5 compared): case hashes and dimensions match the issue; all four solves terminated `LOCALLY_SOLVED`; balance residuals and bound violations are within 1e-5 p.u. (largest bound violation 1.4e-8, largest balance residual 1.3e-13); the cost recomputed from dispatch equals the solver's (relative difference 0, limit 1e-4); all four objectives are within 0.1% of the published values; and the checker detects an injected 0.01 p.u. generator perturbation and points at the right bus.

| Case | Formulation | Computed ($/h) | Published ($/h) | Relative difference |
| --- | --- | ---: | ---: | ---: |
| IEEE 14 | DC | 2051.53 | 2051.5 | 1.3e-5 |
| IEEE 14 | AC | 2178.08 | 2178.1 | 9.0e-6 |
| IEEE 30 | DC | 7472.81 | 7472.8 | 2.0e-6 |
| IEEE 30 | AC | 8208.52 | 8208.5 | 1.9e-6 |

The DC-to-AC cost difference is 126.6 $/h (5.8% of the AC cost) on the 14-bus case and 735.7 $/h (9.0%) on the 30-bus case. Per the issue this is a difference between formulations; the AC result establishes a locally feasible, locally optimal point, and no global-optimality claim is made. The independent flow reconstruction agrees with the solver's reported branch flows to 7.4e-15 p.u. (AC) and 3.8e-16 p.u. (DC).

Where the time goes (single process, [`results/timing-breakdown.csv`](results/timing-breakdown.csv)): loading the packages took 4 to 13 s, the first solve 21 s for DC and 42 s for AC because Julia compiles the model code on first use, and the same solve repeated in the warm process took 0.017 to 0.097 s. The solves themselves are essentially free; the cost of these activities is almost entirely compilation.

Parallel execution: in the 2-slot run, `dc-case14` (12.8 to 62.1 s) overlapped `ac-case14` (13.5 to 83.9 s) for 48.5 s, and `ac-case30` (69.0 to 143.9 s) overlapped `dc-case30` (91.4 to 140.7 s) for 49.3 s. The makespan was 188.2 s versus 344.9 s with one slot, a ratio of 1.83 from a single run of each; it describes this host and workload only.

Resources: the Julia branches used about 0.75 to 1.0 CPU core, with observed peaks of 303 to 604 MiB. Docker samples every ~10 s, so short activities have one sample or none, CPU seconds are estimates and memory peaks are observed values, not true peaks; a CPU estimate of 0 for a single sample means too short to estimate. `validate`, `audit` and `aggregate` recorded no memory sample (“not collected”). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope: two small cases, one solver configuration and one run per profile. An optional second solver was not run.

## 7. Images and walkthrough

![IEEE 14-bus network with DC flows](assets/ieee14-dc-flows.png)

The IEEE 14-bus grid drawn on a circle; line width follows the DC OPF branch flow and amber buses have generators. The layout is schematic, not geographic.

![Computed and published objective costs](assets/objective-comparison.png)

Computed costs next to the published baseline for both cases and both formulations; the bars are indistinguishable, and AC costs more than DC in both cases.

![Independent power-balance residuals](assets/balance-residuals.png)

The largest active-power residual of each solution as rebuilt by the independent checker, on a log scale against the 1e-5 p.u. limit.

![Compilation against solve time](assets/compile-vs-solve-time.png)

Package load, first solve (with compilation) and warm solve for each Julia branch, on a log scale.

![Workflow DAG and measured 1-slot and 2-slot timelines](assets/dag-and-slot-timeline.png)

The DAG and the measured timelines of the two daemon runs. All figures come from the measured runs; none is illustrative apart from the schematic layout of the network drawing.
