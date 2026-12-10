# SDWPF 48-hour wind-power persistence baselines and masking audit

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-78-sdwpf-wind-persistence?version=1) · `akoflow://hub/publications/e885b629-5b2a-4102-954a-3928058e3036/versions/1`

## 1. Overview

A wind farm operator who must forecast power for the next 48 hours can start from two parameter-free baselines: keep the last observed value (constant persistence), or repeat the previous 24 hours (daily persistence). This workflow scores both on the public KDD Cup 2022 wind-power data, 134 turbines sampled every 10 minutes, on 27 fixed daily forecast origins, and measures how many target records are invalid and how much that changes the reported error.

The data are **real SCADA records** from the public 245-day SDWPF file, downloaded and checksum-verified while the image is built; nothing is simulated. You can see the baseline scores, the error and coverage by lead time, a turbine power curve with its records coloured by validity, an example forecast for one turbine and the measured one-slot and two-slot timelines. Result tables are downloadable.

## 2. Provenance and credits

Jingbo Zhou, Xinjiang Lu, Yixiong Xiao, Jiantao Su, Junfu Lyu, Yanjun Ma and Dejing Dou, “SDWPF: A Dataset for Spatial Dynamic Wind Power Forecasting Challenge at KDD Cup 2022,” [arXiv:2208.04360](https://arxiv.org/abs/2208.04360); dataset article: [doi:10.1038/s41597-024-03427-5](https://doi.org/10.1038/s41597-024-03427-5) (companion authors also include Jian Tang, Yu Li and Ji Liu). Competition: [Baidu KDD Cup 2022](https://baidukddcup2022.github.io/).

Data: Figshare [doi:10.6084/m9.figshare.24798654.v2](https://doi.org/10.6084/m9.figshare.24798654.v2), file `sdwpf_245days_v1.csv`, 334,304,460 bytes, MD5 `8f0cc58c4b0d0fb809824035d05b4e76`, licence CC BY 4.0 (as recorded in the source issue). The workflow downloads it during image preparation and fails if the size or MD5 differ; the file itself is not redistributed here.

What was adapted: this is a benchmark-inspired evaluation, not a reproduction of a published table. The two baselines, the fixed origins and the score follow the issue's protocol; the masking rules are implemented from the competition description as listed in section 5 and were **not compared with the official scorer** (see section 6).

Issue: [UFFeScience/akoflow-community-explorer#78](https://github.com/UFFeScience/akoflow-community-explorer/issues/78).

## 3. Workflow

Seven activities form three independent branches after staging:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `stage` | none | Parses the CSV into a turbine × time grid, audits row and key counts, classifies every record as valid or one invalid reason, and writes the origin manifest and valid-target counts. |
| `forecast-constant` | `stage` | For each origin and turbine, predicts the last valid active power before the origin for all 288 steps. |
| `forecast-daily` | `stage` | Repeats the preceding 24 hours (144 slots) twice, using the last valid value for slots that were invalid. |
| `fixtures` | `stage` | Checks the score on an analytic one-turbine case and an all-excluded window, and tests that predictions do not change when observations after an origin are relabelled. |
| `score` | `stage`, both forecasts | Computes the competition-paper score, valid-only MAE and RMSE, and the lead-time profile, and recomputes the score with an independent loop implementation. |
| `aggregate` | all of the above | Evaluates the pre-declared checks and writes the validation report. |
| `render` | all upstream results | Draws the figures and re-emits every result in one archive, because intermediate workspaces are released after use. |

Files move between activities through the AkôFlow execution workspace. The three branches can run concurrently. Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access or Hub credentials at run time.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/e885b629-5b2a-4102-954a-3928058e3036/versions/1`. The image is rebuilt from the embedded recipe: Python 3.11 on a digest-pinned `python:3.11-slim-bookworm` with NumPy, pandas and Matplotlib at pinned versions ([`source/Dockerfile`](source/Dockerfile)), plus the declared download of the 334 MB CSV ([`source/fetch_data.py`](source/fetch_data.py)); this needs network access during image preparation. Use the 1-slot plan as the reference and the 2-slot plan to place `forecast-daily` and `fixtures` on a second slot.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit and `AKOFLOW_PROFILE=two-slot` for the 2-slot plan. Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 4 logical CPUs and about 1 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Inputs: 4,727,520 rows = 134 turbines × 245 days × 144 slots. Forecast origins are midnight of days 218 to 244 (27 origins), each with 288 steps (48 hours); an origin may use only observations strictly before it, including earlier days of the holdout. Manifests: [`inputs/`](inputs/).

Each target is *valid* unless one of these rules matches, applied in this order and counted once: missing (`Patv` or `Wspd` empty), zero (`Patv` ≤ 0 and `Wspd` > 2.5 m/s), unknown (`Patv` < 0, which after the zero rule means `Wspd` ≤ 2.5), abnormal (`Ndir` outside ±720, `Wdir` outside ±180 or `Pab1`–`Pab3` > 89). The *competition-paper score* sets errors of excluded targets to zero, divides each turbine's absolute-error sum and squared-error sum by 288, takes the square root for RMSE, averages MAE and RMSE, sums over turbines and averages over origins (kW). *Valid-only MAE/RMSE* are pooled over valid targets only.

Outputs: [`results/`](results/) holds the scores, per-origin scores, lead-time profile, mask counts, fixtures and validation report; `outputs/results-bundle.tar.gz` also carries the prediction arrays (kW, keyed by origin, turbine and lead) and the observed holdout values and masks; the figures are in [`assets/`](assets/) and `outputs/`. [`results/determinism.csv`](results/determinism.csv) compares result checksums between the two independent runs.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-sdwpf-one-slot-r1` (7 of 7 activities completed, makespan 109.9 s) and `community-sdwpf-two-slot-r1` (7 of 7 completed, makespan 93.7 s). The 1-slot run is the reference and the published one; both were first attempts, after development tests outside the daemon.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)): **all 7 pre-declared checks passed**: complete and unique grid (4,727,520 rows, no duplicate or missing keys); identical finite prediction grids of 27 × 134 × 288 values; analytic fixture `(1/288 + 1/√288)/2 = 0.0311989 kW` reproduced (error 3.5e-18); an all-excluded turbine-window scores exactly zero and is counted; predictions unchanged after relabelling observations after the origin, for both methods at three origins; independent recomputation of both scores within 1e-9 relative; and all 16 result files identical across the two runs.

| Result (27 origins, 134 turbines) | Constant | Daily |
| --- | ---: | ---: |
| Competition-paper score (kW) | 36,308.9 | 37,455.3 |
| Valid-only MAE (kW) | 381.9 | 381.0 |
| Valid-only RMSE (kW) | 548.7 | 542.6 |

Daily minus constant is +1,146.4 kW on the paper score: **constant persistence wins on the competition score**, and daily persistence has a slightly lower valid-only error. Daily has the lower paper score in 17 of 27 origins' individual scores, so the pooled ordering depends on how invalid targets and large-error origins are weighted. Constant persistence is far better in the first hours (MAE 47.9 kW against 427.3 kW at 10 minutes) and daily persistence is better at 177 of the 288 lead steps, starting around 11 hours. At leads of 24 and 48 hours the two are identical by construction, since the previous day's last slot is the last observation.

Invalid records: in the 27 holdout windows (union of the 48-hour windows) 57.9% of records are valid, 37.3% unknown, 2.6% zero, 2.0% abnormal and 0.2% missing; over the whole file 70.3% are valid. Pooled over the 3,618 turbine-windows, which overlap by 24 hours, 57.0% of targets are valid, and no turbine-window is entirely excluded. The score is therefore computed on well under two thirds of the targets, and the zero-filled excluded targets lower both paper scores relative to a valid-only view. Details: [`results/mask-reasons.csv`](results/mask-reasons.csv), [`results/lead-profile.csv`](results/lead-profile.csv).

**Not done:** the comparison with the official PaddleSpatial scorer under matched settings requested in the issue was not performed, so the masking rules and the paper score reduction are my reading of the competition description and may differ from the official implementation in boundary conditions or units. The numbers apply only to this public holdout and these fixed origins.

Parallel execution: in the 2-slot run, `forecast-constant` (24.4 to 29.0 s) and `forecast-daily` (24.3 to 28.7 s) overlapped for 4.3 s. The makespan was 93.7 s versus 109.9 s with one slot, a ratio of 1.17 from a single run of each; the gap between activities is container preparation, which dominates because each forecast takes about 4 s, and the figure describes this host and workload only. Parsing (`stage`, 13 s) is the largest single cost and runs before any branch.

Resources: `stage` used about 1.0 CPU core with an observed peak of about 185 MiB. Docker samples every ~10 s, so short activities have a single sample, CPU seconds are estimates and memory peaks are observed values, not true peaks; a CPU estimate of 0 for a single sample means too short to estimate. `aggregate` recorded no sample (“not collected”). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

## 7. Images and walkthrough

![Turbine 1 power curve and record validity](assets/turbine1-power-curve-masks.png)

Active power against wind speed for turbine 1 over the whole file. The blue valid records trace the familiar S-shaped power curve up to the rated power near 1,550 kW; orange points are zero-power records at wind speeds above 2.5 m/s (turbine not producing despite wind) and purple points are slightly negative power at low wind. These real records show why masking changes the score.

![Baseline scores](assets/baseline-scores.png)

Left: the competition-paper score; right: the valid-only MAE. The ordering differs between the two views.

![Error and coverage by lead time](assets/lead-time-profile.png)

Top: valid-only MAE by lead time for both baselines; constant persistence is better in the first hours, daily persistence later. Bottom: the share of targets that are valid at each lead.

![Example forecast, turbine 1, origin day 230](assets/example-forecast-turbine1-day230.png)

One preselected example (turbine 1, origin day 230, chosen before scoring); observed values appear only where the target is valid.

![Workflow DAG and measured 1-slot and 2-slot timelines](assets/dag-and-slot-timeline.png)

The DAG and the measured timelines of the two daemon runs. All figures come from the measured runs and the real data; none is illustrative.
