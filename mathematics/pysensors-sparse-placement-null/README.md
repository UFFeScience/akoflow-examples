# Sparse sensor placement with PySensors: QR sensors against random placement, budget sweep and white-noise null

Hub: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1333-pysensors-sparse-placement?version=1) · `akoflow://hub/publications/45eb1e9b-903a-44cc-920c-2dec465c1e1e/versions/1`

## 1. Overview

A field measured at every point of a grid can often be rebuilt from a few well-placed sensors. `PySensors` chooses those positions from training data: its `SSPOR` model learns the dominant spatial patterns, then picks the points that separate them best. This workflow asks:

1. How well do 12 chosen sensors rebuild a 576-point field, compared with 12 random positions?
2. How does the error change from 4 to 24 sensors?
3. Does the method correctly fail on white noise, where there is no pattern to learn?

All fields are **synthetic**.

**Outcome:** every scientific limit fixed in the issue was met. With 12 sensors the error was 0.067 for `SSPOR` and 0.170 on average for random placement. Two results limit that conclusion: with only **4 sensors, random placement was better in 9 of 10 sets**, and the **default settings of `predict()` gave an error of 0.778**, which would miss three of the limits (section 6). The 1-slot versus 2-slot comparison was **not measured**.

![Sensor positions and reconstruction of a held-out snapshot](assets/sensor_locations_2d.png)

## 2. Provenance and credits

