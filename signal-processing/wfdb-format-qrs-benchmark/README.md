# WFDB signal-format fidelity and XQRS vs GQRS QRS detection on synthetic ECG records

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1386-wfdb-format-qrs-benchmark?version=1) · `akoflow://hub/publications/38e657e3-17e1-4b75-8038-91287c21d0c1/versions/1`

## 1. Overview

An electrocardiogram (ECG) is stored by PhysioNet's WFDB toolchain as a header file plus a signal file, in one of several packed integer formats, together with an annotation file that marks each heartbeat. Two questions matter before trusting such files: does a write-then-read cycle give back exactly the same numbers, and how well do the library's two automatic QRS detectors (the QRS complex is the sharp spike of each heartbeat) find the beats?

This workflow generates eight seeded two-channel synthetic ECG records with known beat positions, writes them in WFDB formats 16, 212 (packed 12-bit) and 24, reads them back, and compares the samples. It also runs `XQRS` and `gqrs_detect` from `wfdb.processing` on every record and scores them against the known beats with the library's own `compare_annotations`, at three noise levels. You can see the sensitivity (share of true beats found) and positive predictivity (share of detections that are true beats) per noise level, an overlay of detections on a noisy trace, and the measured one-slot and two-slot timelines.

The data are **synthetic**: Gaussian-wave heartbeats on a 72 bpm base rhythm with 20 ms beat-to-beat jitter. They contain no arrhythmias and no real recording artifacts, so the numbers are software checks, not clinical evidence.

## 2. Provenance and credits

