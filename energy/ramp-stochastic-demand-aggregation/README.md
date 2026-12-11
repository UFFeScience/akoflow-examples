# Stochastic residential demand aggregation, time-variability sweep and zero-power null with RAMP

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1377-ramp-stochastic-demand-aggregation) · `akoflow://hub/publications/40604a64-587e-4b33-abf2-c536bd37beec/versions/1`

## 1. Overview

RAMP builds bottom-up, minute-by-minute electricity demand profiles for households by randomly switching appliances on inside user-defined time windows. Because the profile is random, a planner needs to know how it behaves when many households are added and how sensitive it is to the randomization of the time windows. This workflow checks four things on a **synthetic** 4-appliance household (30 days, 1-minute steps, 43,200 steps per run): (1) per-household daily energy and the peak-to-average ratio (PAR) for 5, 20, 50 and 100 identical households; (2) energy and load dispersion at 50 households when the window randomization `r_t` is 0, 0.1, 0.2 and 0.4; (3) a zero-power null where every appliance power is 0 W; (4) the output files.

**Main findings.** Per-household energy is stable (within 0.20% of the 100-household value), energy changes by at most 2.5% with `r_t`, and load dispersion falls systematically as `r_t` rises (1356 W to 1116 W). Two pre-declared checks are **not met**: PAR does not fall monotonically (it rises slightly from 50 to 100 households, 2.432 to 2.447), and the zero-power null is not exactly zero: RAMP leaves a residual of up to 0.047 W (12.1 Wh over 20 households and 30 days, 0.0016% of the powered 20-household energy) against the limit of 1e-12 W.

## 2. Provenance and credits

