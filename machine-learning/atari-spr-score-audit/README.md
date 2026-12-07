# Atari SPR human-normalized score audit

**Hub v1:** [`akoflow://hub/publications/49c3cc34-9706-4e79-ad04-f87892a68908/versions/1`](https://hub.akoflow.com/o/akoflow/community-explorer-issue-70-atari-spr-score-audit?version=1) · [publication receipt](./evidence/hub-publication.json)  
**Issue:** [Community Explorer #70](https://github.com/UFFeScience/akoflow-examples/issues/70)  
**Run:** `community-atari-spr-one-slot-v1`, completed 5/5 activities on the installed AkôFlow v1.0.45 daemon.  
**Source:** Schwarzer et al., “Data-Efficient Reinforcement Learning with Self-Predictive Representations,” ICLR 2021, [official PDF](https://openreview.net/pdf?id=uCQfPZwRaUu), Table 4.

![Computed Atari human-normalized scores](./outputs/scores.svg)

This compact deterministic audit transcribes the 26 printed Table 4 rows and calculates HNS as `(method score − random score) / (human score − random score)` for DrQ, SPR without augmentation, and SPR. It calculates per-game values, mean, median, and 26 leave-one-game-out mean/median pairs for each method. It does not download ROMs, train agents, or run game environments.

## Reproduction

```sh
cd machine-learning/atari-spr-score-audit
AKOFLOW_API_TOKEN=... ./register-build.sh
AKOFLOW_API_TOKEN=... ./run.sh
AKOFLOW_API_TOKEN=... AKOFLOW_SUBMIT=1 ./run.sh
```

The Docker base image is pinned by digest and the workflow uses Python's standard library. The Hub workflow has five activities: prepare the printed table, calculate each of the three methods independently, then aggregate, validate, and render the result. The measured daemon run and its activity/resource metrics are in [`evidence/run-one-slot-v1.json`](./evidence/run-one-slot-v1.json); aggregate values are in [`outputs/summary.json`](./outputs/summary.json). The public v1 includes these six output references and the five sampled activity resource series, reviewed in [`evidence/hub-preview.json`](./evidence/hub-preview.json).

## Results

| Method | Mean HNS | Table 1 mean | Median HNS | Table 1 median | Within 0.002 |
| --- | ---: | ---: | ---: | ---: | --- |
| SPR | 0.703436 | 0.704 | 0.415312 | 0.415 | Yes |
| SPR (no augmentation) | 0.462645 | 0.463 | 0.306741 | 0.307 | Yes |
| DrQ | 0.357314 | 0.357 | 0.267557 | 0.268 | Yes |

All 26 denominators are nonzero. Independent recomputation matched each branch's mean and median within `1e-10`; all three published Table 1 comparisons are within `0.002`. The random-to-zero, human-to-one, and affine-invariance controls passed. The printed Table 4 scores are rounded to one decimal and are not the underlying seed-level results; the audit compares them to Table 1 within its stated tolerance and makes no seed-level uncertainty claim.

## Source note and attribution

The public PDF's indexed official text was used to verify the one-decimal Table 4 transcription. A direct PDF download from OpenReview returned HTTP 403 from this environment, so no PDF hash is claimed; this limitation is recorded in [`evidence/source-manifest.json`](./evidence/source-manifest.json). The paper and underlying Atari benchmark are attributed to their authors; this workflow redistributes only the compact printed score table and derived aggregates.
