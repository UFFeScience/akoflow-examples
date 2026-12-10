# Time-explicit life cycle assessment with bw_timex on a synthetic product system

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1190-bw-timex-dynamic-lca?version=1) · `akoflow://hub/publications/2627bbf5-3dea-4182-9f60-299be6d78a2f/versions/1`

## 1. Overview

A standard (static) life cycle assessment (LCA) charges every purchase to one background database, as if all emissions happened at the same moment. Time-explicit LCA spreads the purchases over time and takes each one from the background snapshot that represents the year of the purchase. This workflow builds a small synthetic product system (5 kg of direct CO2 plus 100 kWh of electricity spread evenly over 2020–2029) and asks how much the answer changes when the electricity grid decarbonizes between 2020 and 2040, how it changes with the year the transition finishes, and whether the time-explicit solver gives exactly the static answer when nothing is spread over time.

Everything is generated inside the workflow. The product system and both grid snapshots are **synthetic** (no ecoinvent or other proprietary data) and the emission factors are round illustrative numbers, not measurements of any real grid. You can see the emission timeline, the sweep over transition years against the two static bounds, the static-null comparison, a diagram of the system and the measured one-slot and two-slot timelines. All result tables are downloadable.

## 2. Provenance and credits

Timo Diepers, Amelie Müller and Arthur Jakobs, “bw_timex: A Python Package for Time-Explicit Life Cycle Assessment,” *Journal of Open Source Software* 11(120), 9621 (2026), [doi:10.21105/joss.09621](https://doi.org/10.21105/joss.09621). Upstream project: [brightway-lca/bw_timex](https://github.com/brightway-lca/bw_timex), release [1.4.1 on PyPI](https://pypi.org/project/bw-timex/1.4.1/).

What was adapted: the workflow calls the package's own `TimexLCA` (`build_timeline`, `lci`, `dynamic_lcia`) on newly generated synthetic Brightway databases and compares it with `bw2calc` static LCA. The paper's ecoinvent-based case studies are not reproduced; this is a method adaptation for the catalog.

Licenses and terms: `bw_timex` is BSD-3-Clause (as recorded in the source issue); the paper is CC BY 4.0. The synthetic data are produced by this workflow and carry no third-party terms. The image also installs `bw2data`, `bw2calc`, `bw_temporalis`, `dynamic_characterization`, NumPy, pandas, SciPy and Matplotlib at pinned versions during image preparation, under their own licenses.

Issue: [UFFeScience/akoflow-community-explorer#1190](https://github.com/UFFeScience/akoflow-community-explorer/issues/1190).

## 3. Workflow

Six activities form three independent branches after the specification is generated:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes the parameters and a table of the synthetic life cycle inventory. |
| `dynamic-lca` | `generate` | Builds an isolated Brightway project with 2020 (0.8 kg CO2/kWh) and 2040 (0.1) grid snapshots, runs `TimexLCA` with the electricity spread over 2020–2029, and computes the two static bounds with `bw2calc`. Exports the timestamped inventory and the radiative-forcing curve. |
| `horizon-sweep` | `generate` | Repeats the time-explicit run for three grid paths that fall linearly from 0.8 to 0.1 kg CO2/kWh and finish in 2025, 2035 or 2045. |
| `static-null` | `generate` | Runs `TimexLCA` with no temporal offsets and one constant background, and compares it with `bw2calc`. |
| `aggregate` | the three branches | Evaluates the pre-declared checks and writes the validation report. |
| `render` | all upstream results | Draws the figures and re-emits every result in one archive, because intermediate workspaces are released after use. |

Files move between activities through the AkôFlow execution workspace. The three branches are independent and can run concurrently; each uses its own SQLite Brightway directory so that parallel branches cannot collide. Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/2627bbf5-3dea-4182-9f60-299be6d78a2f/versions/1`. The image is rebuilt from the embedded recipe: Python 3.11 on a digest-pinned `python:3.11-slim-bookworm` with the pinned packages in [`source/Dockerfile`](source/Dockerfile) (dependencies of those packages are resolved at image preparation). Use the 1-slot plan as the reference and the 2-slot plan to place `horizon-sweep` and `static-null` on a second slot.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit and `AKOFLOW_PROFILE=two-slot` for the 2-slot plan. Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 4 logical CPUs and about 1 GiB of free memory per concurrent activity. Image preparation takes several minutes the first time.

## 5. Inputs and outputs

Inputs (all synthetic, no random numbers): one product with 5 kg of direct CO2 at 2020 and 100 kWh of electricity spread evenly over the ten years 2020–2029; background grid snapshots of 0.8 kg CO2/kWh in 2020 and 0.1 in 2040; for the sweep, snapshots at 2020, the transition year and 2050. Parameters and the inventory table: [`inputs-synthetic/`](inputs-synthetic/).

Outputs: [`results/`](results/) holds the scores, the yearly CO2 inventory, the radiative-forcing curve (CO2 only, 100-year horizon), the sweep, the static null and the validation report; `outputs/results-bundle.tar.gz` is the archive produced by the run; the figures are in [`assets/`](assets/) and `outputs/`. [`results/determinism.csv`](results/determinism.csv) compares result checksums between the two independent runs.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-bwtimex-one-slot-r3` (6 of 6 activities completed, makespan 131.5 s) and `community-bwtimex-two-slot-r3` (6 of 6 completed, makespan 117.0 s). The 1-slot run is the reference and the published one. Earlier iterations were development runs: one failed when the daemon's queue lease expired during `dynamic-lca` (not caused by the workflow), the next completed, and the recipe was then revised once to store a very small value without rounding it to zero.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)): **all 5 pre-declared checks passed** (four evaluated in the workflow and determinism across the two runs).

| Result | Value (kg CO2-eq) |
| --- | --- |
| Static LCA, 2020 grid / 2040 grid | 85.0 / 15.0 |
| Time-explicit LCA, grid 2020 → 2040 | 69.25 (between the bounds) |
| Sweep, transition finishing 2025 / 2035 / 2045 | 36.0 / 64.0 / 72.4 (increasing as the transition is delayed) |
| Static null: `TimexLCA` with zero offsets vs `bw2calc` | 85.0 vs 85.0, relative difference 0 (limit 1e-6) |
| Inventory conservation | total timestamped emissions equal the analytical sums in all four time-explicit cases; residual 0 at the 10-decimal rounding used for the files (limit 1e-6) |

How to read this: the numbers are exact consequences of the toy inputs, and the analytical totals in [`results/horizon-sweep.csv`](results/horizon-sweep.csv) match the computed ones. The workflow therefore demonstrates that the package's temporal interpolation, summation and static limit behave as documented on a case that can be checked by hand; it does not estimate the footprint of any real product. The radiative-forcing curve is exported ([`results/rf-curve.csv`](results/rf-curve.csv)) and plotted, but the scored quantity is the GWP-style total with a 100-year horizon, in which CO2 has a factor of 1. Methane, raised in the source issue as an open question, is not included.

Parallel execution: in the 2-slot run, `dynamic-lca` (10.7 to 60.7 s) overlapped `horizon-sweep` (10.6 to 66.7 s) for 50.0 s; `static-null` ran after `horizon-sweep` on the second slot. The makespan was 117.0 s versus 131.5 s with one slot, a ratio of 1.12 from a single run of each. The gain is small because the daemon spends several seconds preparing each container, and it describes this host and workload only. The result files are identical in both runs (10 of 10 checksums match).

Resources: the sweep and the static null averaged 0.65–0.74 CPU cores in the 1-slot run, with an observed peak of about 178 MiB. Docker samples every ~10 s, so short activities have a single sample, CPU seconds are estimates and memory peaks are observed values, not true peaks; a CPU estimate of 0 for a single sample means too short to estimate. `generate` and `aggregate` recorded no memory sample (“not collected”). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope: one synthetic product, two background snapshots plus three sweep paths, CO2 only, and one run per profile.

## 7. Images and walkthrough

![Synthetic time-explicit product system](assets/system-diagram.png)

The synthetic product system: a product whose 100 kWh of electricity is spread over 2020–2029 and is supplied from the 2020 or the 2040 grid snapshot according to when it is used. It is a drawing of the workflow's inputs, not a real supply chain.

![Time-explicit CO2 inventory and radiative forcing](assets/dynamic-emission-timeline.png)

Left: the CO2 emitted each year, falling from 13.0 kg in 2020 (5 kg direct plus 8 kg from electricity) as the grid cleans up. Right: the CO2 radiative forcing the timestamped emissions cause over the 100-year horizon.

![Impact against grid transition year](assets/horizon-sweep-comparison.png)

The later the grid finishes decarbonizing, the higher the total; the dashed lines are the static results for the 2020 and 2040 grids, which bound all of them.

![Static null equivalence](assets/static-null-equivalence.png)

With no temporal offsets and one background, the time-explicit solver and plain static LCA give the same score.

![Workflow DAG and measured 1-slot and 2-slot timelines](assets/dag-and-slot-timeline.png)

The DAG and the measured timelines of the two daemon runs. The measured figures come from the runs; the system diagram is a schematic of the inputs.
