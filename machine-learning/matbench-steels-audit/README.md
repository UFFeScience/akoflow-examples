# Matbench Steels five-fold prediction audit

**Hub v1:** [`akoflow://hub/publications/e56c4410-167b-4525-9dc9-15b7435493f1/versions/1`](https://hub.akoflow.com/o/akoflow/community-explorer-issue-64-matbench-steels-audit?version=1) · [publication record](./evidence/hub-publication.json).
**Run:** `community-matbench-steels-one-slot-v5` on the installed AkôFlow v1.0.45 daemon; all seven activities completed in 72.27 s.

![Archived and replayed MAE by fold](./evidence/fold-mae.png)

This workflow re-scores the archived Automatminer Express v2020 out-of-fold predictions for Matbench v0.1 `matbench_steels`. It joins the full-precision predictions to experimental yield-strength targets by canonical benchmark row ID, recomputes MAE in MPa for each of the five official test folds, and reports a training-fold-median baseline. It does not retrain a model or claim a new model-performance result.

## Sources and attribution

Alexander Dunn, Qi Wang, Alex Ganose, Daniel Dopp, and Anubhav Jain, “Benchmarking materials property prediction methods: The Matbench test set and Automatminer reference algorithm,” *npj Computational Materials* 6, 138 (2020), [doi:10.1038/s41524-020-00406-3](https://doi.org/10.1038/s41524-020-00406-3).

The Matbench software repository is MIT licensed. Matbench’s dataset documentation attributes the 312 experimental steel records to Citrine Informatics (`steel_strength`). The workflow downloads the pinned dataset only at runtime, reads target values in memory, and does not publish or commit raw records, compositions, or the full archived prediction table. It writes only the official public fold assignments, fold-level aggregate metrics, the aggregate summary, and the result figure. See [third-party notices](./THIRD_PARTY_NOTICES.md).

Inputs are pinned and checked by SHA-256:

| Input | Source pin | SHA-256 |
| --- | --- | --- |
| `matbench_steels.json.gz` | Materials Project download | `473bc4957b2ea5e6465aef84bc29bb48ac34db27d69ea4ec5f508745c6fae252` |
| Matbench v0.1 validation folds | commit `fab9b918191fc7b904f6b79042fd378387e3ba48` | `94c17bc3dac32c67d33d69289927a5fec174497e74bbc47293e23d3d147e9a6d` |
| Automatminer Express v2020 results archive | same Matbench commit | `5183c48af21875f9cba5e8b46e153ef74d22ae0a012bfadfe1203173da2f7f76` |

The pinned dataset is a JSON table with row indices 0–311. The official Matbench loader maps those rows to IDs `mb-steels-001` through `mb-steels-312`; an independent comparison of both possible offsets confirmed the one-based mapping by reproducing the published fold scores.

## Workflow

The DAG has seven activities: acquire and validate the source hashes and all 312 official IDs; score folds 0–4 independently; then aggregate. Each scorer downloads the pinned source data, calculates the benchmark MAE and training-fold-median control, and emits one aggregate JSON record. The acquisition step retains only the official fold assignment metadata so the run does not store row-level targets or prediction values.

The one-slot run finished with 7/7 activities completed. The daemon measured 72.27 s makespan, 35.38 compute seconds, and 4.94 transfer seconds. Activity timings and all CPU/memory samples are in [`evidence/run-one-slot-v5.json`](./evidence/run-one-slot-v5.json) and [`evidence/metrics/`](./evidence/metrics/). The runtime observed eight Docker-stat samples across the seven activities. CPU accumulation was 1.569 s for acquisition; short scoring and aggregation activities had zero accumulated CPU seconds in the sampled intervals. Peak observed memory was 101,827,215 bytes for acquisition and 15–17 MB for fold scoring; the aggregate sample reported zero and is not treated as a measured peak.

## Results

| Fold | Test rows | Recomputed MAE (MPa) | Archived MAE (MPa) | Absolute difference (MPa) | Train-median MAE (MPa) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 63 | 109.305823655380 | 109.305823655400 | 0.000000000020 | 235.809524 |
| 1 | 63 | 80.418814814815 | 80.418814814800 | 0.000000000015 | 208.853968 |
| 2 | 62 | 83.536013495239 | 83.536013495200 | 0.000000000039 | 210.120968 |
| 3 | 62 | 98.718615591398 | 98.718615591400 | 0.000000000002 | 238.833871 |
| 4 | 62 | 115.485095136002 | 115.485095136000 | 0.000000000002 | 201.491935 |
| Equal-weight fold mean | 312 | **97.492872538567** | **97.492872538600** | **0.000000000033** | — |

The equal-weight mean reproduces the published value to much better than the issue tolerance of `1e-6 MPa`. The pooled per-record MAE is 97.476010017391 MPa; it is reported separately because it weights the 63-row and 62-row folds by their row counts. A held-out-target perturbation changed the fold-0 MAE by `-1/63 MPa` while leaving the fold’s training median unchanged. The aggregate validator reports `passed: true`; full precision values are in [`evidence/summary.json`](./evidence/summary.json).

## Import and run

Import the versioned Hub URI in AkôFlow Desktop or use the Hub workflow import. The publication preview contained one completed execution, all seven activities, and only fold assignments, aggregate JSON results, and the figure; it contained no target or prediction table. The publication itself is complete. An anonymous clean-import execution receipt is still pending.

To register and run locally with a configured AkôFlow daemon:

```sh
cd machine-learning/matbench-steels-audit
AKOFLOW_API_TOKEN=... ./register-build.sh
AKOFLOW_API_TOKEN=... ./run.sh                 # preflight
AKOFLOW_API_TOKEN=... AKOFLOW_SUBMIT=1 ./run.sh
```

The build uses a digest-pinned Python 3.12 base image. Original data are fetched at runtime and verified before scoring. The source, build recipe, run record, result figure, aggregate JSON, and per-activity metric evidence are retained in this example.