Brian de Silva, Krithika Manohar, Emily Clark, Bingni Brunton, J. Kutz and Steven Brunton, “PySensors: A Python package for sparse sensor placement,” *Journal of Open Source Software* 6(58), 2828 (2021), [doi:10.21105/joss.02828](https://doi.org/10.21105/joss.02828). Code: [dynamicslab/pysensors](https://github.com/dynamicslab/pysensors), PyPI package `python-sensors` 0.4.3.

This is a **method adaptation**, not a reproduction of a published table or figure. The synthetic field, the sweep, the null and the criteria come from the source issue and this workflow. PySensors learns the patterns, selects the sensors and reconstructs the field.

Licenses: PySensors is MIT. The synthetic inputs and generated results are CC0-1.0, as declared in the issue.

Issue: [UFFeScience/akoflow-community-explorer#1333](https://github.com/UFFeScience/akoflow-community-explorer/issues/1333).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate-fields` | none | Writes the low-rank field, the white-noise null and all settings. |
| `sspor-vs-random` | `generate-fields` | Fits `SSPOR` with 12 sensors, repeats the fit, and scores 10 fixed and 1,000 further random sets. |
| `sensor-budget-sweep` | `generate-fields` | Scores `SSPOR` and 10 random sets with 4, 8, 12, 16 and 24 sensors. |
| `white-noise-null` | `generate-fields` | Fits and scores `SSPOR` on white noise. |
| `aggregate` | the three branches | Evaluates the criteria and writes the validation report. |
| `render` | all upstream results | Draws the figures and re-emits the result tables in one archive. |

`sspor-vs-random`, `sensor-budget-sweep` and `white-noise-null` are independent branches. Each activity declares one CPU and 960 MiB.

![DAG and measured timeline](assets/dag-and-slot-timeline.png)

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/45eb1e9b-903a-44cc-920c-2dec465c1e1e/versions/1`. The image is rebuilt from the embedded recipe: `python:3.11-slim-bookworm` pinned by digest, with every Python package pinned in [`requirements.txt`](source/requirements.txt).

From a checkout with the AkôFlow daemon API available, run [`register-build.sh`](register-build.sh), then [`run.sh`](run.sh), which registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 logical CPU, 960 MiB of memory, and network access for the image build only.

## 5. Inputs and outputs

| Input | Value |
| --- | --- |
| Grid | 24 x 24, 576 points |
| Snapshots | 240: the first 180 train, the last 60 test |
| Field | 8 spatial patterns (4 sinusoidal, 4 Gaussian) with smooth time coefficients, seed 42 |
| Added noise | Gaussian, standard deviation 0.05; the field's is 0.764 |
| Null | White noise with the same standard deviation, seed 1042 |
| Basis | `SVD` with 12 modes, in every branch |

The fields are in [`synthetic_fields.npz`](inputs-synthetic/synthetic_fields.npz) and the settings in [`field_inputs.json`](inputs-synthetic/field_inputs.json). Field values have arbitrary units.

**Error** is the relative Frobenius norm on the 60 test snapshots: 0 is perfect, and 1 is what predicting zero everywhere would give. Three reconstruction methods are reported. The primary one, chosen before any result was computed, is `predict(noise=0.05)`, which uses the known noise level.

Outputs: [`results/`](results/) holds [`branch_a_sspor_vs_random.csv`](results/branch_a_sspor_vs_random.csv), [`random_placement_distribution.csv`](results/random_placement_distribution.csv), [`sensor_locations.csv`](results/sensor_locations.csv), [`branch_b_budget_sweep.csv`](results/branch_b_budget_sweep.csv), [`branch_c_white_noise_null.csv`](results/branch_c_white_noise_null.csv), [`metrics_summary.csv`](results/metrics_summary.csv) and [`validation_report.json`](results/validation_report.json). Resource tables: [`activity-metrics.csv`](results/activity-metrics.csv), [`cpu-memory-series.csv`](results/cpu-memory-series.csv) and [`activity-timeline.csv`](results/activity-timeline.csv). Figures are in [`assets/`](assets/) and `outputs/`.

![Error against number of sensors](assets/reconstruction_error_sweep.png)
![SSPOR, random placement and white-noise null](assets/sspor_vs_random_vs_null.png)

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-pysensors-one-slot-v1`: 6 of 6 activities completed, makespan 79.7 s on one slot. **Two or more slots were not measured**, so no speedup is claimed.

| Criterion (primary method) | Limit | Observed | Result |
| --- | --- | --- | --- |
| Repeated fit | same sensors, error difference 0 | same sensors, 0.0 | **Pass** |
| `SSPOR` error, 12 sensors | at most 0.25 | 0.067 | **Pass** |
| Improvement over the random mean (0.170) | at least 15% | 60% | **Pass** |
| Error with 4, 8 and 24 sensors | must decrease | 0.672, 0.144, 0.063 | **Pass** |
| Error on white noise | at least 0.85 | 1.289 | **Pass** |
| White-noise error minus `SSPOR` error | at least 0.60 | 1.221 | **Pass** |
| Outputs present and finite | all | all | **Pass** |
| Same metrics with 1 and 2 slots | within 1e-12 | not measured | **Not measured** |

All scientific tables match an earlier container test byte for byte.

Error for each reconstruction method, `SSPOR` / mean of 10 random sets:

| Sensors | Known noise (primary) | Unregularized | Package default |
| --- | --- | --- | --- |
| 4 | 0.672 / **0.529** | 0.894 / **0.842** | **0.905** / 0.950 |
| 8 | **0.144** / 0.312 | **0.641** / 0.662 | **0.840** / 0.913 |
| 12 | **0.067** / 0.170 | **0.074** / 2.600 | **0.778** / 0.867 |
| 16 | **0.065** / 0.144 | **0.071** / 0.269 | **0.762** / 0.836 |
| 24 | **0.063** / 0.092 | **0.067** / 0.093 | **0.712** / 0.770 |

What the numbers show:

- **Twelve chosen sensors come close to the best possible result.** Projecting the full test snapshots onto the 12 modes gives 0.056, the lowest error any placement could reach with this basis. None of the 1,000 further random sets beat `SSPOR`; the best reached 0.077.
- **With 4 sensors, random placement was better in 9 of 10 sets.** A likely reason is that QR gives all 12 modes equal weight, including the four that mostly hold noise, so a very small budget is not spent on the strongest patterns. This explanation was not tested.
- **The default `predict()` is a poor choice here.** Without a `noise` value, PySensors uses the mean singular value, about 3.11 in this case, or 62 times the real noise. The estimate is then pulled strongly towards zero. With this default, the 12-sensor error limit, the 15% improvement (10% observed) and the 0.60 null separation (0.222 observed) would all fail. The package does print a warning. Pass a realistic `noise` value.
- **Random placement is fragile without regularization.** One of the 10 sets with 12 sensors reached an error of 11.4.

Resources: each activity ran for 1.4 to 8.8 s and has a single Docker sample, too few to estimate CPU use or peak memory. The 0.000 CPU values do not mean that no CPU was used, and the sampled memory (at most 37.9 MiB) is not the peak. The container test recorded a peak of 184.5 MiB in `sspor-vs-random`. Missing memory readings are marked `not collected`. Most of the makespan is time between activities, not computation.

## 7. Limitations and reuse

- One synthetic field with 8 patterns and one noise level. The training and test snapshots share the same patterns, which favours the method; real fields can change over time.
- One field seed and one null seed, so the variation between fields was not measured.
- QR ranks only the first 12 sensors. PySensors fills positions 13 to 24 at random (fixed seed 42), so the gain from 12 to 24 sensors does not come from optimized placement.
- The primary method uses the true noise level, which is usually unknown and must be estimated in practice.
- The SVD basis assumes centred data. The field's time coefficients were centred over the full record, not separately for the training and test parts.
- One run on one slot; no 2-slot run or repeated timing.
- To reuse, edit the settings at the top of [`source/study.py`](source/study.py) and bump the workflow version.
