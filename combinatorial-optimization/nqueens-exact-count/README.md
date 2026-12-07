# N-Queens exact search and load-balance profiling

**Issue:** [Community Explorer #86](https://github.com/UFFeScience/akoflow-community-explorer/issues/86)  
**Current checkpoint:** public v1 imported and replayed on a clean AkôFlow daemon built from source `ca7cc4e6b71036257cd0d5534cc980227a0da7fe`. The clean N=14 run completed 1/1 activity and reproduced 365,596 solutions and 27,358,552 visited nodes; the N=4 control returned 2. The N=16/N=17, 128-subtree policy comparison and scaling campaign remain in progress.

![Exact N-Queens counts from the clean public-URI replay](assets/nqueens-clean-n14-counts.png)

*The bar heights use a logarithmic scale; labels show the exact N=4 control and N=14 primary counts reported by `nqueens-clean-main-ca7cc4e-n14`.*

## Scientific context

Helbecque, Krishnasamy, Melab and Bouvry study GPU-accelerated exact tree search instantiated on N-Queens in [their 2024 IPDPSW paper](https://doi.org/10.1109/IPDPSW63119.2024.00156). This CPU workflow is a scheduling adaptation; it does not reproduce or compare their GPU timings. The author's public code repository is pinned at commit [`50cefc604647cadb89d611189df31daa76a4ad5c`](https://github.com/Guillaume-Helbecque/GPU-accelerated-tree-search-Chapel/tree/50cefc604647cadb89d611189df31daa76a4ad5c), with its BSD-3-Clause license retained in `source/AUTHOR-CODE-LICENSE.txt`.

## Public URI and clean replay

The starting public workflow is [`akoflow://hub/publications/fe3b1172-d045-4b5d-8ea3-cf46f63758ea/versions/1`](https://hub.akoflow.com/o/akoflow/community-explorer-issue-86-nqueens-exact-count?version=1). A disposable daemon with empty state and workspaces, no Hub connection, and a fresh BuildKit cache imported only that URI. The old workflow image was removed before preflight. AkôFlow reported `Build required`, reconstructed the image from the embedded context in 48.12 s, and completed the run. The anonymous publication and result pages returned HTTP 200.

- N=14 exact total: 365,596 solutions; 27,358,552 visited nodes.
- N=4 exact control: 2 solutions.
- Clean run: `nqueens-clean-main-ca7cc4e-n14`, one completed activity.
- The result was written to stdout by the imported v1; the daemon recorded zero output files. The full execution record, imported definition with embedded build context, and preflight are preserved under `evidence/`.

The workflow source recovered from the public URI and its Dockerfile are retained in `source/`. The clean import verification does not use these checkout files as inputs.

## Acceptance still in progress

The issue's primary N=17 result is 95,815,104 solutions. N=14 and N=16 are correctness and sizing controls. The full workflow will freeze a legal three-row frontier, split all prefixes across two 128-group policies (lexical and bounded-lookahead-balanced), compare exact per-prefix counts and visited nodes, and measure 1- and 2-slot runs supported by this host. Higher slot counts will be reported only if the machine can support them. A result-bearing image and measured run timeline will accompany the completed publication.

## Evidence files

- `outputs/clean-run-summary.json` — exact values parsed from the clean run log and provenance hashes.
- `evidence/clean-run.json` — daemon run, activity, timing, output registry and environment observation.
- `evidence/clean-uri-import.json` — URI import response, including the embedded recipe and context archive.
- `evidence/clean-preflight.json` — `Build required` evidence from the empty BuildKit cache.
- `evidence/runtime-main.json` — source SHA and compiled daemon/CLI fingerprints for this cycle.