The scientific source is the PhysioNet resource: Ary L. Goldberger, Luis A. N. Amaral, Leon Glass, Jeffrey M. Hausdorff, Plamen Ch. Ivanov, Roger G. Mark, Joseph E. Mietus, George B. Moody, Chung-Kang Peng and H. Eugene Stanley, “PhysioBank, PhysioToolkit, and PhysioNet: Components of a New Research Resource for Complex Physiologic Signals,” *Circulation* 101(23), e215–e220 (2000), [doi:10.1161/01.CIR.101.23.e215](https://doi.org/10.1161/01.CIR.101.23.e215). Software: [MIT-LCP/wfdb-python](https://github.com/MIT-LCP/wfdb-python), release 6.2.0 (tag commit `1f6e3c9bca1633674e39bc4af48cfe499c5dab4e`, per the issue). The paper describes the PhysioNet resource, not these detectors, so this is a **method adaptation**, not a reproduction of a figure of the paper.

Licenses and terms: `wfdb` 6.2.0 is MIT-licensed. The image installs that exact wheel, checked against SHA-256 `90cac983…3a48` (from the PyPI JSON API as listed in the issue), then its dependencies from PyPI at the versions frozen in the image (`/opt/pip-freeze.txt`): numpy 2.4.6, scipy 1.17.1, pandas 3.1.2, matplotlib 3.11.2 and others, each under its own license. The generated records, tables and figures contain no third-party data; no PhysioNet database is downloaded.

Issue: [UFFeScience/akoflow-community-explorer#1386](https://github.com/UFFeScience/akoflow-community-explorer/issues/1386).

## 3. Workflow

Six activities form three independent branches after the data are generated:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes 8 records (360 Hz, 120 s, 2 channels, seed 20261210) and their reference beat annotations in format 16; records the digital-signal SHA-256 of each. |
| `xqrs` | `generate` | Runs `wfdb.processing.XQRS` on channel 0 of every record. |
| `gqrs` | `generate` | Runs `wfdb.processing.gqrs_detect` on channel 0 of every record. |
| `roundtrip` | `generate` | Writes each record in formats 16, 212 and 24, reads it back and compares digital and physical values; also re-reads an annotation file. |
| `aggregate` | `generate` and the three branches | Scores both detectors with `compare_annotations` (150 ms tolerance, first 10 s excluded as the detectors' learning period), summarizes by noise level and draws the overview figure. |
| `validate` | all upstream results | Evaluates the five pre-declared checks and re-emits every result file in one archive, because intermediate workspaces are released after use. |

`xqrs`, `gqrs` and `roundtrip` are independent and can run concurrently. Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access at run time or Hub credentials. The noise levels are white-noise standard deviations of 0.01 mV (3 records), 0.08 mV (2 records) and 0.20 mV (3 records), plus a 0.1 mV baseline wander at 0.3 Hz. These generator settings, the 10 s learning period and the tolerance were fixed after a pilot in a throwaway container and before the measured runs.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/38e657e3-17e1-4b75-8038-91287c21d0c1/versions/1`. The image is rebuilt from the embedded recipe: a digest-pinned `python:3.11-slim-bookworm` base and the pinned `wfdb` wheel ([`source/Dockerfile`](source/Dockerfile)). The build takes under a minute. Use the 1-slot plan as the reference and the 2-slot plan to place `gqrs` and `roundtrip` on a second slot.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit and `AKOFLOW_PROFILE=two-slot` for the 2-slot plan. Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 2 logical CPUs, about 1 GiB of free memory per concurrent activity and about 1 GiB of free disk for the image.

## 5. Inputs and outputs

Inputs: none to download; the records are generated in the first activity from a fixed seed. Per-record digests are in [`results/records.csv`](results/records.csv) and the generator settings in [`results/generator.json`](results/generator.json).

Outputs: [`results/`](results/) holds the detections, the per-record scores ([`detector-scores.csv`](results/detector-scores.csv)), the summary by noise level, the round-trip table, the validation report and the determinism comparison. `outputs/results-bundle.tar.gz` is the archive produced by the run; the figures are in [`assets/`](assets/) and `outputs/`. [`results/determinism.csv`](results/determinism.csv) compares result checksums between the two independent runs.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-wfdb-one-slot-r1` (6 of 6 activities completed, makespan 91.8 s) and `community-wfdb-two-slot-r1` (6 of 6 completed, makespan 75.0 s). The 1-slot run is the reference and the published one. There were no failed attempts.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)): **all 5 checks of the in-workflow validation passed, and the cross-run determinism check passed (8 of 8 result checksums identical).** Not all of the issue's wording could be applied literally; see the limitations.

| Result | Value |
| --- | --- |
| Round trip, formats 16 / 212 / 24 | 0 differing samples and 0 ADC units maximum error in all 8 records, for every format |
| Maximum physical error after round trip | 0 mV, against a quantization step of 0.005 mV (1 / 200) |
| Annotation read-back | Exactly the written beat count in all 8 records |
| XQRS, clean / moderate / high noise | sensitivity 1.000 / 1.000 / 1.000, positive predictivity 1.000 / 1.000 / 1.000 |
| GQRS, clean / moderate / high noise | sensitivity 1.000 / 1.000 / 0.995; positive predictivity 1.000 / 1.000 / 0.945 (F1 0.969 at high noise: 392 true positives, 23 false positives, 2 missed beats) |
| Mean heart-rate error on clean records | XQRS 0.000 bpm, GQRS at most 0.022 bpm (limit 1.0) |
| 1-slot vs 2-slot | all 8 result files byte-identical |

The two detectors differ only at the highest noise level, where GQRS adds false detections while XQRS finds every beat in this synthetic set. With 8 records of one beat shape, this is a software behaviour check and says nothing about performance on real recordings.

Parallel execution: in the 2-slot run, `xqrs` (14.4 to 19.8 s) and `gqrs` (14.5 to 20.9 s) overlapped for 5.3 s, and `roundtrip` ran on the second slot after `gqrs`. The makespan was 75.0 s versus 91.8 s with one slot, a ratio of 1.22 from a single run of each. Most of each run is container preparation between 3 to 7 s activities, so the ratio describes this host and workload only.

Resources: each activity is short and has a single Docker statistics sample, so CPU seconds are recorded as 0, meaning too short to estimate, and are not used. Observed memory values were 17.8 to 65.1 MiB; these are observed samples, not true peaks. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Limitations and deviations from the issue:

- The 212 format round trip was exact here because the generated digital values fit in 12 bits (the largest magnitude is about 240 ADC units at 200 units per mV); no case near the 12-bit limit was tested.
- Physical error is computed against the digital samples divided by the gain, so it checks the digital-to-physical conversion, not an independent analogue source.
- The issue's criterion 5 (identical metrics for 1 and 2 slots, difference at most 1e-12) is evaluated outside the workflow by comparing checksums of the result files, which differ by exactly 0.
- Only one run per profile was made. Detection scoring excludes the first 10 s of each record.

## 7. Images and walkthrough

![Detection F1 versus noise, a detection overlay and the round-trip error](assets/wfdb-benchmark-overview.png)

Left: F1 of each detector at the three noise levels (white-noise standard deviation 0.01, 0.08 and 0.20 mV). Middle: an 8 s window of the noisiest kind of record (`rec06`) with the reference beats as black dots and each detector's detections as triangles above the trace. Right: the maximum physical round-trip error per record for each format against the quantization step; all are zero. The signal is synthetic.

![Workflow DAG and measured 1-slot and 2-slot timelines](assets/dag-and-slot-timeline.png)

The DAG and the measured timelines of the two daemon runs. All figures come from the measured runs; none is illustrative.