Francesco Lombardi, Pierre-François Duc, Mohammad Amin Tahavori, Claudia Sanchez-Solis, Sarah Eckhoff, Maria C. G. Hart, Francesco Sanvito, Gregory Ireland, Sergio Balderrama, Johann Kraft, Gokarna Dhungel and Sylvain Quoilin, “RAMP: stochastic simulation of user-driven energy demand time series,” *Journal of Open Source Software* 9(98), 6418 (2024), [doi:10.21105/joss.06418](https://doi.org/10.21105/joss.06418). Software: [RAMP-project/RAMP](https://github.com/RAMP-project/RAMP), PyPI `rampdemand==0.5.2` (EUPL-1.2, used unmodified as a dependency; the workflow scripts are separate). The image installs the package by version from PyPI; the wheel hash from the issue was not enforced, and I did not compare the wheel with the cited commit. This is a **method adaptation**: no figure of the paper is reproduced and no survey data is used.

Image: digest-pinned `python:3.11-slim-bookworm` with rampdemand 0.5.2, numpy 2.4.6, pandas 3.1.2, openpyxl 3.1.5, matplotlib 3.11.2. Synthetic inputs, tables and figures: CC-BY-4.0.

Issue: [UFFeScience/akoflow-community-explorer#1377](https://github.com/UFFeScience/akoflow-community-explorer/issues/1377).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare-specs` | none | Writes the scenario specification and the appliance table ([`results/appliances.csv`](results/appliances.csv): LED lighting 4 × 7 W, mobile charger 2 × 5 W, radio/TV 70 W, fridge/fan 120 W, all synthetic). |
| `aggregation-branch` | `prepare-specs` | Simulates 30 days for N = 5, 20, 50, 100 households at `r_t` = 0.2; per-household energy, PAR, coincidence factor, hourly profiles. |
| `variability-branch` | `prepare-specs` | Simulates 50 households for `r_t` = 0, 0.1, 0.2, 0.4. |
| `null-branch` | `prepare-specs` | Simulates 20 households with every appliance power set to 0 W. |
| `aggregate-validate` | the three branches | Evaluates the five pre-declared checks. |
| `render-figures` | all upstream results | Draws figures and re-emits results in one archive. |

The three branches are independent. Each activity has 1 CPU, 960 MiB and one thread. Seeds: before every simulation both Python's `random` and `numpy.random` are seeded (seed 42 plus an offset per case) and `UseCase(random_seed=...)` is set. An earlier version that only seeded NumPy gave different results in two daemon runs, which is why this version seeds `random` too; those earlier runs are not published. Deviation from the issue: I did not add a thermal or cooking appliance (open question of the issue).

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from `akoflow://hub/publications/40604a64-587e-4b33-abf2-c536bd37beec/versions/1`; the image is rebuilt from [`source/Dockerfile`](source/Dockerfile), which downloads rampdemand and dependencies from PyPI at build time. A first attempt can hit the daemon's build deadline; rerun, since finished layers are cached (this happened here once). [`run.sh`](run.sh) registers the workflow and plan and runs the preflight (`AKOFLOW_SUBMIT=1` submits). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json).

## 5. Inputs and outputs

No downloads. Specification: [`results/scenario-spec.json`](results/scenario-spec.json). Outputs in [`results/`](results/): `aggregation-metrics.csv`, `aggregation-hourly-profile.csv`, `variability-metrics.csv`, `variability-hourly-profile.csv`, `null-control.csv`, `metrics-summary.csv`, `validation.csv`, `validation-report.json` and per-branch timing tables. `outputs/results-bundle.tar.gz` is the run's archive; figures are in [`assets/`](assets/).

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-ramp-one-slot-v2-r2`: 6 of 6 activities completed, makespan 112.9 s. The first submission (`community-ramp-one-slot-v2`) failed at image preparation with a deadline error before any activity ran and is not published. **Only one slot was measured; runs with 2 or more slots were not made**, so the issue's 1-slot versus 2-slot comparison and its bit-for-bit check across slot counts were not evaluated. I checked reproducibility only locally (two separate processes gave the same array hash for 5 households).

| Check | Result |
| --- | --- |
| C1 per-household energy within 5% of N = 100 | **met.** Largest deviation 0.20% (1.2529, 1.2541, 1.2541, 1.2554 kWh/day). |
| C2 PAR strictly decreasing from N = 5 to 100 | **not met.** 3.460, 2.832, 2.432, 2.447: the value at 100 households is above the value at 50. This is one seed per N, so the 0.6% reversal may be sampling noise; I did not repeat with other seeds. |
| C3 energy within ±5% of `r_t` = 0 and dispersion changes with `r_t` | **met.** Energy deviation up to 2.46%; load standard deviation 1355.5, 1324.0, 1251.0, 1115.6 W; peak 7045, 6788, 6408, 5831 W. |
| C4 zero-power null: max |P| ≤ 1e-12 W and 0 Wh | **not met.** Max |P| 0.047 W, 12.09 Wh (0.0016% of the N = 20 powered energy). RAMP produces a small noise floor even with zero power; I did not look into the cause and did not change the tolerance. |
| C5 expected files non-empty | met. |

Resources: the two long branches took 15.2 to 15.9 s at about 1.0 core (about 10.5 to 11 CPU s from 2 samples each) with observed memory near 89 MiB; other activities took 1.3 to 5.0 s with one sample at most, so CPU seconds show 0 (too short to estimate) and "not collected" appears where no sample exists. Observed memory values are samples, not peaks. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Limitations: one run and one seed per case, no 2-slot run; identical households only; 4 synthetic appliances; the PAR reversal and the null residual were not investigated further.

## 7. Images and walkthrough

![PAR and per-household energy against number of households](assets/fig_aggregation_par.png)

PAR and per-household daily energy against the number of households N.

![Daily load profiles](assets/fig_daily_load_profiles.png)

24-hour mean load per household with the 5th to 95th percentile envelope for each N.

![Variability sweep](assets/fig_variability_sweep.png)

Load profile sensitivity across the time-window randomization `r_t` at 50 households.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured timeline of the single daemon run. All figures come from the measured run; the data are synthetic.
