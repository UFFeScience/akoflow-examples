# Counterfactually fair offline reinforcement learning with PyCFRL sequential preprocessing

Hub version: `akoflow://hub/publications/c93d8b20-1fe3-42f8-a670-d41b21ed6adb/versions/1` · Public page: [hub.akoflow.com](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1399-pycfrl-counterfactual-fair-rl?version=1)

## 1. Overview

Can a reinforcement learning policy trained on logged (offline) data keep its reward while making the same decision for an individual whether or not their sensitive attribute `z` had been different? This workflow benchmarks **PyCFRL 0.3.2**, which answers this with *sequential counterfactual data preprocessing*: before policy learning, every state and reward of a trajectory is replaced by an estimate of what it would have been under every value of `z`, so the learned policy cannot depend on `z`, directly or through its effect on later states.

Four policies are trained and evaluated in four **independent parallel branches** on the same 300 synthetic trajectories:

| Branch | Policy | Role |
|---|---|---|
| `branch-seq-nn` | `SequentialPreprocessor` (neural transition model, 1 fold) + fitted Q-iteration (FQI) | method under test |
| `branch-seq-nn-cv5` | same, with 5-fold cross-fitting of the transition model | method variant |
| `branch-concat-unaware` | FQI on `[z, x_t]` (the policy sees the sensitive attribute) | fairness-unaware baseline |
| `branch-random-null` | random action from the shared exogenous noise | null control (fair by construction) |

**All data are synthetic.** Trajectories are drawn from `pycfrl.environment.SyntheticEnvironment` with its default transition and reward rules and `z_coef = 1`, so the counterfactual worlds are known exactly and fairness can be measured by simulation. No personal data are used.

Key result (measured, AkôFlow run, 1 slot): the sequential preprocessor cuts counterfactual unfairness from **0.535** (fairness-unaware) to **0.031**, a 94% reduction, while keeping a discounted reward of **7.88** versus **10.00** for the unaware policy and **-0.34** for the random control. All four pre-declared criteria that were evaluated passed.

## 2. Provenance and credits

