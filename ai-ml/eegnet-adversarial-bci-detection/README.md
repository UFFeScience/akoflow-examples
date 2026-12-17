# EEGNet adversarial robustness and classical detectors on BCI Competition IV 2a

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1395-eegnet-adversarial-bci-detection?version=1) · `akoflow://hub/publications/7d280518-bcad-4dfe-af5b-7a9805e0fda4/versions/1`

## 1. Overview

A Brain-Computer Interface (BCI) turns brain signals into commands. This workflow asks two questions about a motor-imagery BCI classifier (**EEGNetv4**) trained on real EEG from **BCI Competition IV 2a** (`BNCI2014_001`, subjects 1 and 2, four imagined movements: left hand, right hand, feet, tongue):

- **Robustness:** how much accuracy is lost when the input is changed by tiny, deliberately crafted noise (white-box adversarial attacks: **FGSM** at four budgets, **PGD**, **DeepFool** and **Carlini-Wagner (CW)**)?
- **Detection:** can simple classical classifiers (**RandomForest**, **SVM**, **KNN**) tell clean EEG epochs from attacked ones, using only the per-channel mean of each epoch?

All EEG data are **real, public recordings** downloaded through MOABB at run time; no synthetic data is used. The page shows the robustness curve, the detection heatmap, an example clean vs attacked EEG trace and the measured 1-slot timeline; all tables are downloadable CSV files.

## 2. Provenance and credits

