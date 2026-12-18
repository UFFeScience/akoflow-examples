# sklearn-migrator: cross-version migration of 13 scikit-learn models from 1.4.2 to 1.6.1 with a negative control and a pickle baseline (JOSS 2026)

Hub version: `akoflow://hub/publications/f4d159f0-38f6-40ce-bbd9-28a265e72f90/versions/1` · Public page: [hub.akoflow.com](https://hub.akoflow.com/o/akoflow/issue-1412-sklearn-migrator-cross-version?version=1)

## 1. Overview

Pickled scikit-learn models often break or warn when they are loaded under a newer scikit-learn. `sklearn-migrator` (Valdes Gonzalez, JOSS 2026) turns a fitted model into a plain JSON dictionary in the training environment and rebuilds it in a different scikit-learn version. This workflow tests that claim on CPU. It trains 13 models in a **scikit-learn 1.4.2** virtualenv, exports them with `sklearn-migrator==1.0.0`, and rebuilds them in a **scikit-learn 1.6.1** virtualenv in the same image. It then measures the largest output difference, max |y_in − y_out|, on 500 held-out rows. All data are **synthetic** (`sklearn.datasets`, `random_state=42`).

![Cross-version drift of 13 migrated models against a 10% perturbation negative control](assets/fig1_drift_vs_negative_control.png)

After the source-side training step, four **independent parallel branches** run in the target environment:

| Branch | What it does |
|---|---|
| `migrate-classification` | rebuilds DecisionTree, RandomForest, GradientBoosting, LogisticRegression and SVC classifiers (binary), compares `predict_proba` (SVC: `decision_function`) and `predict`, and also runs a 3-class probe of the same five models |
| `migrate-regression` | rebuilds RandomForest, GradientBoosting, AdaBoost, Ridge and MLP regressors and compares `predict` |
| `migrate-unsupervised` | rebuilds KMeans, MiniBatchKMeans and PCA and compares `transform` and cluster labels |
| `pickle-and-negative-control` | loads the 1.4.2 `joblib` pickles directly in 1.6.1 (baseline), and rebuilds every JSON after multiplying each float by (1 + 0.1·N(0,1)) to check that the drift metric detects a corrupted artifact |

**Key result:** the numeric migration is exact for practical purposes. All 13 models reproduce their continuous outputs within 1.7e-13, and 10 of them are bit-identical. A 10% parameter perturbation moves the outputs by 0.09 to 70, so the metric does detect corruption. Every JSON is byte-identical across two seeded trainings. One pre-declared criterion is **not met**: on the three tree-based classifiers (DecisionTree, RandomForest, GradientBoosting), the rebuilt model's `predict()` raises an exception in 1.6.1, even though their probabilities match exactly. A 3-class probe also shows that SVC migration supports only binary problems and that GradientBoosting multiclass returns the wrong shape. Loading the pickles directly works for 11 of 13 models, always with `InconsistentVersionWarning`, and fails for both GradientBoosting models.

## 2. Provenance and credits

- **Paper and code:** Alberto Andres Valdes Gonzalez. *sklearn-migrator: Cross-version migration of scikit-learn models for reproducible MLOps.* Journal of Open Source Software 11(121), 10374 (2026), [doi:10.21105/joss.10374](https://doi.org/10.21105/joss.10374) (CC BY 4.0); archive [doi:10.5281/zenodo.17917931](https://doi.org/10.5281/zenodo.17917931). Code [anvaldes/sklearn-migrator](https://github.com/anvaldes/sklearn-migrator), MIT. The PyPI wheel `sklearn_migrator-1.0.0-py3-none-any.whl` is checked against SHA-256 `6f1a480c…bd972` during the image build.
- **Data (all synthetic, CC0-1.0):** generated inside the workflow with `make_classification` (2,000 × 20, 10 informative, 2 classes; 3 classes for the probe), `make_regression` (2,000 × 20, 12 informative, noise 5) and `make_blobs` (2,000 × 10, 5 centers), all with `random_state=42`. The first 1,500 rows train, the last 500 test. Versions are in [`results/source_env.json`](results/source_env.json).
- **Workflow implementation:** UFFeScience contributors, for [Community Explorer issue #1412](https://github.com/UFFeScience/akoflow-community-explorer/issues/1412). The model hyperparameters, the branch split, the negative control and the acceptance criteria are AkôFlow choices.

**Deviations:** the paper validates many version pairs; this workflow runs one pair (1.4.2 → 1.6.1). The issue did not fix the number of classes. A local pilot showed that the SVC migrator rejects more than 2 classes, so the reference benchmark uses a binary problem, and the 3-class case is reported as a separate probe (P1), not as a pre-declared criterion. Drift is measured on the continuous output (`predict_proba`, SVC `decision_function`, regression `predict`, `transform` for KMeans/MiniBatchKMeans/PCA). Labels are compared separately.

## 3. Workflow

Seven activities. Each runs in its own container from one image that the AkôFlow daemon builds from [`source/Dockerfile`](source/Dockerfile) (`source.type: build`). The base image is `python:3.11-slim`, pinned by digest. The image holds two virtualenvs: `/venv/src` with [`source/requirements-src.txt`](source/requirements-src.txt) (scikit-learn 1.4.2, numpy 1.26.4) and `/venv/dst` with [`source/requirements-dst.txt`](source/requirements-dst.txt) (scikit-learn 1.6.1, numpy 2.2.6, matplotlib). The same checked `sklearn-migrator` wheel is installed in both. The activity entrypoint chooses the environment. All steps are in [`source/study.py`](source/study.py).

1. `train-and-serialize` (`/venv/src`, 1.4.2): trains the 13 models twice with the same seed, writes the JSON artifacts and their SHA-256, the reference outputs and the `joblib` pickles, and trains the five 3-class probe classifiers.
2. `migrate-classification`, `migrate-regression`, `migrate-unsupervised`, `pickle-and-negative-control` (`/venv/dst`, 1.6.1, parallel; each depends only on step 1).
3. `aggregate-and-validate`: joins the branch tables into `summary_metrics.csv` and evaluates the criteria (`validation_report.json`).
4. `generate-gallery`: draws the figures and writes `results-bundle.tar.gz`.

Each activity is limited to 1 CPU and 960 MiB, with BLAS/OpenMP threads set to 1.

## 4. Run and import

[`register-build.sh`](register-build.sh) registers the build context. [`run.sh`](run.sh) registers the workflow and the plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). The image build needs Docker and internet access (PyPI); the run needs neither. Expect about 3.5 minutes on 1 slot once the image is built.

## 5. Inputs and outputs

- Inputs: the synthetic datasets described above and in [`results/source_env.json`](results/source_env.json). Nothing is downloaded at run time.
- [`results/json/`](results/json/): the 13 exported JSON models and the 5 probe models (`mc_*.json`), which are the portable artifacts under test.
- [`results/train_serialize.csv`](results/train_serialize.csv): fit and serialize time, JSON size, and the JSON SHA-256 from both seeded trainings.
- [`results/migrate_classification.csv`](results/migrate_classification.csv), [`results/migrate_regression.csv`](results/migrate_regression.csv), [`results/migrate_unsupervised.csv`](results/migrate_unsupervised.csv), [`results/migrate_multiclass_probe.csv`](results/migrate_multiclass_probe.csv): drift, label agreement, deserialize time and the exact error messages.
- [`results/controls.csv`](results/controls.csv): pickle load status, warnings and drift, and the perturbed-JSON drift.
- [`results/summary_metrics.csv`](results/summary_metrics.csv) and [`results/validation_report.json`](results/validation_report.json): one row per model and the criteria with observed values.
- Measurements: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv), and every CPU/memory sample the daemon observed in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv).
- Artifacts: [`outputs/results-bundle.tar.gz`](outputs/results-bundle.tar.gz) and the figures in [`outputs/`](outputs/); gallery copies are in [`assets/`](assets/). Run evidence: [`evidence/`](evidence/).

