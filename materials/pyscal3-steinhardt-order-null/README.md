# Crystal or noise? Steinhardt order parameters with pyscal3: FCC/BCC, thermal-noise sweep and random null

Hub: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1339-pyscal3-steinhardt-order?version=1) · `akoflow://hub/publications/e1ea07a4-12ca-4597-b451-0f2769e5cebd/versions/1`

## 1. Overview

In simulations of metals, each atom must often be labelled as part of a crystal or of a disordered region. Steinhardt parameters do this by measuring how regularly an atom's neighbors are arranged around it. Averaging them over the neighbors (written here as averaged q4 and q6) makes them less sensitive to vibration. This workflow uses `pyscal3` to ask:

1. Do ideal FCC and BCC crystals give the expected values?
2. How much random displacement can the atoms have before FCC and BCC are confused?
3. Do randomly placed atoms give clearly lower values?

All structures are **synthetic**.

**Outcome:** with the primary neighbor rule (adaptive cutoff), every scientific limit fixed in the issue was met. Two results limit that conclusion:

- **The choice of neighbor rule matters more than the criteria show.** At a noise of 0.04 a0, FCC/BCC separation fell to 95.7% with the adaptive cutoff. With the SANN rule it was still 99.8% at 0.08 a0.
- **The random-null limit is met narrowly.** The deciding box gave 0.190 against a limit of 0.20, and **5 of 20 random boxes missed it**.

The 1-slot versus 2-slot comparison was **not measured**.

![Synthetic structures colored by averaged q6](assets/structures_3d.png)

## 2. Provenance and credits