Beatriz C. da Costa, André Riker, Roger Immich and Bruno L. Dalmazo, “Evaluating Robustness and Detection of Adversarial Attacks in EEG-Based Brain-Computer Interfaces,” *Proceedings of the XXII Simpósio Brasileiro de Sistemas de Informação (SBSI 2026)*, SBC, pp. 292–309. DOI [10.5753/sbsi.2026.248345](https://doi.org/10.5753/sbsi.2026.248345). Authors from FURG, UFPA and UFRN (Brazil).

Code: [BeahIF/eeg-adversarial-attacks-sbseg2025](https://github.com/BeahIF/eeg-adversarial-attacks-sbseg2025) at commit `0daa3afac6fa770ac661d334db875cedb83594b2`, MIT License (© 2025 Beatriz Costa). The workflow script [`source/study.py`](source/study.py) re-implements the upstream pipeline in one file.

Data: BCI Competition IV 2a (`BNCI2014_001`), 22 EEG channels at 250 Hz, distributed for academic research by BNCI Horizon 2020 and fetched with MOABB. The raw files are **not redistributed** here; they are downloaded by the `prepare-data` activity. The run did not keep a copy of the dataset manifest (array hashes), because intermediate workspaces are released after the run; this is a declared provenance limitation.

What was adapted, as proposed in the issue:

- **Checkpoint fix:** the upstream `main.py` loads a whole model and then a `state_dict` into it; here the `state_dict` is loaded cleanly into a freshly built `EEGNetv4`.
- **Detector fix:** upstream fits and scores the detectors on the same samples (in-sample). Here each detector uses a stratified 80/20 holdout (`seed = 42`), per attack.
- **CPU budget:** subjects 1 and 2 only; CW uses `steps = 50` (upstream 100).
- **Versions:** MOABB 1.1.1 instead of 1.2.0 and NumPy 1.26.4 instead of 1.24.4 (needed for a consistent install on Python 3.10). Early stopping patience is 10 epochs instead of 5; it did not trigger (all 40 epochs ran).
- Inputs are standardised per channel, clipped to ±5 standard deviations and scaled to `[0, 1]`, so the attack budgets `ε` are in that `[0, 1]` scale.

Issue: [UFFeScience/akoflow-community-explorer#1395](https://github.com/UFFeScience/akoflow-community-explorer/issues/1395).

## 3. Workflow

Seven activities; the four attack branches are independent:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare-data` | none | Downloads `BNCI2014_001` (subjects 1, 2) with MOABB, builds 4-class motor-imagery epochs and scales them to `[0, 1]`. |
| `train-eegnet` | `prepare-data` | Trains EEGNetv4 on CPU (Adam, lr 0.001, batch 32, 40 epochs, 80/20 split, seed 42) and keeps the best validation weights. |
| `branch-fgsm` | `train-eegnet` | Foolbox FGSM at ε = 0.01, 0.03, 0.05, 0.1 on the validation set, then the three detectors. |
| `branch-pgd` | `train-eegnet` | Foolbox LinfPGD at ε = 0.03, then the detectors. |
| `branch-deepfool` | `train-eegnet` | Foolbox LinfDeepFool with ε = 0.03, then the detectors. |
| `branch-cw` | `train-eegnet` | Foolbox L2 Carlini-Wagner, 50 steps, then the detectors. |
| `aggregate-and-report` | `train-eegnet` and the four branches | Builds `attack_summary.csv`, `detector_summary.csv`, `metrics.json`, the figures and `validation_report.md`. |

Each activity runs with one CPU and a 960 MiB limit, single-threaded (`OMP_NUM_THREADS=1`, `TORCH_NUM_THREADS=1`), without Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/7d280518-bcad-4dfe-af5b-7a9805e0fda4/versions/1`. The image is rebuilt from the embedded recipe: digest-pinned `python:3.10-slim-bookworm`, CPU `torch` 2.4.1, `moabb` 1.1.1, `braindecode` 0.7, `foolbox` 3.3.4, `scikit-learn` 1.5.2, `matplotlib` 3.8.4, `numpy` 1.26.4, `scipy` 1.11.4, `pandas` 1.5.3.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, internet access for `prepare-data`, 1 to 4 logical CPUs and about 1.2 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Inputs: 1,152 motor-imagery epochs (subjects 1 and 2, 22 channels, 4 balanced classes); 921 for training and 231 for validation. The attacks and detectors use the 231 validation epochs; each detector sees 231 clean + 231 attacked epochs, split 80/20 (93 test epochs).

Outputs: [`results/`](results/) holds `metrics.json` (all numbers), `attack_summary.csv` (clean and attacked accuracy, accuracy drop, attack success rate (ASR), mean L∞ and L2 perturbation, seconds), `detector_summary.csv` (accuracy, Macro-F1 and ROC-AUC per attack and detector), `validation_report.md` and the execution tables. Figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-eegnet-adv-one-slot-v1` with 7 of 7 activities completed and a makespan of 1,363 s. This is the published reference run.

Robustness ([`results/attack_summary.csv`](results/attack_summary.csv)). Clean validation accuracy: **54.1 %** (chance 25 %).

| Attack | ε | Accuracy after attack | ASR | Mean L∞ | Mean L2 |
| --- | --- | --- | --- | --- | --- |
| FGSM | 0.01 / 0.03 / 0.05 / 0.1 | 0.0 % | 100 % | = ε | 1.48 / 4.45 / 7.42 / 14.83 |
| PGD | 0.03 | 0.0 % | 100 % | 0.030 | 3.80 |
| DeepFool | 0.03 | 0.0 % | 100 % | 0.00056 | 0.083 |
| CW (50 steps) | none | 0.0 % | 100 % | 0.0021 | 0.134 |

Detection accuracy on the holdout ([`results/detector_summary.csv`](results/detector_summary.csv)):

| Attack | RandomForest | SVM | KNN |
| --- | --- | --- | --- |
| FGSM ε = 0.01 | 96.8 % | 98.9 % | 92.5 % |
| FGSM ε = 0.05 | 97.8 % | 98.9 % | 98.9 % |
| FGSM ε = 0.1 | 98.9 % | **100 %** | 98.9 % |
| PGD ε = 0.03 | 98.9 % | 98.9 % | 100 % |
| DeepFool | 21.5 % | 46.2 % | 36.6 % |
| CW | 23.7 % | 48.4 % | 35.5 % |

Criteria fixed before execution ([`results/validation_report.md`](results/validation_report.md)):

| Criterion | Result | Observed |
| --- | --- | --- |
| C1: clean accuracy ≥ 45 % | **passed** | 54.1 % |
| C2: ≥ 3 of 4 attack families cut accuracy by ≥ 25 pp or ASR ≥ 50 % | **passed** | 4 of 4 (−54.1 pp, ASR 100 %) |
| C3a: RandomForest or SVM ≥ 70 % detection on FGSM ε = 0.05 | **passed** | SVM 98.9 % |
| C3b: DeepFool or CW detection ≥ 10 pp below FGSM ε = 0.1 | **passed** | best 46.2 % / 48.4 % vs 100 % |
| C4: all 7 activities complete, files valid | **passed** | 7 of 7, all outputs present |
| C4: 2-slot speedup ≥ 1.25× | **not measured** | only the 1-slot reference run was executed |

Observations:

- The paper's main finding is reproduced on this slice: every attack flips **every** validation epoch (ASR 100 %), even FGSM at ε = 0.01. The model is fully vulnerable.
- Large, uniform perturbations (FGSM, PGD) shift the channel means and are detected almost perfectly. The minimal optimised attacks (DeepFool, CW) change the signal about 50 to 100 times less in L2 and are **not** detected: all three detectors stay at or below 50 %.
- Detection below 50 % (RandomForest 21 %, ROC-AUC 0.09 on DeepFool) means the detectors learned noise from 370 training pairs that are almost identical; it is not a useful negative signal. Treat DeepFool and CW detection as at chance.

Resources: on one slot all activities ran one after another. `train-eegnet` dominated (527 s), then CW (261 s), `prepare-data` with the download (188 s) and PGD (188 s). CPU seconds are estimates from Docker samples taken about every 10 s; observed peak memory per activity was 436 to 1,140 MiB (sampled, not true peaks; `aggregate-and-report` had a single sample, so its CPU estimate of 0 means too few samples, not zero work). The issue's estimate of 3–6 minutes on 2 slots was optimistic. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope and limitations: two subjects, one seed, one run, one train/validation split. 2-slot or larger runs were **not measured**, so no parallel speedup is reported. Determinism across repeated runs was not measured. The dataset hashes were not kept (see section 2).

## 7. Images and walkthrough

![Detection accuracy heatmap, attacks by detectors](assets/fig2_detector_heatmap.png)

Holdout accuracy of each detector for each attack: near-perfect for FGSM and PGD, at or below chance for DeepFool and CW.

![EEGNetv4 accuracy and attack success rate](assets/fig1_robustness_degradation.png)

Clean accuracy (bar) and the attack success rate of every attack (line). Attacked accuracy is 0 % in every case, so those bars are empty.

![Clean vs adversarial EEG channel](assets/fig3_eeg_perturbation_example.png)

Channel C3 of one validation epoch before (blue) and after (orange) each attack: FGSM and PGD visibly shift the trace, while the DeepFool and CW traces overlap the clean signal, yet all four flip the prediction.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG with four independent attack branches, and the measured 1-slot timeline. All figures come from the measured run; none is illustrative.