## 6. Measured results

AkôFlow run `community-sklmig-one-slot-r1`: 7 of 7 activities completed on 1 slot. The daemon reports a makespan of 203 s, which includes per-activity container start-up.

| Activity | Runtime (s) | Samples | CPU-seconds (estimate) | Peak observed memory (MiB) |
|---|---:|---:|---:|---:|
| train-and-serialize | 62.1 | 6 | 49.2 | 157.5 |
| migrate-classification | 4.5 | 1 | not collected | 32.8 |
| migrate-regression | 4.1 | 1 | not collected | 33.9 |
| migrate-unsupervised | 3.5 | 1 | not collected | 30.9 |
| pickle-and-negative-control | 6.3 | 1 | not collected | 34.1 |
| aggregate-and-validate | 5.3 | 1 | not collected | 24.5 |
| generate-gallery | 13.9 | 2 | 10.3 | 108.0 |

Activities with a single daemon sample have no CPU interval, so their CPU estimate is marked `not collected`. Most of the training time goes to the two seeded fits of the forests, the boosting models and the MLP.

Acceptance criteria (declared on the issue before the run):

| Criterion | Threshold | Observed | Result |
|---|---|---|---|
| C1 numeric fidelity, all 13 models | max \|y_in − y_out\| < 1e-2 | max 1.66e-13 (SVC); 10 of 13 exactly 0 | pass |
| C2 label agreement (classifiers, clusters) | 100% | 100% for LogisticRegression, SVC, KMeans, MiniBatchKMeans; `predict()` **raises** for DecisionTree, RandomForest, GradientBoosting classifiers | **not met** |
| C3 negative control detected | drift > 1e-2 for every model | 13 / 13 (0.093 RandomForestClassifier to 70.3 AdaBoostRegressor) | pass |
| C4 deterministic JSON | identical SHA-256 across two seeded trainings | 13 / 13 | pass |
| C5 pickle baseline (informational) | report | 11 / 13 load, all with `InconsistentVersionWarning`, drift ≤ 1.1e-14; both GradientBoosting pickles fail | reported |
| P1 3-class probe (not pre-declared) | drift < 1e-2 | DecisionTree, RandomForest, LogisticRegression: 0; GradientBoosting: shape error; SVC: binary only | **not met** |
| Runtime and 2+ slots | — | 203 s on 1 slot; 2+ slots not measured | not evaluated |

