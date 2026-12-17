# OpenDataVal data valuation on the noisy `fried` tabular benchmark

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1388-opendataval-tabular-valuation?version=1) · `akoflow://hub/publications/f9b098ee-b3b3-4db7-ac34-1430cbe64323/versions/1`

## 1. Overview

Data valuation methods give each training example a score for how much it helps a model. A common use is finding mislabeled examples: they should get low scores. This workflow runs one tabular slice of the OpenDataVal benchmark (NeurIPS 2023 Datasets and Benchmarks) and compares four valuation methods against a random baseline:

- **KNN-Shapley**, **Data-OOB**, **Data Banzhaf** and **Leave-One-Out**, plus **Random**.
- Dataset: `fried` (OpenML 901, real public data), 500 training, 200 validation and 500 test points.
- 20% of the training labels (100 points) are flipped on purpose with `opendataval.mix_labels`. **The label noise is synthetic**; the features are real.

It asks two questions: which methods find the flipped labels (detection F1 and discovery curve), and does removing high-value points hurt test accuracy more than removing low-value points (point-removal curves). The page shows the discovery curve, the removal curves, a method comparison, and the measured 1-slot timeline. All result tables are downloadable CSV files.

## 2. Provenance and credits

Kevin Fu Jiang, Weixin Liang, James Zou and Yongchan Kwon, “OpenDataVal: a Unified Benchmark for Data Valuation,” *Advances in Neural Information Processing Systems 36* (NeurIPS 2023, Datasets and Benchmarks Track), [doi:10.52202/075280-1244](https://doi.org/10.52202/075280-1244), [arXiv:2306.10577](https://arxiv.org/abs/2306.10577). Code: [opendataval/opendataval](https://github.com/opendataval/opendataval), used as the PyPI release `opendataval==1.3.0` (repository commit `5c2856b95237a07ee4565638060e043f1e410822` referenced in the issue).

What was adapted: the workflow calls OpenDataVal's own `DataFetcher`, `mix_labels`, evaluators (`KNNShapley`, `DataOob`, `DataBanzhaf` with 200 models, `LeaveOneOut`, `RandomEvaluator`) and the scikit-learn logistic regression wrapper, and computes detection F1, the discovery curve and high/low point removal on one dataset. It is a single-slice reproduction for the catalog, not the paper's full 18-dataset suite, and it does not claim to match a specific published number.

Licenses and terms:

- OpenDataVal is MIT-licensed (Copyright (c) 2023 Kevin Jiang, Weixin Liang, James Zou, Yongchan Kwon).
- The `fried` dataset is the Friedman #1 benchmark distributed by [OpenML (dataset 901)](https://www.openml.org/d/901); OpenML publishes it as a public-domain (CC0) dataset. It is downloaded once during image preparation and its SHA-256 is recorded in [`results/metadata.json`](results/metadata.json). It is not redistributed here.
- Figures and tables were produced by this workflow.

Issue: [UFFeScience/akoflow-community-explorer#1388](https://github.com/UFFeScience/akoflow-community-explorer/issues/1388).

## 3. Workflow

Seven activities; the four valuation branches are independent:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare-dataset` | none | Loads `fried` from the image cache, makes the 500/200/500 split with `random_state=42`, flips 20% of training labels, and writes the splits and their checksums. |
| `val-knn-shapley` | `prepare-dataset` | KNN-Shapley values for the 500 training points. |
| `val-data-oob` | `prepare-dataset` | Data-OOB (bagging out-of-bag) values with logistic regression. |
| `val-data-banzhaf` | `prepare-dataset` | Data Banzhaf values (Monte Carlo, 200 models). |
| `val-loo-baseline` | `prepare-dataset` | Leave-One-Out values and the Random baseline. |
| `evaluate-tasks` | all of the above | Detection F1, AUROC, discovery curve and high/low point-removal curves for each method. |
| `generate-report` | all of the above | Draws the figures, checks the pre-declared criteria and re-emits every result in one archive, because intermediate workspaces are released after use. |

Each activity runs with one CPU, `OMP_NUM_THREADS=1` and a 960 MiB limit, without network access or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/f9b098ee-b3b3-4db7-ac34-1430cbe64323/versions/1`. The image is rebuilt from the embedded recipe: digest-pinned `python:3.11-slim-bookworm`, CPU-only `torch` 2.1.2, `opendataval` 1.3.0, `numpy` 1.25.2, `pandas` 1.5.3, `scikit-learn` 1.3.2, `matplotlib` 3.8.4. The `fried` data are downloaded once during image preparation.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 to 4 logical CPUs and about 1 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Input: OpenML 901 (`fried`, 40,768 rows, 10 features, binary label as prepared by OpenDataVal). Split: 500 train, 200 validation, 500 test, `random_state=42`. Synthetic noise: 100 training labels flipped (`noise_rate=0.20`).

Outputs: [`results/`](results/) holds `summary.csv` (per-method F1, AUROC, removal accuracies, runtime), `metrics.json` (curves), `validation.json`, the five value vectors (`values_*.npy`) and the execution tables. `outputs/results-bundle.tar.gz` is the archive produced by the run. Figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-opendataval-one-slot-v1` with 7 of 7 activities completed and a makespan of 254.4 s. This is the published reference run.

| Method | Detection F1 | AUROC | Test acc. after removing lowest 20% | after removing highest 20% | Valuation time (s) |
| --- | --- | --- | --- | --- | --- |
| KNN-Shapley | 0.555 | 0.850 | 0.794 | 0.740 | 1.0 |
| Data-OOB | **0.695** | **0.926** | 0.810 | 0.794 | 2.6 |
| Data Banzhaf | 0.296 | 0.510 | 0.806 | 0.748 | 1.7 |
| Leave-One-Out | 0.209 | 0.335 | 0.800 | 0.752 | 5.6 |
| Random | 0.318 | 0.536 | 0.810 | 0.802 | 0.001 |

Baseline test accuracy with all 500 training points: 0.810.

Criteria fixed before execution ([`results/validation.json`](results/validation.json)):

| Criterion | Result | Observed |
| --- | --- | --- |
| C1: ≥2 of KNN-Shapley, Data-OOB, Data Banzhaf with F1 ≥ 0.45 and ≥ +0.20 over Random | **passed** | KNN-Shapley 0.555 and Data-OOB 0.695 vs Random 0.318; Data Banzhaf 0.296 did not pass |
| C2: best evaluator (Data-OOB): removing lowest 20% within −0.02 of baseline, and gap to removing highest 20% ≥ 0.05 | **not met** | low-removal 0.810 (= baseline, part 1 met), gap 0.016 (< 0.05) |
| C3: five value vectors of length 500, all finite; all output files present | **passed** | 0 non-finite values |
| C4: 1-slot and 2-slot parity and speedup | **partly measured** | 1-slot measured; 2 or more slots were **not measured** |

Observations: Data-OOB finds the flipped labels best: after inspecting the lowest-valued 24% of the data it has found 83% of them (optimal: 100%). KNN-Shapley is close behind. Data Banzhaf and Leave-One-Out do no better than random here. C2 fails at 20% removal because Data-OOB's high-value removal curve stays flat until about 25% and then drops sharply (to 0.26 at 40% removed); KNN-Shapley shows the expected gap (0.054) at 20%, but it was not the pre-declared evaluator. This is a scientific result from one seed and one dataset, not an operational failure, and the threshold was not retuned.

Resources: the four valuation branches ran one after another on the single slot (16 to 28 s each, including container start). CPU seconds are estimates from Docker samples taken about every 10 s; activities with one sample show 0 CPU seconds, meaning too short to estimate. Observed peak memory per activity was 36 to 290 MiB (sampled, not true peaks). The activities also report their own `ru_maxrss` of about 385 MiB in `results/summary.csv`. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope and limitations: one dataset, one seed, one noise rate, logistic regression only, one run. 2-slot or larger runs were not measured, so no parallel speedup is reported. The results describe this slice and do not rank the methods in general.

## 7. Images and walkthrough

![Corrupted-sample discovery curve](assets/corrupted_sample_discovery.png)

Fraction of the 100 flipped labels found when inspecting training points from lowest to highest value. Data-OOB and KNN-Shapley are close to the dashed optimal line early on; Leave-One-Out is below random.

![Point-removal curves](assets/point_removal_curves.png)

Test accuracy of logistic regression retrained after removing training points. Left: removing low-value points first keeps accuracy near 0.81 for Data-OOB. Right: removing high-value points first makes Data-OOB and KNN-Shapley accuracy drop sharply after about 25% to 35%.

![Detection F1 and runtime by method](assets/method_comparison_f1.png)

Left: detection F1 with the C1 threshold of 0.45. Right: valuation time on one CPU (single measurement).

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG with four independent valuation branches, and the measured timeline of the 1-slot reference run. All figures come from the measured run; none is illustrative.