- **Paper:** Jianhan Zhang, Jitao Wang, Chengchun Shi, John D. Piette, Donglin Zeng, Zhenke Wu. *PyCFRL: A Python library for counterfactually fair offline reinforcement learning via sequential data preprocessing.* Journal of Open Source Software 11(124), 9689 (2026). [doi:10.21105/joss.09689](https://doi.org/10.21105/joss.09689) · preprint [arXiv:2510.06935](https://arxiv.org/abs/2510.06935). Paper licensed CC BY 4.0.
- **Method:** Wang et al. (2025), [arXiv:2501.06366](https://arxiv.org/abs/2501.06366).
- **Code:** [JianhanZhang/PyCFRL](https://github.com/JianhanZhang/PyCFRL), MIT license; installed from PyPI as `pycfrl==0.3.2`.
- **Data:** generated inside the workflow (seed 42); outputs released as CC0-1.0.
- **Workflow implementation:** UFFeScience contributors, for [Community Explorer issue #1399](https://github.com/UFFeScience/akoflow-community-explorer/issues/1399). The four-branch design, seed, budgets and acceptance criteria are AkôFlow choices, not paper facts.

**Deviations from the issue proposal**, found by probing `pycfrl 0.3.2` before execution and announced on the issue: `SequentialPreprocessor` only accepts `reg_model="nn"` (so the `rf` branch became a 5-fold cross-fitting `nn` branch); `ConcatenatePreprocessor` and `RandomAgent` are not part of the package (both are small subclasses of the package's `Preprocessor` and `Agent` base classes in [`source/study.py`](source/study.py)); `sample_trajectory` returns `T+1 = 11` states per trajectory, not 10; FQI uses `max_iter = 50` (the issue's runtime fallback).

## 3. Workflow

Seven activities, each in its own container from one image built by the AkôFlow daemon from [`source/Dockerfile`](source/Dockerfile) (`source.type: build`, base `python:3.11-slim` pinned by digest, CPU-only `torch==2.4.1+cpu`, all Python packages pinned in [`source/requirements.txt`](source/requirements.txt)).

1. `generate`: samples 300 trajectories of 10 steps from `SyntheticEnvironment(state_dim=1, z_coef=1)` with `z ~ Bernoulli(0.5)` and a uniform random behaviour policy; writes `trajectories.npz` and `dataset_summary.json`.
2. `branch-seq-nn`, `branch-seq-nn-cv5`, `branch-concat-unaware`, `branch-random-null` (parallel, all depend only on `generate`): train the policy, then evaluate discounted reward with `evaluate_reward_through_simulation` (`N=100`, `T=500`, `gamma=0.9`) and counterfactual unfairness with `evaluate_fairness_through_simulation` (`N=100`, `T=10`, `z ∈ {0, 1}`). The unfairness metric is the share of decisions that change when only `z` is changed, with all exogenous noise held fixed (0 = perfectly counterfactually fair).
3. `aggregate-and-validate`: merges the branch metrics into `metrics_summary.csv` and evaluates the criteria into `validation_report.json`.
4. `render-gallery`: draws the figures and re-emits every result in `results-bundle.tar.gz`.

Each activity is limited to 1 CPU and 960 MiB, with `OMP/OPENBLAS/MKL/TORCH` threads set to 1 and `torch.use_deterministic_algorithms(True)`.

## 4. Run and import

From a checkout with the AkôFlow daemon API available, [`register-build.sh`](register-build.sh) registers the build context, and [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, internet access during the image build (PyPI and the PyTorch CPU index), 1 logical CPU and under 1 GiB of free memory per concurrent activity. No network access is needed while the workflow runs.

## 5. Inputs and outputs

- Inputs: none; all trajectories are synthetic and generated by `generate` from fixed parameters.
- [`results/metrics_summary.csv`](results/metrics_summary.csv): value, unfairness, training and evaluation time and peak memory per branch.
- [`results/validation_report.json`](results/validation_report.json): every criterion with its observed values.
- [`results/dataset_summary.json`](results/dataset_summary.json): shapes, non-finite count and per-`z` means of the synthetic dataset.
- Per-branch metrics: [`results/metrics_seq_nn.json`](results/metrics_seq_nn.json), [`results/metrics_seq_nn_cv5.json`](results/metrics_seq_nn_cv5.json), [`results/metrics_concat_unaware.json`](results/metrics_concat_unaware.json), [`results/metrics_random_null.json`](results/metrics_random_null.json).
- Measurements: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv), and every CPU/memory sample the daemon observed in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv).
- Artifacts: [`outputs/results-bundle.tar.gz`](outputs/results-bundle.tar.gz) and the figures in [`outputs/`](outputs/); gallery copies in [`assets/`](assets/). Run evidence: [`evidence/`](evidence/).

## 6. Measured results

AkôFlow run `community-pycfrl-one-slot-r1`: 7 of 7 activities completed on 1 slot, makespan 697 s.

| Branch | Discounted reward (value) | Counterfactual unfairness | Training (s) |
|---|---:|---:|---:|
| Sequential preprocessor, 1 fold | 7.880 | 0.031 | 107.0 |
| Sequential preprocessor, 5-fold | 7.846 | 0.032 | 259.5 |
| Fairness-unaware `[z, x]` | 9.997 | 0.535 | 54.0 |
| Random null control | -0.343 | 0.000 | 0.0 |

Criteria fixed before execution:

| Criterion | Threshold | Observed | Result |
|---|---|---|---|
| C1 trajectory integrity | shapes `(300,1)`, `(300,11,1)`, `(300,10)`, `(300,10)`, no NaN/Inf | as required, 0 non-finite | pass |
| C2 null-control fairness | random `cf_metric ≤ 0.02` | 0.000 | pass |
| C3 fairness improvement | `cf_seq ≤ 0.5 × cf_concat` | 0.031 and 0.032 vs 0.535 | pass |
| C4 reward preservation | both sequential `value > value_random` | 7.880 and 7.846 vs -0.343 | pass |
| C5 determinism | `≤ 1e-4` (rf/random), `≤ 1e-2` (nn) | AkôFlow run vs local re-run with the same seeds: difference 0 in value and unfairness for all 4 branches | pass |
| C6 2-slot speedup `≥ 1.25×` | | **not measured**: only the 1-slot reference run was executed | not evaluated |

Interpretation:

- Fairness has a measurable price here: the unaware policy earns about 2.1 more reward units because it uses `z`, which in this synthetic environment shifts both states and rewards. The sequential preprocessor gives up about 21% of that reward to remove 94% of the counterfactual decision flips.
- 5-fold cross-fitting did not improve on 1 fold at `N = 300` (0.032 vs 0.031 unfairness, 7.85 vs 7.88 reward) and took 2.4 times longer to train.
- The residual 0.03 unfairness of the preprocessed policies comes from the estimated (not exact) transition model.
- Measurement notes: the daemon samples CPU/memory every few seconds, so the three activities shorter than 12 s have one sample each and a CPU estimate of 0 in [`results/activity-metrics.csv`](results/activity-metrics.csv); that is a sampling limit, not zero use. The neural branches ran at about 1.0 CPU core with peak memory of 257 to 267 MiB.

Limitations: synthetic data only, one seed, one environment strength (`z_coef = 1`), FQI capped at 50 iterations, and 2+ slot scaling not measured.

## 7. Images and walkthrough

![Discounted reward against counterfactual unfairness for the four policies](assets/fig_value_vs_fairness.png)

Reward versus counterfactual unfairness. The two sequential-preprocessing policies sit near zero unfairness with most of the reward; the unaware policy is to the right; the random control is fair but earns nothing.

![Reward and unfairness per policy](assets/fig_policy_comparison.png)

The same numbers as bars, with the measured values printed.

![Synthetic state trajectories and rewards by sensitive attribute](assets/fig_synthetic_data_by_z.png)

The synthetic training data (labelled synthetic): states for `z = 1` drift higher than for `z = 0`, and rewards differ by group, which is the bias the preprocessing has to remove.

![Workflow DAG and measured one-slot timeline](assets/dag-and-slot-timeline.png)

The DAG with its four independent branches, and the measured 1-slot timeline of run `community-pycfrl-one-slot-r1` (the 2-slot run was not measured).
