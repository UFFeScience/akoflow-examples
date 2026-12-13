# Thermal-expansion strain and Birch-Murnaghan EOS recovery with PASCal on synthetic lattices

Hub v1: [public workflow and run](HUB_URL) · `HUB_URI`

## 1. Overview

PASCal turns lattice parameters measured at several temperatures or pressures into principal-axis strains and expansion coefficients, and fits equations of state. This workflow checks how well PASCal recovers known answers. It builds synthetic monoclinic lattice series with planted ground truth (principal expansion coefficients of +30, +8 and −12 ×10⁻⁶ K⁻¹, so one axis has negative thermal expansion; a third-order Birch-Murnaghan V(P) curve with V0 = 1000 Å³, B0 = 20 GPa, B′ = 5), and a constant-lattice null series. Questions:

1. Are the three principal expansion coefficients recovered within 2% with the right signs?
2. Does the volumetric coefficient equal the sum of the axis coefficients (trace invariant, limit 1e-3)?
3. Does the Birch-Murnaghan fit recover V0 and B0, and does a 2nd-order fit show a bias?
4. Does a constant lattice give zero strain and zero expansion?

All data are **synthetic** and generated in the workflow with seed 42; they are not measurements.

## 2. Provenance and credits

PASCal Python: Monthakan Lertkiattrakul, Matthew L. Evans and Matthew J. Cliffe, “PASCal Python: A Principal Axis Strain Calculator,” *Journal of Open Source Software* (2023). Code: [MJCliffe/PASCal](https://github.com/MJCliffe/PASCal), branch `Live`, pinned commit `cc3916e39dd6be24e89ca544211eca3b0820a24f`, MIT license. Original method: Cliffe and Goodwin, *J. Appl. Cryst.* 45, 1321 (2012).

What was adapted: the workflow imports PASCal as a library (no web server) and drives it from new batch scripts on generated series. It is a method check for catalog purposes, not a reproduction of a published table. PASCal is downloaded once during image preparation and is not redistributed here. Synthetic inputs carry no third-party terms.

Issue: [UFFeScience/akoflow-community-explorer#1367](https://github.com/UFFeScience/akoflow-community-explorer/issues/1367).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes three synthetic series (thermal, pressure, constant null; 21 points each) with checksums. |
| `thermal-fit` | `generate` | Runs PASCal thermal strain; recovers principal axes and expansion coefficients. |
| `eos-fit` | `generate` | Fits 2nd- and 3rd-order Birch-Murnaghan to V(P). |
| `null-control` | `generate` | Runs PASCal on the constant lattice. |
| `aggregate` | the three branches | Evaluates seven pre-declared criteria and writes the validation report. |
| `render` | all upstream results | Draws figures and re-emits all result tables in one archive. |

The three middle activities are independent. Each runs with one CPU and 960 MiB, without network or Hub credentials.

## 4. Run and import

Import the versioned workflow in AkôFlow Desktop from `HUB_URI`. The image is rebuilt from the embedded recipe: digest-pinned `python:3.11-slim-bookworm`, numpy 2.4.6, scipy 1.17.1, pandas 3.1.2, matplotlib 3.11.2 and the pinned PASCal commit. From a checkout with the daemon API, [`run.sh`](run.sh) registers and preflights the workflow; set `AKOFLOW_SUBMIT=1` to submit. Source: [`source/`](source/). Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json).

## 5. Inputs and outputs

Inputs: synthetic series in [`inputs-synthetic/`](inputs-synthetic/) (T 100–500 K, P 0–10 GPa, 21 points each; checksums in [`results/datasets.csv`](results/datasets.csv)). Outputs: CSV tables and validation report in [`results/`](results/); archive `outputs/results-bundle.tar.gz`; figures in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the AkôFlow daemon ran `community-pascaltherm-one-slot-v1`: 6 of 6 activities completed, makespan 72.6 s. This is the reference run. **A 2-slot run was not measured**, so no parallel speedup is claimed.

Scientific checks (6 of 7 passed, [`results/validation.csv`](results/validation.csv)):

| Check | Result |
| --- | --- |
| A1 Expansion coefficients within 2%, correct signs | passed: relative errors 0.65%, 0.00%, 0.26% |
| A2 Trace invariant, limit 1e-3 | **not met**: 2.67e-3 |
| B1 V0 within 0.1% (3rd order) | passed: 1e-14 |
| B2 B0 within 2% (3rd order) | passed: 4e-13 |
| B3 R² ≥ 0.999 | passed: 1.0 |
| C1 Null strain below 1e-12 | passed: 3.5e-18 |
| C2 Null expansion below 1e-10 | passed: 2.8e-36 K⁻¹ |

The unmet A2 criterion is a scientific result, not an operational failure. The fitted principal coefficients are slightly off (−12.08, 8.00, 29.92 ×10⁻⁶ K⁻¹) because PASCal fits a linear strain model to a lattice whose axes rotate with temperature, and the volumetric coefficient does not match their sum within 1e-3. The 2nd-order Birch-Murnaghan fit is biased on 3rd-order data (V0 error 0.78%, B0 error 17.9%), as expected when B′ is fixed at 4 instead of 5 ([`results/eos-recovery.csv`](results/eos-recovery.csv)). Data are noise-free, so these numbers measure method bias, not noise sensitivity.

Resources: activities last 1.4–7.0 s, so Docker produced one sample each; CPU seconds show 0 (too short to estimate) and `aggregate` has no memory sample (“not collected”). Observed memory 17–44 MiB. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope: synthetic noise-free data, one run, one slot.

## 7. Images and walkthrough

![Principal strains versus temperature](assets/principal_strains_vs_T.png)

Principal strains from PASCal against temperature; one axis contracts on heating (negative thermal expansion). Synthetic data.

![Birch-Murnaghan fit](assets/eos_birch_murnaghan_fit.png)

Volume versus pressure with the 2nd- and 3rd-order Birch-Murnaghan fits. The 3rd-order fit recovers the planted values; the 2nd-order fit shows the bias.

![Null invariance check](assets/null_invariance_check.png)

Constant lattice gives zero strain and zero expansion within numerical precision.

![Workflow DAG and measured timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured one-slot timeline. All figures come from the measured run or synthetic generator output.
