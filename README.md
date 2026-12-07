# AkôFlow examples

Local runnable examples for [AkôFlow](https://github.com/UFFeScience/akoflow), with the same activity DAGs used in Desktop and in the project documentation.

The catalog contains 27 small CPU workloads, the full 58-activity Montage 050d scientific workflow, three OpenOil ensembles with 8, 16 and 32 members, an eleven-activity USGS Earthquake workflow, a five-activity SRA Search workflow, a fourteen-activity E. coli Variant Calling workflow, and a twelve-activity Orcasound hydrophone-audio workflow processing complete real observations. Each example includes input data, a pinned image carrying that data, or a verified acquisition manifest, a preparation command, a local runner, a validator, and local daemon infrastructure. Current Desktop captures are in each bundle's `screenshots/current/`, with their exact run and image identified in its manifest.

## Clone once and run a local example

Install Go and Python 3.12+. Blender, Earthquake, SRA Search, Variant Calling, Orcasound, Montage and OpenOil also require Docker; Montage requires linux/amd64 support. Preparation downloads the Go YAML module and the pinned packages required by that example. Workloads then run on local input data. The small examples perform real computation; their teaching profiles do not require cloud credentials, hosted LLMs, or GPU hardware.

```sh
git clone https://github.com/UFFeScience/akoflow-examples.git
cd akoflow-examples
```

Each command below starts from the repository root and keeps your shell in that directory:

| Example | Local command (from the repository root) |
| --- | --- |
| [OpenDroneMap split/merge](scientific-workflows/opendronemap/README.md) | `(cd scientific-workflows/opendronemap && ./prepare.sh && ./run.sh)` |
| [TRP — TCGA-BRCA microRNA networks](scientific-workflows/trp/README.md) | `(cd scientific-workflows/trp && ./prepare.sh && ./run.sh)` |
| [USGS Earthquake](scientific-workflows/earthquake/README.md) | `(cd scientific-workflows/earthquake && ./prepare.sh && ./run.sh)` |
| [SRA Search — crAssphage Screening](scientific-workflows/sra-search/README.md) | `(cd scientific-workflows/sra-search && ./prepare.sh && ./run.sh)` |
| [Variant Calling — E. coli Genome Comparison](scientific-workflows/variant-calling/README.md) | `(cd scientific-workflows/variant-calling && ./prepare.sh && ./run.sh)` |
| [Orcasound — Hydrophone Audio and Orca Call Candidates](scientific-workflows/orcasound/README.md) | `(cd scientific-workflows/orcasound && ./prepare.sh && ./run.sh)` |
| [SOMOSPIE — Soil Moisture Inference](scientific-workflows/somospie/README.md) | `(cd scientific-workflows/somospie && ./prepare.sh && ./run.sh)` |
| [RNA-seq — Transcript Abundance and Quality Control](scientific-workflows/rnaseq/README.md) | `(cd scientific-workflows/rnaseq && ./prepare.sh && ./run.sh)` |
| [Sarek — Regional Germline Variant Calling](scientific-workflows/sarek/README.md) | `(cd scientific-workflows/sarek && ./prepare.sh && ./run.sh)` |
| [PyCBC / LIGO — Gravitational-Wave Matched Filtering](scientific-workflows/pycbc/README.md) | `(cd scientific-workflows/pycbc && ./prepare.sh && ./run.sh)` |
| [Montage 050 — Astronomical Image Mosaicking](scientific-workflows/montage-050/README.md) | `(cd scientific-workflows/montage-050 && ./prepare.sh && ./run.sh)` |
| [OpenOil ensemble — 8 members](scientific-workflows/openoil-ensemble-08/README.md) | `(cd scientific-workflows/openoil-ensemble-08 && ./prepare.sh && ./run.sh)` |
| [OpenOil ensemble — 16 members](scientific-workflows/openoil-ensemble-16/README.md) | `(cd scientific-workflows/openoil-ensemble-16 && ./prepare.sh && ./run.sh)` |
| [OpenOil ensemble — 32 members](scientific-workflows/openoil-ensemble-32/README.md) | `(cd scientific-workflows/openoil-ensemble-32 && ./prepare.sh && ./run.sh)` |
| [AI Assisted Analysis](scientific-ai/ai-assisted-analysis/README.md) | `(cd scientific-ai/ai-assisted-analysis && ./prepare.sh && ./run.sh)` |
| [Experiment Feedback Loop](scientific-ai/experiment-feedback-loop/README.md) | `(cd scientific-ai/experiment-feedback-loop && ./prepare.sh && ./run.sh)` |
| [Surrogate Model](scientific-ai/surrogate-model/README.md) | `(cd scientific-ai/surrogate-model && ./prepare.sh && ./run.sh)` |
| [Anomaly Detection](machine-learning/anomaly-detection/README.md) | `(cd machine-learning/anomaly-detection && ./prepare.sh && ./run.sh)` |
| [Batch Inference](machine-learning/batch-inference/README.md) | `(cd machine-learning/batch-inference && ./prepare.sh && ./run.sh)` |
| [Computer Vision](machine-learning/computer-vision/README.md) | `(cd machine-learning/computer-vision && ./prepare.sh && ./run.sh)` |
| [Hyperparameter Search](machine-learning/hyperparameter-search/README.md) | `(cd machine-learning/hyperparameter-search && ./prepare.sh && ./run.sh)` |
| [Inference Benchmark](machine-learning/inference-benchmark/README.md) | `(cd machine-learning/inference-benchmark && ./prepare.sh && ./run.sh)` |
| [Infrastructure Selection](machine-learning/infrastructure-selection/README.md) | `(cd machine-learning/infrastructure-selection && ./prepare.sh && ./run.sh)` |
| [LoRA Fine Tuning](machine-learning/lora-fine-tuning/README.md) | `(cd machine-learning/lora-fine-tuning && ./prepare.sh && ./run.sh)` |
| [Model Comparison](machine-learning/model-comparison/README.md) | `(cd machine-learning/model-comparison && ./prepare.sh && ./run.sh)` |
| [Model Conversion](machine-learning/model-conversion/README.md) | `(cd machine-learning/model-conversion && ./prepare.sh && ./run.sh)` |
| [Model Distillation](machine-learning/model-distillation/README.md) | `(cd machine-learning/model-distillation && ./prepare.sh && ./run.sh)` |
| [Model Ensemble](machine-learning/model-ensemble/README.md) | `(cd machine-learning/model-ensemble && ./prepare.sh && ./run.sh)` |
| [Training with MLflow](machine-learning/training-with-mlflow/README.md) | `(cd machine-learning/training-with-mlflow && ./prepare.sh && ./run.sh)` |
| [Audio Transcription](generative-ai/audio-transcription/README.md) | `(cd generative-ai/audio-transcription && ./prepare.sh && ./run.sh)` |
| [Document Extraction](generative-ai/document-extraction/README.md) | `(cd generative-ai/document-extraction && ./prepare.sh && ./run.sh)` |
| [RAG Pipeline](generative-ai/local-rag/README.md) | `(cd generative-ai/local-rag && ./prepare.sh && ./run.sh)` |
| [RAG Indexing](generative-ai/rag-indexing/README.md) | `(cd generative-ai/rag-indexing && ./prepare.sh && ./run.sh)` |
| [Synthetic Dataset](generative-ai/synthetic-dataset/README.md) | `(cd generative-ai/synthetic-dataset && ./prepare.sh && ./run.sh)` |
| [AI Video Studio](generative-ai/video-studio/README.md) | `(cd generative-ai/video-studio && ./prepare.sh && ./run.sh)` |
| [Bounded Agent](agentic-workflows/bounded-agent/README.md) | `(cd agentic-workflows/bounded-agent && ./prepare.sh && ./run.sh)` |
| [Multi-Agent Review](agentic-workflows/multi-agent-review/README.md) | `(cd agentic-workflows/multi-agent-review && ./prepare.sh && ./run.sh)` |
| [Supervised Tool Loop](agentic-workflows/supervised-tool-loop/README.md) | `(cd agentic-workflows/supervised-tool-loop && ./prepare.sh && ./run.sh)` |
| [Document Intelligence](document-ai/document-intelligence/README.md) | `(cd document-ai/document-intelligence && ./prepare.sh && ./run.sh)` |
| [Video Intelligence](media/video-intelligence/README.md) | `(cd media/video-intelligence && ./prepare.sh && ./run.sh)` |
| [Blender Render Farm](rendering/blender-render-farm/README.md) | `(cd rendering/blender-render-farm && ./prepare.sh && ./run.sh)` |

The standalone command writes `outputs/manifest.json`, `outputs/dag-validation.json`, and `outputs/stage-<activity>.json`. Independent activities become ready after their own dependencies complete; the local runner enforces a bounded number of concurrent processes. A failed stage prevents a successful final manifest.

## Run the same DAG through the daemon

Start a local AkôFlow daemon with Docker available and configure `AKOFLOW_API_TOKEN` in your shell. For example:

```sh
go run ./tools/daemon-local -example machine-learning/training-with-mlflow
```

This validates Docker through the daemon API, builds the declared OCI image, registers local-only infrastructure and the workflow, imports a plan, and submits a real run. The daemon performs execution and artifact transfers; the renderer never runs connectivity checks, shell commands, or Docker. The command records the exact projection in `evidence/daemon-run.json` and prints the run ID for inspection in Desktop.

For the full long-running scientific example, submit and leave the daemon in charge:

```sh
go run ./tools/daemon-local -example scientific-workflows/montage-050 -wait=false
```

## Workload scope

The local profiles are explicit about their inputs and algorithms. They include numerical integration and regression, a tiny rank-one adapter, geometric image classification, real ONNX and TorchScript export, schema-based generation, a tone-vocabulary audio recognizer, pixel-template OCR, and bounded deterministic tool agents. Infrastructure comparisons separate CPU measurements from declared placement assumptions. The MLflow example uses the actual SDK and a local SQLite tracking store.

Montage preserves all 58 original native commands and 138 named file handoffs from the pinned 050d image. It is not a timing simulation and can take substantially longer than the small profiles. Its CI preparation check verifies the source and image contract without claiming full mosaic completion.

## Repository layout

- `scientific-workflows/` and `scientific-ai/`: astronomical mosaics, oil-spill ensembles, numerical experiments, and learned scientific surrogates.
- `machine-learning/`, `generative-ai/`, `document-ai/`, `media/`, `rendering/`, and `agentic-workflows/`: local domain examples.
- `workloads/`: canonical implementations for the 22 small pattern workloads; `go run ./tools/materialize` generates their standalone source bundles.
- `tools/`: Go runners, catalog discovery, infrastructure generation, documentation export, and validators.
- `simulation/`, `local/`, `kind/`, `slurm/`, `real/`, `connections/`, `onboarding/`, `server-instance/`, and `experiments/`: additional infrastructure and experiment bundles.

The [showcase standard](SHOWCASE_STANDARD.md) defines offline workload execution, real computation, observable activities, and artifact validation. Product documentation is published at [akoflow.com](https://akoflow.com).

## Continuous integration

The example files live in this repository, while the reusable CI implementation
is maintained in `UFFeScience/akoflow/.github/workflows/examples-ci.yml`. The
small workflow in this repository passes the exact pull-request or `main`
commit to that central workflow. Runnable showcases are discovered from their
`docker/Dockerfile` and executable `run.sh`; adding a showcase does not require
editing a duplicated matrix.

Automatic PR and push runs select only showcases whose own directories changed.
A PR compares against its merge base; a push compares against the previous commit
of that push, including every commit in a multi-commit push. Changes outside the
showcase directories run the shared tooling checks without executing workloads
or rebuilding images. Renames include both affected directories; removed showcases
are skipped. Superseded runs of the same PR are cancelled.

Use **Actions → Example checks → Run workflow → all_examples** for an explicit
full-catalog run. Without that option, a manual run selects changes in the latest
commit. The reusable workflow also accepts `examples_base_ref` to select another
comparison range.

After a push to `main`, CI publishes only the selected validated showcase images to GHCR and
notifies the AkôFlow documentation workflow. Configure the repository secret
`AKOFLOW_DOCS_DISPATCH_TOKEN` with access to dispatch workflows in
`UFFeScience/akoflow`. If the secret is temporarily unavailable, the daily
documentation reconciliation still checks out this repository and validates
all referenced example files.

## BreSci scientific reproducibility studies

These seven examples adapt studies from the **Brazilian e-Science Workshop (BreSci), 2024–2026**, co-located with SBBD. Each README credits the original authors, links the paper and original data/code, describes the exact reproduced scope and protocol adaptations, and embeds actual result figures plus an observed native execution timeline. Input SHA-256 receipts, completed daemon evidence and independent artifact validators accompany each bundle.

| Workflow | Original conference / paper | Native activities | Visual results |
| --- | --- | --- | --- |
| [UniTED — labeled time-series event detection](scientific-workflows/united/README.md) | [BreSci 2025](https://sol.sbc.org.br/index.php/bresci/article/view/36901) | 10 | [Figures](scientific-workflows/united/screenshots/current/) |
| [Estrada Real — informed search on a curated historical graph](scientific-workflows/estrada-real/README.md) | [BreSci 2026](https://sol.sbc.org.br/index.php/bresci/article/view/44084) | 11 | [Figures](scientific-workflows/estrada-real/screenshots/current/) |
| [SQLSIM — analytical similarity queries in PostgreSQL](scientific-workflows/sqlsim/README.md) | [BreSci 2024](https://sol.sbc.org.br/index.php/bresci/article/view/30580) | 4 | [Figures](scientific-workflows/sqlsim/screenshots/current/) |
| [Eidolon — reproducible scientific data collections](scientific-workflows/eidolon/README.md) | [BreSci 2026](https://sol.sbc.org.br/index.php/bresci/article/view/44071) | 8 | [Figures](scientific-workflows/eidolon/screenshots/current/) |
| [INMET — São Paulo meteorological observations, 2013–2022](scientific-workflows/inmet/README.md) | [BreSci 2025](https://sol.sbc.org.br/index.php/bresci/article/view/36912) | 16 | [Figures](scientific-workflows/inmet/screenshots/current/) |
| [MAFAULDA — rotating-machinery faults and TinyML quantization](scientific-workflows/mafaulda-tinyml/README.md) | [BreSci 2026](https://sol.sbc.org.br/index.php/bresci/article/view/44074) | 22 | [Figures](scientific-workflows/mafaulda-tinyml/screenshots/current/) |
| [TPC-H Q1 — MongoDB embedding versus PostgreSQL reproducibility audit](scientific-workflows/tpch-databases/README.md) | [BreSci 2024](https://sol.sbc.org.br/index.php/bresci/article/view/30582) | 10 | [Figures](scientific-workflows/tpch-databases/screenshots/current/) |

Start from any linked bundle and run `./prepare.sh && ./run.sh`. Preparation acquires original inputs; computation executes offline. Native daemon execution instructions are in each README. Complete original inputs are used within each explicitly selected scope; the MAFAULDA portable profile and TPC-H Q1 audit do not claim whole-paper reproduction. Measured overlap demonstrates actual parallel execution, without assuming a speedup over a sequential baseline.

The Estrada Real search stage reproduces all **3,715** reported Greedy divergences; Eidolon's three rebuilt full R collections match the pinned published references. The database example preserves and exposes the different Q1 date cutoffs in the original code before testing an explicitly aligned variant.

BreSci Hub discovery tags: `bresci`, `bresci-2024`, `bresci-2025`, and `bresci-2026`. Each publication retains its original conference/year and scientific author attribution.

## Ecology

- [Frogwatch occupancy](ecology/frogwatch-occupancy-2002/README.md) — two-species Maryland wetland occupancy estimates under imperfect detection.