Sarath Menon, Grisell Leines and Jutta Rogal, “pyscal: A python module for structural analysis of atomic environments,” *Journal of Open Source Software* 4(43), 1824 (2019), [doi:10.21105/joss.01824](https://doi.org/10.21105/joss.01824). Code: [pyscal/pyscal3](https://github.com/pyscal/pyscal3), version 4.1.0. The paper describes version 2, which its authors have replaced with `pyscal3`.

This is a **method adaptation**, not a reproduction of a published table or figure. The structures, noise sweep, null and criteria come from the source issue and this workflow. `pyscal3` builds the ideal lattices, finds the neighbors and computes the order parameters.

Licenses: `pyscal3` is BSD-3-Clause. The issue declares CC0-1.0 / CC-BY-4.0 for the synthetic structures and generated figures.

Issue: [UFFeScience/akoflow-community-explorer#1339](https://github.com/UFFeScience/akoflow-community-explorer/issues/1339).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate-structures` | none | Writes the ideal, noisy and random structures and all settings. |
| `ideal-crystals` | `generate-structures` | Computes q4 and q6 for ideal FCC and BCC with three neighbor rules. |
| `thermal-sweep` | `generate-structures` | Repeats this for 5 noise levels and 20 replicates, and measures FCC/BCC separation. |
| `amorphous-null` | `generate-structures` | Computes the same parameters for randomly placed atoms. |
| `aggregate` | the three branches | Evaluates the criteria and writes the validation report. |
| `render` | all upstream results | Draws the figures and re-emits the result tables in one archive. |

`ideal-crystals`, `thermal-sweep` and `amorphous-null` are independent branches. Each activity declares one CPU and 960 MiB.

![DAG and measured timeline](assets/dag-and-slot-timeline.png)

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/e1ea07a4-12ca-4597-b451-0f2769e5cebd/versions/1`. The image is rebuilt from the embedded recipe: `python:3.12-slim` pinned by digest, with every Python package pinned in [`requirements.txt`](source/requirements.txt).

From a checkout with the AkôFlow daemon API available, run [`register-build.sh`](register-build.sh), then [`run.sh`](run.sh), which registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 logical CPU, 960 MiB of memory, and network access for the image build only.

## 5. Inputs and outputs

| Input | Value |
| --- | --- |
| FCC | 256 atoms, lattice constant a0 = 4.05 Å |
| BCC | 250 atoms, a0 = 2.87 Å |
| Noise | Gaussian on each coordinate, standard deviation 0, 0.02, 0.04, 0.06 and 0.08 a0 |
| Random null | 256 atoms at the FCC density, at least 2.00 Å apart (0.7 times the FCC neighbor distance) |
| Random gas (extra) | Same density, no minimum distance |
| Replicates | 20 from base seed 42; replicate 0 decides the criteria |

The structures are in [`synthetic_structures.npz`](inputs-synthetic/synthetic_structures.npz) and the settings in [`structure_inputs.json`](inputs-synthetic/structure_inputs.json).

**Neighbor rules.** The primary rule is the `pyscal3` adaptive cutoff. It was chosen from the ideal lattices alone, before the noise sweep and null were computed. SANN, another cutoff that adapts to each atom, and Voronoi weighted by face area are reported for comparison.

**Separation accuracy** comes from a straight line (linear discriminant) in the plane of averaged q4 and q6. It is fitted on one replicate and scored on another; 50% is chance.

Outputs: [`results/`](results/) holds [`branch_a_ideal_crystals.csv`](results/branch_a_ideal_crystals.csv), [`branch_b_thermal_sweep.csv`](results/branch_b_thermal_sweep.csv), [`branch_b_separation.csv`](results/branch_b_separation.csv), [`branch_b_cna.csv`](results/branch_b_cna.csv), [`branch_c_random_null.csv`](results/branch_c_random_null.csv), per-atom values for replicate 0 ([crystals](results/branch_b_atoms_replicate0.csv), [random](results/branch_c_atoms_replicate0.csv)), [`metrics_summary.csv`](results/metrics_summary.csv) and [`validation_report.json`](results/validation_report.json). Resource tables: [`activity-metrics.csv`](results/activity-metrics.csv), [`cpu-memory-series.csv`](results/cpu-memory-series.csv) and [`activity-timeline.csv`](results/activity-timeline.csv). Figures are in [`assets/`](assets/) and `outputs/`.

![Averaged q4 and q6 of each atom at each noise level, adaptive rule](assets/q4_q6_scatter.png)
![Order parameter, separation accuracy and CNA against noise](assets/thermal_noise_degradation.png)
![Crystals at the highest noise compared with random atoms, adaptive rule](assets/null_comparison_hist.png)

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-pyscal-one-slot-v1`: 6 of 6 activities completed, makespan 104.0 s on one slot. **Two or more slots were not measured**, so no speedup is claimed.

| Criterion (adaptive rule, replicate 0) | Limit | Observed | Result |
| --- | --- | --- | --- |
| Ideal FCC, averaged q4 and q6 | 0.185 to 0.197; 0.568 to 0.581 | 0.1909; 0.5745 | **Pass** |
| Ideal BCC, averaged q4 and q6 | 0.030 to 0.045; 0.500 to 0.520 | 0.0364; 0.5107 | **Pass** |
| Spread between atoms, ideal crystals | below 1e-4 | below 1e-15 | **Pass** |
| Mean averaged q6 falls with noise | no rise above 0.005 per step | FCC 0.575 to 0.335; BCC 0.511 to 0.396, with one rise of 0.004 | **Pass** |
| Spread of averaged q6 grows with noise | at every step | FCC 0 to 0.043; BCC 0 to 0.024 | **Pass** |
| FCC/BCC separation at 0.02 a0 | at least 99% | 100% | **Pass** |
| Random null, mean averaged q6 | below 0.20 | 0.190 | **Pass** |
| Distance from null to FCC and BCC | at least 0.30 | 0.385 and 0.321 | **Pass** |
| Outputs present and finite | all | all | **Pass** |
| Same metrics with 1 and 2 slots | within 1e-10 | not measured | **Not measured** |

Across all 20 replicates, the adaptive rule met the noise and separation limits every time, but the null limits in only 15. Recomputing the order parameters with SciPy from the same neighbor lists agreed within 1e-15. All scientific tables match an earlier container test byte for byte.

FCC/BCC separation, mean of 20 (lowest of 20 in brackets):

| Noise / a0 | Adaptive (primary) | SANN | Voronoi, area-weighted |
| --- | --- | --- | --- |
| 0.02 | 100% (100%) | 100% (100%) | 100% (100%) |
| 0.04 | 95.7% (92.4%) | 100% (100%) | 99.97% (99.8%) |
| 0.06 | 86.4% (78.8%) | 99.99% (99.8%) | 97.2% (93.2%) |
| 0.08 | 82.3% (76.2%) | 99.8% (99.0%) | 90.4% (81.0%) |

What the numbers show:

- **The adaptive cutoff loses BCC neighbors as noise grows.** The average drops from 14 to 11.5 at 0.04 a0 and 9.2 at 0.08 a0, while SANN keeps 12.3. Averaged q4 for BCC then moves towards the FCC value. This is the likely cause of the lower accuracy, though it was not isolated in a separate test.
- **Area-weighted Voronoi misses the issue's BCC range.** It also finds 14 neighbors, but gives averaged q4 and q6 of 0.224 and 0.567. The issue expected Voronoi to meet that range; this holds only if all 14 neighbors count equally. Reference values must therefore match the neighbor rule.
- **Averaging over neighbors is essential.** Without it, adaptive-rule accuracy at 0.04 a0 is 74.1%, and q6 for random atoms averages 0.413, close to crystal values.
- **The null depends on the neighbor rule.** Mean averaged q6 over 20 boxes is 0.194 for adaptive, 0.123 for SANN and 0.110 for Voronoi. With no minimum distance, the adaptive value rises to 0.241, above the 0.20 limit.
- **Common Neighbor Analysis fails earlier for FCC.** The adaptive version in `pyscal3` identified 86.6% of FCC atoms at 0.04 a0, 18.4% at 0.06 and 1.3% at 0.08. For BCC it identified 99.9%, 78.0% and 25.7%. This is not directly comparable with the table above: CNA can also answer “other” and is not fitted to the data.

Resources: each activity ran for 1.4 to 16.4 s. Only `thermal-sweep` has two Docker samples (about 1.0 core on average); the others have one, too few to estimate CPU use. Their 0.000 CPU values do not mean that no CPU was used. Sampled memory, at most 57.4 MiB, is not the peak: the program itself recorded 87.9 MiB in `thermal-sweep`. Missing memory readings are marked `not collected`. Most of the makespan is time between activities, not computation.

## 7. Limitations and reuse

- The noise moves each atom independently. Real vibrations are correlated between neighbors, so these results do not translate directly to a temperature.
- The highest noise levels are extreme. At 0.08 a0 the typical FCC displacement is about 20% of the neighbor distance; about 10% is a common rule of thumb for melting.
- The random null is not a realistic liquid or glass, which would have more local order and could be harder to separate.
- Only perfect FCC and BCC bulk crystals were tested: no HCP, surfaces, defects or mixed phases.
- The separating line was fitted separately at each noise level, with the correct labels. A single line for all noise levels could do worse.
- The comparison between neighbor rules covers package defaults only; tuning the adaptive cutoff was not tried.
- One run on one slot; no 2-slot run or repeated timing.
- To reuse, edit the settings at the top of [`source/study.py`](source/study.py) and bump the workflow version.
