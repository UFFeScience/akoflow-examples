# X-ray reflectometry reduction with islatu: thin-film benchmark, footprint and noise sweep, and background-only null

Hub: [public workflow and run](HUB_URL) · `HUB_URI`

![Reduced reflectivity of a 200 Å film against the true curve, error per bin and fringe spacing](assets/reflectivity_reduction.png)

## 1. Overview

X-ray reflectometry measures how much of a grazing X-ray beam a surface reflects. The ripples in that curve (Kiessig fringes) give the thickness of a thin film. Before analysis, raw detector images must be **reduced**: sum the reflected spot, subtract the background, correct for the part of the beam that misses the sample (the *footprint*), undo the attenuators and merge everything onto one Q axis. This workflow uses `islatu`, the reduction package from Diamond Light Source, on **synthetic** detector images to ask:

- Does the reduced curve match the true one, and does it give the right film thickness?
- Does the footprint correction work when the beam is wider than the sample?
- On a scan with background only, is the result consistent with zero within its error bars?

**Outcome:** the reduction itself is accurate, but **the background-only null missed both of its limits**, and the error bars explain why.

- Clean film: error 0.027 in log₁₀ R (limit 0.05); fringe spacing within 0.06% of 2π/d (limit 3%).
- Footprint correction removes 97.6% to 99.8% of the low-Q error in every overilluminated case (limit 80%).
- **Null: 88.5% of bins within ±2σ (limit 90%), and the mean is 1.71 times its limit.**
- **islatu's error bars are too small when the background is not tiny.** The background estimate is shared by every pixel of the reflected spot, but islatu adds its uncertainty as if each pixel had an independent one. With equal signal and background areas and 5 background counts per pixel, the real scatter is 1.40 times the reported error. With the full background error, coverage becomes 95% and every one of 400 repeated nulls meets the 90% limit.

**The 1-slot versus 2-slot comparison was not measured.**

## 2. Provenance and credits