What this shows:

- **The numbers survive the migration.** Every rebuilt model reproduces its probabilities, decision values, regression outputs or projections to within 1.7e-13. That is floating-point rounding, about 11 orders of magnitude below the paper's 1e-2 tolerance.
- **Not every method works after migration.** On the rebuilt DecisionTree and RandomForest classifiers, `predict()` fails with `'list' object has no attribute 'take'`: `classes_` comes back as a Python list instead of a NumPy array. GradientBoostingClassifier fails with `only integer scalar arrays can be converted to a scalar index`. Probabilities are exact, so `argmax(predict_proba)` gives the right labels, but code that calls `predict()` breaks. The drift metric alone would not catch this, which is why C2 checks labels separately.
- **Multiclass support is partial.** In the 3-class probe, the SVC migrator raises "supports only binary classification", and GradientBoostingClassifier returns a (500, 2) array where (500, 3) is expected.
- **The negative control works.** Perturbing the floats by 10% changes the outputs by 0.09 to 70, well above the tolerance, so a pass on C1 is not just a metric that always reads zero.
- **Pickles are worse for boosting models and noisy for the rest.** In 1.6.1, `joblib.load` fails on both GradientBoosting pickles (`Can't get attribute '__pyx_unpickle_CyHalfBinomialLoss'` / `CyHalfSquaredError`). The other 11 load with a version warning and identical outputs. The JSON route avoids the failure, but for these two versions it is not needed for the other 11 models.
- **Cost and size.** Serialization takes under 1 ms for linear and clustering models, and 0.8 s and 3.1 s for the two random forests. Their JSON files are 1.9 MB and 7.5 MB (Figure 2).
- **Scaling not measured.** Only the 1-slot reference run was made, so 2+ slots were not measured.

## 7. Images and walkthrough

Cross-version drift against the negative control for all 13 models (top of this page). A zero drift is drawn at 1e-18 so it shows on the log axis.

Serialize time (1.4.2), deserialize time (1.6.1) and JSON artifact size per model:

![Serialization cost and artifact size](assets/fig2_cost_and_size.png)

Baseline: drift after loading the 1.4.2 pickles directly in 1.6.1. Red labels mark models whose pickle could not be loaded.

![Pickle baseline](assets/fig3_pickle_control.png)

Workflow DAG and the measured 1-slot timeline:

![DAG and slot timeline](assets/dag-and-slot-timeline.png)
