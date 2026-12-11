# pDEMtools terrain attributes against analytic surfaces, coregistration offset recovery and a planar null

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1385-pdemtools-terrain-coregistration?version=1) · `akoflow://hub/publications/3be83b34-887d-4270-82a7-19aca57eb5fe/versions/1`

## 1. Overview

A digital elevation model (DEM) is a grid of heights. Slope (how steep the ground is) and curvature (how the slope itself bends) are computed from the heights around each cell. Coregistration estimates the horizontal and vertical shift that best lines one DEM up with another. pDEMtools is a Python package for the polar ArcticDEM and REMA elevation products that offers both operations.

This workflow tests them where the answer is known, on **synthetic** surfaces: a Gaussian hill and a sinusoidal surface on a 400 m square at 2 m and 4 m spacing (slope and mean curvature against analytic formulas), a noisy copy of a reference surface shifted by a known horizontal and vertical offset (does coregistration recover it?), and an exactly planar 10° surface that must give a slope of 10° and zero curvature. Both terrain methods in pDEMtools 1.2.6 are run: the default 5×5 polynomial fit of Florinsky (2009) and the 3×3 Zevenbergen–Thorne method. You can see slope-error maps, the before and after coregistration difference maps, a bar chart of slope accuracy, and the measured timeline.

**Main finding.** The default Florinsky method returns a slope that is a constant 0.838 of the true tangent on exact planes and on the hill (8.41° for a 10° plane), so its slope checks are not met. Curvature, the Zevenbergen–Thorne slope and the coregistration are correct. No real ArcticDEM or REMA data are used.

## 2. Provenance and credits

