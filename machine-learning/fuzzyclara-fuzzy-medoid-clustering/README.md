# fuzzyclara: subsampling-based fuzzy medoid clustering (CLARA + fuzzy k-medoids) on the travel dataset (JOSS 2025)

Hub version: `akoflow://hub/publications/4ca8b056-544f-425f-b8a7-d14d7dd2c9a7/versions/1` · Public page: [hub.akoflow.com](https://hub.akoflow.com/o/akoflow/issue-1421-fuzzyclara-fuzzy-medoid-clustering?version=1)

## 1. Overview

Fuzzy k-medoids clustering gives every observation a membership degree in each cluster instead of one hard label, but it scales badly with the number of observations. `fuzzyclara` (Weigert, Bauer, Gauss and Nalmpatian, JOSS 2025) combines it with the CLARA idea: cluster many random subsamples, keep the medoids with the best criterion and assign all observations to them. This workflow runs `fuzzyclara` 1.0.1 in R on the `travel` dataset bundled with the package (N = 10,716 German travellers, 5 numeric variables) and asks: how many clusters does the fuzzy elbow suggest, how does the fuzziness exponent `m` change the memberships, does the method recover a known structure, and does it stay quiet on structureless data?

![Fuzzy CLARA elbow curve on the travel dataset, k = 1..10](assets/travel_elbow.png)

After `prepare-data`, four **independent parallel branches** run:

| Branch | What it does |
|---|---|
| `travel-elbow` | fuzzy CLARA (`m = 1.5`, 20 samples × 1,000) for k = 1..10, plus the full 5-cluster solution |
| `travel-fuzziness` | hard CLARA and fuzzy CLARA with `m ∈ {1.25, 1.5, 2.0}` at k = 5 |
| `synthetic-recovery` | hard and fuzzy CLARA on a **SYNTHETIC** 4-cluster Gaussian mixture (N = 2,000, d = 4) |
| `null-control-determinism` | fuzzy CLARA on a **SYNTHETIC** uniform null (N = 2,000, d = 4) and a repeated travel run with the same seed |

**Key result:** all 6 pre-registered criteria pass. The elbow criterion falls from 1.931 (k = 1) to 1.763 (k = 5) and flattens afterwards. Membership entropy on travel rises with `m` (0.491 → 0.802 → 0.969), the synthetic clusters are recovered (fuzzy ARI 0.992, NMI 0.985), the uniform null gives low silhouette (0.179) and higher entropy than the synthetic data (+0.396), and a repeated run gives identical medoids and memberships.

## 2. Provenance and credits

- **Paper:** Maximilian Weigert, Alexander Bauer, Jana Gauss and Asmik Nalmpatian (2025). Paper describing the `fuzzyclara` R package, Journal of Open Source Software (JOSS 2025). No paper text or figures are copied here.
- **Code:** [bauer-alex/fuzzyclara](https://github.com/bauer-alex/fuzzyclara), version 1.0.1 at commit `a6431062a82605d709fafe08f69420795cbfe734` (MIT license). The source archive is checked by SHA-256 during the image build and the installed version is asserted.
- **Data:** the `travel` dataset shipped inside `fuzzyclara` (MIT, same package): yearly travel information of German travellers 2009-2018 from the Reiseanalyse survey (trips of at least five days), variables `travel_year`, `number_trips`, `totalExpenses` (EUR, inflation-adjusted to 2018), `max_travelDistance` (km), `max_tripLength` (days). The **SYNTHETIC** datasets are generated in `prepare-data` with `set.seed(42)`: four unit-variance Gaussian clusters with centres in R^4 and a uniform null on [0, 1]^4. SHA-256 hashes of all three inputs are in [`results/prepare.json`](results/prepare.json).
- **Workflow implementation:** UFFeScience contributors, for [Community Explorer issue #1421](https://github.com/UFFeScience/akoflow-community-explorer/issues/1421). The branch split, synthetic controls and criteria are AkôFlow choices.

**Deviations:** This is a CPU-only method slice, not a reproduction of a paper table. Subsampling uses 20 samples of 1,000 observations with Euclidean distance and `seed = 42` in every call. Silhouettes on travel are computed on a fixed 2,000-row subsample of the standardised data. ARI and NMI on travel compare solutions with each other (no ground truth exists).

## 3. Workflow

The workflow has seven activities. Each runs in its own container from one image that the AkôFlow daemon builds from [`source/Dockerfile`](source/Dockerfile) (`source.type: build`). The base image is `rocker/r-ver:4.4.1`, pinned by digest; `fuzzyclara` 1.0.1 is installed from the hash-checked GitHub archive. All steps are in [`source/study.R`](source/study.R).

1. `prepare-data`: writes the travel data and the two synthetic datasets with their hashes.
2. `travel-elbow`, `travel-fuzziness`, `synthetic-recovery` and `null-control-determinism` run in parallel. Each depends only on step 1.
3. `aggregate-and-validate` writes `validation.csv` and `validation_report.json`.
4. `render-gallery` draws the figures and writes `results-bundle.tar.gz`.

Each activity is limited to 1 CPU and 960 MiB.

## 4. Run and import

[`register-build.sh`](register-build.sh) registers the build context. [`run.sh`](run.sh) registers the workflow and the plan and runs the preflight. Set `AKOFLOW_SUBMIT=1` to submit. The plan is [`plan-one-slot.yaml`](plan-one-slot.yaml), and the build registration is in [`evidence/build-registration.json`](evidence/build-registration.json). The image build needs Docker and internet access (GitHub and CRAN); the run needs neither. The run takes about 22 minutes on 1 slot, dominated by the 10-point elbow (about 12 minutes).

## 5. Inputs and outputs

- Inputs: none downloaded at run time. [`results/travel.csv`](results/travel.csv), [`results/synthetic_mixture.csv`](results/synthetic_mixture.csv) and [`results/synthetic_null.csv`](results/synthetic_null.csv) are written by `prepare-data`; the manifest is [`results/prepare.json`](results/prepare.json).
- Per-branch results: [`results/travel_elbow.json`](results/travel_elbow.json), [`results/travel_elbow.csv`](results/travel_elbow.csv), [`results/travel_k5_medoids.csv`](results/travel_k5_medoids.csv), [`results/travel_fuzziness.json`](results/travel_fuzziness.json), [`results/travel_fuzziness.csv`](results/travel_fuzziness.csv), [`results/synthetic_recovery.json`](results/synthetic_recovery.json), [`results/synthetic_assignments.csv`](results/synthetic_assignments.csv), [`results/null_determinism.json`](results/null_determinism.json) and [`results/null_assignments.csv`](results/null_assignments.csv).
- Validation: [`results/validation.csv`](results/validation.csv) and [`results/validation_report.json`](results/validation_report.json), with every criterion and its observed value.
- Measurements: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv), and every CPU/memory sample the daemon observed in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv).
- Artifacts: [`outputs/results-bundle.tar.gz`](outputs/results-bundle.tar.gz) and the figures in [`outputs/`](outputs/). Gallery copies are in [`assets/`](assets/), and the run evidence is in [`evidence/`](evidence/).

## 6. Measured results

AkôFlow run `community-fuzzyclara-one-slot-r2` completed 7 of 7 activities on 1 slot, with a makespan of about 1,310 s including per-activity container start-up. (An earlier run, `r1`, of the previous workflow version failed at `render-gallery` because of a plotting bug; it was fixed before `r2` and is not used here.)

| Activity | Runtime (s) | Samples | CPU-seconds (estimate) | Average CPU cores | Peak observed memory (MiB) |
|---|---:|---:|---:|---:|---:|
| prepare-data | 5.4 | 1 | not collected | not collected | 61.1 |
| travel-elbow | 733.6 | 69 | 724.5 | 0.989 | 633.2 |
| travel-fuzziness | 251.9 | 24 | 248.8 | 1.004 | 481.1 |
| synthetic-recovery | 21.8 | 2 | 10.5 | 1.006 | 280.2 |
| null-control-determinism | 173.6 | 17 | 161.9 | 0.940 | 476.5 |
| aggregate-and-validate | 4.1 | 1 | not collected | not collected | 66.6 |
| render-gallery | 14.5 | 2 | 10.5 | 1.001 | 328.6 |

CPU values are estimates from the daemon's periodic samples; activities with a single sample are marked `not collected`. All samples are in `results/cpu-memory-series.csv`.

Fuzziness sweep on travel at k = 5:

| Setting | Criterion | Membership entropy | Share with max membership ≥ 0.8 | ARI vs hard CLARA | Time (s) |
|---|---:|---:|---:|---:|---:|
| hard CLARA | 1.284 (avg. min. distance) | — | — | 1.000 | 13.4 |
| fuzzy, `m = 1.25` | 1.508 | 0.491 | 0.395 | 0.756 | 78.9 |
| fuzzy, `m = 1.5` | 1.763 | 0.802 | 0.065 | 0.367 | 77.2 |
| fuzzy, `m = 2.0` | 1.914 | 0.969 | 0.002 | 0.316 | 77.8 |

Scientific criteria (fixed in the issue before execution):

| Criterion | Threshold | Observed | Result |
|---|---|---|---|
| C1 elbow | finite, positive, Cp(5) < Cp(2) < Cp(1), Cp(10) ≤ Cp(5) | 1.9311, 1.8668, 1.7632, 1.7353 | pass |
| C2 valid memberships | in [0, 1], row-sum deviation ≤ 1e-9, no NaN/Inf | max deviation 2.2e-16, 0 non-finite | pass |
| C3 fuzziness | H(1.25) < H(1.5) < H(2.0) | 0.491 < 0.802 < 0.969 | pass |
| C4 synthetic recovery | ARI ≥ 0.80 and NMI ≥ 0.78 | hard 0.988 / 0.979; fuzzy 0.992 / 0.985 | pass |
| C5 null control | silhouette ≤ 0.25, entropy(null) − entropy(synthetic) ≥ 0.15 | 0.179; 0.396 | pass |
| C6 determinism | identical medoids, ARI = 1 on a repeated run | identical, ARI 1.000, max abs. membership difference 0 | pass |

What this shows:

- **No sharp elbow on travel.** The criterion drops quickly up to k = 4-5 and then flattens (1.763 at k = 5, 1.727 at k = 9, 1.735 at k = 10, so it is not strictly monotone). k = 5 is a reasonable choice, but the travel data have weak cluster structure: the 5-cluster silhouette on the subsample is 0.144.
- **`m` controls how fuzzy the answer is.** At `m = 1.25` 39.5 % of travellers belong to one cluster with membership ≥ 0.8; at `m = 2.0` almost nobody does (0.2 %) and entropy is close to its maximum. The fuzzy labels also drift away from the hard solution as `m` grows (ARI 0.756 → 0.316).
- **Controls behave as expected.** Well-separated synthetic clusters are recovered almost exactly, and on uniform noise the memberships spread out (entropy 0.926 vs 0.529) with a low silhouette.
- **Deterministic.** With the same seed, a second travel run returns the same medoids and the same membership matrix.
- **Limits.** One subsampling setting (20 × 1,000) and Euclidean distance only; other metrics, sample sizes and the paper's runtime comparisons were not tested. The synthetic data are simple and well separated. Only the 1-slot reference run was made; 2+ slots were not measured.

## 7. Images and walkthrough

Elbow curve (top of this page).

Parallel-coordinates view of the five travel variables (standardised), coloured by the 5-cluster fuzzy solution:

![Parallel coordinates of travel by fuzzy cluster with medoids](assets/travel_parallel_medoids.png)

Membership entropy versus the fuzziness exponent `m`:

![Membership entropy of travel versus m](assets/travel_entropy_vs_m.png)

Synthetic mixture vs uniform null (both synthetic), coloured by cluster with transparency set by membership:

![Fuzzy CLARA on synthetic mixture and uniform null](assets/synthetic_vs_null.png)

Workflow DAG and the measured 1-slot timeline:

![DAG and slot timeline](assets/dag-and-slot-timeline.png)
