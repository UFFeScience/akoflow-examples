# Reading Brazil: offline re-scoring of 14 open OCR engines on Brazilian Portuguese documents (ENIAC 2026)

Hub version: `akoflow://hub/publications/6c0dade8-0073-4518-b246-77e29e746acf/versions/1` · Public page: [hub.akoflow.com](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1405-reading-brazil-ocr-ptbr?version=1)

![Degradation heatmap of 14 open OCR engines on degraded Portuguese scans](assets/fig2_degradation_heatmap.png)

## 1. Overview

Brazilian documents (filled forms, identity documents, clean prose and degraded scans) are rarely covered by OCR benchmarks, which focus on English or Chinese. Kapelinski et al. (*Reading Brazil*, ENIAC 2026) evaluated 14 open OCR engines (8 vision-language models, 5 classical pipelines and Surya) on four Brazilian Portuguese document sets and published a **run of record**: the raw engine outputs, the ground truth and the scoring code.

This workflow follows the paper's **Path A (offline re-scoring)**: it does not run the OCR engines (that needs a GPU); it re-scores the committed engine outputs on 1 CPU and checks that every number in the paper comes back. After one shared preparation step, four **independent parallel branches** run on the same pinned data:

| Branch | Upstream command | What it produces |
|---|---|---|
| `branch-reproduce` | `ocr_bench reproduce` | regenerates all 257 LaTeX result macros and the paired bootstrap tests and compares them with the committed reference |
| `branch-degradation` | `ocr_bench matrix` | NED per engine and per degradation type on the 224 degraded scans |
| `branch-tables` | `ocr_bench tables` | the paper tables (plain text and LaTeX) |
| `branch-frontier` | `ocr_bench.figure` | per-engine metrics with 95% CIs and the cost-accuracy frontier figure |

`aggregate` then runs the upstream unit-test suite and checks the acceptance criteria; `render` draws the figures and bundles the results. Metrics: **FVR** (field value recall, share of form/ID fields read exactly) and **NED** (100 x (1 - normalized edit distance), 100 = perfect).

## 2. Provenance and credits

