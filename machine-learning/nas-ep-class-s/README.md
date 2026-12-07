# NAS EP Class S smoke verification

**Issue:** [Community Explorer #85](https://github.com/UFFeScience/akoflow-community-explorer/issues/85)  
**Run:** `community-nas-ep-class-s-v10-run`, one of one activity completed on the installed AkôFlow v1.0.45 daemon.  
**Profile:** NASA NPB 3.4.4 EP Class S (`m=24`, 2^24 attempted pairs), optional quick smoke profile. This does not satisfy the issue's Class A, multi-activity scaling, or overlap acceptance gates.

The original NPB numerical source is preserved in the pinned NASA archive, SHA-256 `1ae219398e02a0a79ad51b7460fcffbf7b5df83a69d5d3a9dc2d8acf523549`. The official Class S verifier passed: 13,176,389 accepted pairs; `Sx=1.051299420395299e7`; `Sy=1.051517131857480e7`. Build settings were gfortran 12.2, `-O2 -fopenmp`; archive and binary hashes and the full verifier log are retained below.

## Reproduce

```sh
cd machine-learning/nas-ep-class-s
AKOFLOW_API_TOKEN="$TOKEN" ./register-build.sh
AKOFLOW_API_TOKEN="$TOKEN" ./run.sh
AKOFLOW_API_TOKEN="$TOKEN" AKOFLOW_SUBMIT=1 ./run.sh
```

## Evidence

- `evidence/execution-run.json`: daemon run, activity timing, Docker environment, and observations.
- `evidence/verification.json` and `evidence/npb-class-s.log`: official verification results.
- `evidence/build-registration.json`, `evidence/preflight.json`: build and execution preparation receipts.
- `evidence/hub-publication.json` and `evidence/hub-preview.json`: public publication receipt and reviewed preview.

The activity is too brief for meaningful CPU/memory time series: the daemon reports zero CPU seconds at its current measurement precision. It does report the host Docker environment snapshot. No detailed CPU or memory series are claimed for this run.