- Richard Brearton, Andrew McCluskey and Tim Snow, “islatu: A Python package for the reduction of reflectometry data,” *Journal of Open Source Software* 7(77), 4397 (2022), [doi:10.21105/joss.04397](https://doi.org/10.21105/joss.04397).
- Code: [DiamondLightSource/islatu](https://github.com/DiamondLightSource/islatu), version 1.3.1 from [PyPI](https://pypi.org/project/islatu/1.3.1/).
- This is a **method adaptation**, not a reproduction of a published figure. islatu does the cropping, background subtraction, footprint correction, attenuation correction and rebinning. The true curves are computed separately (Parratt recursion), and the share of the beam on the sample is computed by direct integration, not with islatu's formula.
- Licenses: islatu is MIT. The issue declares the synthetic data and generated figures compatible with CC0-1.0 / CC-BY-4.0.
- Issue: [UFFeScience/akoflow-community-explorer#1352](https://github.com/UFFeScience/akoflow-community-explorer/issues/1352).

## 3. Workflow

![Workflow DAG and measured one-slot timeline](assets/dag-and-slot-timeline.png)

| Activity | Depends on | What it does |
|---|---|---|
| `generate-scans` | none | Writes the settings and the synthetic detector images: film, Poisson film and background only. |
| `clean-reduction` | `generate-scans` | Reduces the film scans, measures the error and fringe spacing, and tests each correction and bin width. |
| `footprint-noise-sweep` | `generate-scans` | Five sample lengths × three beam intensities × 20 repetitions, plus wrong footprint settings. |
| `background-null` | `generate-scans` | Reduces the background-only scan, repeats it 400 times and checks the error bars. |
| `aggregate` | the three branches | Evaluates the criteria and writes the validation report. |
| `render` | all upstream results | Draws the figures and packs the result files in one archive. |

The three middle activities are independent branches. Each activity declares one CPU and 960 MiB.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `HUB_URI`. The image is rebuilt from the embedded recipe: `python:3.12-slim` pinned by digest, with every Python package pinned in [`requirements.txt`](source/requirements.txt). islatu brings documentation and notebook tools as dependencies; they are installed but not used.

From a checkout with the AkôFlow daemon API available, run [`register-build.sh`](register-build.sh), then [`run.sh`](run.sh), which registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json).

Prerequisites: Docker, 1 logical CPU, 960 MiB of memory, and network access for the image build only.

No beamline file is read. [`study.py`](source/study.py) builds islatu's `Scan2D`, `Image` and `Profile` objects directly from the synthetic images, with a small metadata class that supplies the energy and attenuator transmission.

## 5. Inputs and outputs

| Input | Value |
|---|---|
| Sample | 200 Å nickel-like film (SLD 64×10⁻⁶ Å⁻²) on a silicon-like substrate (20×10⁻⁶ Å⁻²), 3 Å roughness, no absorption |
| Beam | wavelength 1.5406 Å; Gaussian, 100 µm wide (FWHM) |
| Scans | Q 0.010–0.070, 0.060–0.150 and 0.140–0.270 Å⁻¹, step 0.001, attenuator transmission 10⁻⁴, 10⁻² and 1 |
| Detector | 20 × 48 pixels; reflected spot summed over 144 pixels; background from two 72-pixel regions beside it |
| Main case | 10 mm sample, 10¹⁰ incident counts per point, 5 background counts per pixel, bins 0.002 Å⁻¹ wide |
| Sweep | samples of 5, 10, 20, 50 and 200 mm; 10⁸, 10⁹ and 10¹⁰ incident counts; 20 repetitions each |
| Seed | 20261210 |

Settings are in [`scan_config.json`](inputs-synthetic/scan_config.json); the images and the true curve are in [`detector_scans.npz`](inputs-synthetic/detector_scans.npz).

**Outputs.** [`results/`](results/) holds:

- Criteria: [`summary_metrics.csv`](results/summary_metrics.csv), [`validation_report.json`](results/validation_report.json).
- Film: [`clean_reduction.json`](results/clean_reduction.json), [`reduced_profile_noisy.csv`](results/reduced_profile_noisy.csv), [`correction_steps.csv`](results/correction_steps.csv), [`bin_width.csv`](results/bin_width.csv).
- Sweep: [`footprint_noise_sweep.csv`](results/footprint_noise_sweep.csv), [`footprint_settings.csv`](results/footprint_settings.csv).
- Null: [`background_null.json`](results/background_null.json), [`null_profile.csv`](results/null_profile.csv), [`null_replicates.csv`](results/null_replicates.csv), [`null_error_bars.csv`](results/null_error_bars.csv).
- Resources: [`activity-metrics.csv`](results/activity-metrics.csv), [`cpu-memory-series.csv`](results/cpu-memory-series.csv), [`activity-timeline.csv`](results/activity-timeline.csv).

Figures are in [`assets/`](assets/) and [`outputs/`](outputs/).

## 6. Measured results

**Execution:** the installed AkôFlow daemon ran `community-islatu-one-slot-v1`: 6 of 6 activities completed, makespan 359.1 s on one slot. **Two or more slots were not measured**, so no speedup is claimed.

| Criterion | Limit | Observed | Result |
|---|---|---|---|
| Clean film, RMSE of log₁₀ R, Q 0.02–0.25 Å⁻¹ | ≤ 0.05 | 0.027 | Pass |
| Fringe spacing against 2π/d | within 3% | 0.06% | Pass |
| Low-Q error removed by the footprint correction, overilluminated cases | ≥ 80% | 97.6% to 99.8% | Pass |
| Q positive and increasing, σ > 0, no NaN or Inf | all tables | all tables | Pass |
| Null mean, \|R̄\| ≤ 3σ̄/√N | ratio ≤ 1 | 1.71 | **Fail** |
| Null bins within ±2σ | ≥ 90% | 88.5% | **Fail** |
| Curves with 1 and 2 slots | within 10⁻¹² | 1 slot only | Not measured |

**Film.** Most of the remaining error sits in the deep fringe minima, where a 0.002 Å⁻¹ bin averages a sharp dip. The bin width sets the error: 0.001 Å⁻¹ gives 3×10⁻⁷, 0.004 gives 0.079 and 0.008 gives 0.18, above the limit. Fringe spacing needs the refraction correction: read directly from the minima it is 7.7% too small, because the film bends the beam.

![Footprint sweep and wrong footprint settings](assets/footprint_sweep.png)

**Footprint.** With exact beam and sample sizes, the correction is exact (islatu's formula matches direct integration within 2×10⁻⁸). The figure shows what wrong settings do below Q = 0.05 Å⁻¹:

- A beam width 10% off biases R by about 9%; 20% off, by 19%.
- A beam with a flat top instead of a Gaussian profile, at the same width, biases R by +10%, up to 31% at the lowest Q. islatu assumes a Gaussian beam.
- A sample 25% off centre biases R by −2%.

**Error bars on single points** are correct on the film (real scatter 0.99 to 1.04 times the reported error). **After rebinning** they are not: the reported error covers counting noise but not the averaging of a curved signal within a bin, so at high counts the real error is up to 57 times the reported one. Errors on binned data near fringe minima should not be trusted for fitting at these count levels.

![Background-only null and error bar check](assets/background_null.png)

**Background-only null.** Without background subtraction, no bin is within ±2σ of zero. With it, the mean is −5.3×10⁻⁶ (σ̄ = 1.2×10⁻⁵):

- **Error bars too small.** The real scatter divided by the reported error depends only on the areas when the background is large: 1.74 with 72 background pixels, 1.40 with 144 and 1.21 with 288, against 144 signal pixels, as expected from √(1 + signal pixels / background pixels). With very little background, islatu gives each empty pixel an error of 1 count instead, so the error bars become 2.6 to 3.6 times too large.
- **Repeating the null 400 times:** with islatu's error bars, 50.5% of repetitions reach 90% coverage. With the full background error, 100% do (mean coverage 95.4%).
- **The mean limit itself is strict** when bins have very different error bars, as here (the attenuated low-Q scan has errors up to 10⁵ times larger than the last one): even with correct error bars, only 72.8% of repetitions meet it. Measured against its own standard error, the mean of this scan is −2.0σ (−1.6σ with the full error).

**Resources:** each activity ran for 1.5 to 159.1 s. `footprint-noise-sweep` (9 Docker samples) and `background-null` (15 samples) each averaged 1.0 CPU core. The other activities have one sample each, too few to estimate CPU use; their 0.000 CPU values do not mean that no CPU was used. Sampled memory reached 80.2 MiB. Missing memory readings are marked `not collected`.

All scientific files match an earlier container test byte for byte.

## 7. Limitations and reuse

- The criteria are met for the reduction steps but not for the null; the null failure comes from islatu's error model and from a mean test that assumes equal error bars. Settings were fixed before the run and not tuned.
- The synthetic detector is simple: a Gaussian spot at a fixed position, a flat background and no detector effects. islatu's NeXus loaders, its DCD normalisation and its Gaussian-fit background method were not tested.
- The "full background error" is this workflow's own fix, used only for comparison. It is not part of islatu.
- One film, one wavelength and one geometry; no absorption.
- One run on one slot; no 2-slot run or repeated timing.

To reuse, edit `SPEC` at the top of [`source/study.py`](source/study.py) and bump the workflow version. To get correct error bars from islatu today, use background regions much larger than the signal region, or add the shared background error yourself.