- Scientific source: Cristhian Kapelinski et al., *Reading Brazil*, ENIAC 2026. Code and run of record: [CristhianKapelinski/ocr-ptbr-benchmark](https://github.com/CristhianKapelinski/ocr-ptbr-benchmark), **MIT license**, pinned at commit `23327eab0c1668d8380e28e1a13950bf2ad16b2d` (downloaded during the image build by [`source/fetch.py`](source/fetch.py)).
- Data: the committed run of record of that commit (7,709 files, 61.1 MB: engine outputs, ground truth and reference results). Hashes of every input file: [`results/input-manifest.csv`](results/input-manifest.csv). No document images are redistributed here.
- Workflow implementation: UFFeScience contributors, Community Explorer issue [#1405](https://github.com/UFFeScience/akoflow-community-explorer/issues/1405).

## 3. Workflow

Seven activities, each in its own container from one image built by the AkôFlow daemon from [`source/Dockerfile`](source/Dockerfile) (`source.type: build`, base `python:3.11-slim` pinned by digest, packages pinned in [`source/requirements.txt`](source/requirements.txt), upstream code pinned by commit). All steps are in [`source/study.py`](source/study.py).

```
prepare -> { branch-reproduce | branch-degradation | branch-tables | branch-frontier } -> aggregate -> render
```

## 4. Run and import

From a checkout with the AkôFlow daemon API available, [`register-build.sh`](register-build.sh) registers the build context, and [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, internet access during the image build (PyPI and GitHub), 1 logical CPU and under 100 MiB of free memory per activity. No network access is needed while the workflow runs. Expect about 32 minutes on 1 slot after the image is built (18 of them in the upstream unit tests).

## 5. Inputs and outputs

- Inputs: the pinned upstream run of record (inside the image); manifest in [`results/input-manifest.csv`](results/input-manifest.csv), configuration in [`results/benchmark-config.json`](results/benchmark-config.json).
- Scientific outputs ([`results/`](results/)): [`engine-metrics.csv`](results/engine-metrics.csv) (FVR/NED with 95% CIs and upstream median latency per engine), [`degradation-matrix.csv`](results/degradation-matrix.csv), [`consolidated_results.json`](results/consolidated_results.json), [`results_macros.generated.tex`](results/results_macros.generated.tex), [`tables.txt`](results/tables.txt), [`validation-report.json`](results/validation-report.json), logs (`reproduce.log`, `matrix.log`, `pytest.log`).
- Figures: `outputs/` (artefacts, with the full `results-bundle.tar.gz`) and [`assets/`](assets/) (gallery).
- Execution evidence: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv), all CPU/memory samples in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), run record in [`evidence/`](evidence/).

## 6. Measured results

Reference run `community-reading-brazil-one-slot-r1`: all 7 activities `completed` on 1 slot, makespan **1,889 s**.

| Criterion | Target | Observed | Result |
|---|---|---|---|
| C1 macro fidelity | all regenerated macros equal the committed reference | 257 / 257 match | pass |
| C2 paired bootstrap (B = 10,000, seed 20260609) | upstream check passes | Surya vs DeepSeek-OCR (IDs) diff +0.057, 95% CI [0.023, 0.089]; Qwen2.5-VL vs GLM-OCR (forms) diff +0.005, CI [-0.010, 0.019] includes 0, as in the paper | pass |
| C3 headline numbers | Surya IDs FVR 0.921; Qwen2.5-VL forms FVR 0.970; Qwen2.5-VL degraded NED 97.53 | 0.921; 0.970; 97.53 | pass |
| C4 upstream unit tests | all pass | 29 passed in 1,079 s | pass |
| C5 determinism | identical results on re-run | not separately re-run; C1 shows exact agreement of all 257 macros with the upstream reference | partly evaluated |
| C6 2+ slot speedup | measured | not measured (1-slot reference run only) | not measured |

Reproduced findings: Qwen2.5-VL (7B) is the most accurate on forms (FVR 0.970) and degraded scans (NED 97.53); Surya leads on identity documents (FVR 0.921); classical engines collapse on salt-and-pepper noise (Tesseract NED 0.8) and colour rotation.

| Activity | Runtime (s) | CPU s (estimate) | Peak memory (MiB) |
|---|---:|---:|---:|
| prepare | 2.4 | 1 sample only | 24.4 |
| branch-reproduce | 127.9 | 119.3 | 36.9 |
| branch-degradation | 237.0 | 225.8 | 38.5 |
| branch-tables | 238.3 | 237.0 | 36.9 |
| branch-frontier | 123.0 | 116.1 | 33.2 |
| aggregate | 1,084.2 | 1,080.5 | 78.8 |
| render | 5.3 | 1 sample only | 29.1 |

Limitations:
- Path A only: the OCR engines themselves are not executed (GPU needed); latencies in `engine-metrics.csv` are the upstream measurements, not ours.
- 2+ slot scaling was not measured; the four branches ran one after another on one slot.
- `prepare` and `render` are shorter than the daemon sampling interval and have one CPU/memory sample, reported with a CPU estimate of 0, which is a sampling artefact. All samples are in [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv) as observed.

## 7. Images and walkthrough

![Degradation heatmap](assets/fig2_degradation_heatmap.png)

NED per engine and degradation type on the 224 degraded Portuguese scans: most VLMs stay above 85 on most types, while classical pipelines fail on salt-and-pepper noise and colour rotation.

![Engine accuracy profile](assets/fig3_engine_accuracy_profile.png)

Forms FVR, IDs FVR, clean-prose NED and degraded NED per engine (missing bar = not evaluated upstream).

![Cost-accuracy frontier](assets/fig1_cost_accuracy_frontier.png)

The upstream cost-accuracy figure regenerated from the run of record: accuracy against local inference cost for the 14 engines.

![Workflow DAG and measured one-slot timeline](assets/dag-and-slot-timeline.png)

The DAG with its four independent branches, and the measured 1-slot timeline of run `community-reading-brazil-one-slot-r1` (2-slot run not measured).