Thomas R. Chudley and Ian M. Howat, “pDEMtools: conveniently search, download, and process ArcticDEM and REMA products,” *Journal of Open Source Software* 9(102), 7149 (2024), [doi:10.21105/joss.07149](https://doi.org/10.21105/joss.07149). Software: [trchudley/pdemtools](https://github.com/trchudley/pdemtools), release 1.2.6. The paper describes the software, so this is a **method adaptation**: the workflow checks documented capabilities against analytic values and is not a reproduction of a figure of the paper. The terrain-attribute methods are those of I. V. Florinsky, *International Journal of Geographical Information Science* 23 (2009), and L. W. Zevenbergen and C. R. Thorne, *Earth Surface Processes and Landforms* 12 (1987), as cited by the package.

Licenses and terms: pdemtools 1.2.6 is MIT-licensed. The image installs that exact wheel, checked against SHA-256 `2a429256…9998` (from the PyPI JSON API as listed in the issue), on Debian trixie (Python 3.13, GDAL 3.10.3 bindings from Debian packages), with the other Python packages taken from PyPI and frozen in the image (`/opt/pip-freeze.txt`): numpy 2.2.4, xarray 2026.12.0, xarray-spatial 0.10.20, rasterio 1.5.2 and others, each under its own license. pdemtools imports `sliderule` and `pystac-client` without declaring them as dependencies, so the image installs both (versions 5.9.1 and 0.9.1). The DEMs are generated in the workflow and carry no third-party data terms; PGC's ArcticDEM and REMA are not used.

Issue: [UFFeScience/akoflow-community-explorer#1385](https://github.com/UFFeScience/akoflow-community-explorer/issues/1385).

## 3. Workflow

Six activities form three independent branches after the data are generated:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes the DEMs as arrays with SHA-256 digests: Gaussian hill (50 m high, σ = 60 m) and sinusoid at 2 m and 4 m, a 10° plane, a reference surface and its shifted noisy copy (imposed shift 6 m east-west, 4 m north-south, 3 m vertical; noise σ = 0.1 m; seed 20261210). |
| `terrain` | `generate` | Computes slope and mean curvature with both methods on the hill and the sinusoid at both spacings and compares them with analytic values on the interior (20 m border excluded). |
| `coreg` | `generate` | Runs `coregister_dems` on the shifted noisy copy and on a noise-only control that has no shift. |
| `planar` | `generate` | Computes slope and all ten curvature layers on the plane with both methods. |
| `aggregate` | `generate` and the three branches | Evaluates the pre-declared checks and writes a validation report. |
| `render` | all upstream results | Draws the figures and re-emits every result file in one archive, because intermediate workspaces are released after use. |

`terrain`, `coreg` and `planar` are independent and could run concurrently. Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access at run time or Hub credentials. Sign convention, fixed in a pilot before the measured run: pdemtools reports the offset to apply to the moving DEM, so the expected offsets are (−6, +4, +3) m for the imposed shift, and its mean curvature has the sign of −[(1+q²)r − 2pqs + (1+p²)t] / (2(1+p²+q²)^1.5).

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/3be83b34-887d-4270-82a7-19aca57eb5fe/versions/1`. The image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)): a digest-pinned `debian:trixie-slim`, Debian GDAL bindings, and the pinned Python packages. The image is large (about 2.8 GB) and its first build is slow; on the reference host the first run failed at image preparation with “context deadline exceeded” while BuildKit still finished and cached the layers, and the identical rerun succeeded. If that happens, rerun.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml) (the one measured) and [`plan-two-slot.yaml`](plan-two-slot.yaml) (placing `coreg` and `planar` on a second slot; **not run**). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, about 1 GiB of free memory per concurrent activity and about 6 GiB of free disk for the image and its build cache.

## 5. Inputs and outputs

Inputs: none to download; every DEM is generated from analytic formulas and a fixed seed. Digests are in [`results/dem-manifest.csv`](results/dem-manifest.csv) and the settings in [`results/generator.json`](results/generator.json).

Outputs: [`results/`](results/) holds the terrain comparison, the coregistration table, the planar null table and the validation report. `outputs/results-bundle.tar.gz` is the archive produced by the run; the figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-pdemtools-one-slot-r2` (6 of 6 activities completed, makespan 198.7 s). `community-pdemtools-one-slot-r1` failed at image preparation (build deadline) before any activity ran and is not published. **Only one slot was measured: runs with 2 or more slots were not made**, so there is no speedup, overlap or 1-slot versus 2-slot parity result, and the issue's criterion 4 (identical metrics for 1 and 2 slots) was **not evaluated**.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)), per method:

| Check | Florinsky (default) | Zevenbergen–Thorne |
| --- | --- | --- |
| Hill at 2 m: median \|slope error\| ≤ 0.5° | **not met**: 1.037° | met: 0.0015° |
| Hill at 2 m: mean-curvature RMSE ≤ 5% of the analytic range | met: 0.52% | **not met**: 8.37% |
| Slope RMSE at 2 m not larger than at 4 m | **not met**: 1.99979° vs 1.99832° | met: 0.0041° vs 0.0165° |
| Plane at 10°: slope within 0.01° | **not met**: 8.406° everywhere | met: 9.999999° |
| Plane: every curvature layer ≤ 1e-9 per m | met: largest 7.9e-15 | met: largest 8.5e-16 |

Coregistration (check met): recovered offsets (−6.033, +4.022, +3.000) m against the imposed (−6, +4, +3) m, a horizontal error of 0.040 m and a vertical error of 0.0001 m; RMSE against the reference fell from 3.784 m to 0.098 m, close to the 0.1 m noise. The noise-only control was not moved horizontally (offset 0.000 m, vertical −0.00006 m). The result-file check (all tables non-empty and finite) is met.

**What the unmet Florinsky checks mean.** For an exactly linear surface the estimated tangent of the slope is 0.838095 of the true one, independent of tilt (5°, 10° and 20° give the same ratio, tested at 2 m spacing), and on the hill the slope is biased by −1.5° on average at both 2 m and 4 m. This equals 352/420 = 0.838095. In the pdemtools source (`_geomorphometry.py`) the first-derivative stencil divides by 420 while the weights applied to a linear field add up to 352 because its 31-weighted term cancels to zero; that is consistent with a coefficient or sign problem in that term, but I did not compare it with the original formulas of Florinsky (2009), so the cause is a **hypothesis, not a verified diagnosis**. The Zevenbergen–Thorne method is exact on the plane and about 0.001° off on the hill. Curvatures from the Florinsky method agree with the analytic values to 0.5% of their range, so the unmet result concerns slope only. These are properties of the library at the declared settings, not operational failures.

Resources: `generate`, `terrain`, `coreg` and `planar` took 26 to 41 s each. Estimated CPU use was about 1.0 core for the three analysis activities (20 to 23 CPU seconds each; estimates from three Docker statistics samples) and observed memory values were 255 to 308 MiB; these are observed samples, not true peaks. `aggregate` and `render` had a single sample, so their CPU seconds read 0 (too short to estimate). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Limitations: one run only; no 2-slot or larger run; synthetic smooth surfaces, which are friendlier than real polar DEMs; 200 × 200 cells; the coregistration used no stable-terrain mask (the whole scene is the reference); the Florinsky explanation above is unverified.

## 7. Images and walkthrough

![Slope-error maps and before and after coregistration maps](assets/terrain-and-coregistration-maps.png)

Top: estimated minus analytic slope on the Gaussian hill at 2 m for the two methods; the Florinsky map is uniformly too low (blue) where the hill is steep, the Zevenbergen–Thorne map is close to zero. Bottom: the difference between the shifted noisy DEM and the reference before coregistration (about ±6 m structure from the shift) and after it (noise only). The surfaces are synthetic.

![Slope accuracy by method and the planar null](assets/slope-accuracy-and-planar-null.png)

Left: slope RMSE against the analytic values for each method, surface and spacing. Right: the ratio of the tangent of the estimated slope to the true one on the 10° plane; 1 is exact.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured timeline of the single daemon run. The figures come from the measured run; none is illustrative.
