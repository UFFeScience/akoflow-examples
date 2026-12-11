# Radio point-source spectral index, flux-scale linearity and zero-flux null with pyradiosky

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1380-pyradiosky-spectral-flux-null?version=1) · `akoflow://hub/publications/5e43abca-7b96-41ce-9cc8-0e03da8f620d/versions/1`

## 1. Overview

Radio astronomers describe the sky at low frequencies as a list of sources, each with a brightness (flux density, in janskys) that changes with frequency roughly as a power law: S(ν) = S₀ (ν/ν₀)^α, where α is the spectral index. pyradiosky is a Python package that stores such sky models in a `SkyModel` object, converts between spectral representations, writes them to a `skyh5` (HDF5) file and computes where each source sits in the local sky of an observatory.

This workflow checks those operations on a **synthetic** catalog of 64 point sources: whether the flux over 100 to 200 MHz matches the power law for four spectral indices (−1.5, −0.8, 0.0 and +0.5) and survives a `skyh5` round trip, whether multiplying the flux by 0.5, 1, 2 and 4 scales the output exactly and whether updating the positions to altitude and azimuth (MWA-like site, fixed time) leaves the total flux unchanged, and whether an all-zero catalog stays all zero. All checks passed, and with the size of these margins they are software sanity checks rather than a performance test. You can see the spectra, the sources above the horizon and the error summary, and the measured timeline.

The data are generated in the workflow; no sky survey is used.

## 2. Provenance and credits

Bryna Hazelton, Matthew Kolopanis, Adam Lanman and Jonathan Pober, “pyradiosky: A Python package for Radio Sky Models,” *Journal of Open Source Software* 9(97), 6503 (2024), [doi:10.21105/joss.06503](https://doi.org/10.21105/joss.06503). Software: [RadioAstronomySoftwareGroup/pyradiosky](https://github.com/RadioAstronomySoftwareGroup/pyradiosky), release 1.1.3. The paper describes the software, so this is a **method adaptation**, not a reproduction of a figure of the paper.

Licenses and terms: pyradiosky 1.1.3 is BSD-2-Clause licensed. The image installs that exact wheel, checked against SHA-256 `1bb1253f…62c8` (from the PyPI JSON API as listed in the issue), on a digest-pinned `python:3.11-slim-bookworm`, with its dependencies from PyPI at the versions frozen in the image (`/opt/pip-freeze.txt`): numpy 2.3.5, astropy 8.0.3, h5py 3.16.0, pyuvdata 3.2.9, scipy 1.17.1, matplotlib 3.11.2, each under its own license. The catalog and figures are generated here and carry no third-party data terms. Astropy's automatic download of Earth-orientation tables is disabled, and the run uses the table bundled in the `astropy-iers-data` package.

Issue: [UFFeScience/akoflow-community-explorer#1380](https://github.com/UFFeScience/akoflow-community-explorer/issues/1380).

## 3. Workflow

Six activities form three independent branches after the catalog is generated:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes a 64-source catalog (seed 42, positions uniform on the sphere, S₀ uniform from 1 to 10 Jy at 150 MHz) and the generator settings. |
| `spectral` | `generate` | For each spectral index builds a `SkyModel`, converts it to 32 channels from 100 to 200 MHz, compares with the power law in extended precision and does a `skyh5` write and read. |
| `flux` | `generate` | Scales S₀ by 0.5, 1, 2 and 4, checks the ratio to the unscaled output, then updates positions to altitude and azimuth at 2024-01-01 00:00 UTC for a site at 26.7033° S, 116.6708° E, 377.8 m and checks the total flux and altitude range. |
| `zero` | `generate` | Runs the same conversion and `skyh5` round trip on an all-zero catalog. |
| `aggregate` | `generate` and the three branches | Evaluates the pre-declared checks and writes a validation report. |
| `render` | all upstream results | Draws the figures and re-emits every result file in one archive, because intermediate workspaces are released after use. |

`spectral`, `flux` and `zero` are independent and could run concurrently. Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access at run time or Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/5e43abca-7b96-41ce-9cc8-0e03da8f620d/versions/1`. The image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)) and takes about a minute. From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, about 1 GiB of free memory and about 1 GiB of free disk for the image.

## 5. Inputs and outputs

Inputs: none to download. The catalog is in [`results/catalog.csv`](results/catalog.csv) with its digest in [`results/generator.json`](results/generator.json).

Outputs: [`results/`](results/) holds the spectral, flux-linearity and zero-flux tables, the altitude and azimuth of each source and the validation report. `outputs/results-bundle.tar.gz` is the archive produced by the run; the figures are in [`assets/`](assets/) and `outputs/`. The temporary `skyh5` files are deleted after reading back.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-pyradiosky-one-slot-r1` (6 of 6 activities completed, makespan 97.9 s). There were no failed attempts. **Only one slot was measured: runs with 2 or more slots were not made**, so there is no speedup or overlap result, the issue's operational-scaling criterion (criterion 5) was **not evaluated**, and neither was the issue's determinism check across repeated runs (criterion 4 beyond file integrity), because only one run exists.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)): **all 4 checks passed.**

| Check | Observed |
| --- | --- |
| Power-law flux within 1e-12 relative error, all four indices, 32 channels | max relative error 2.9e-16 (against an extended-precision reference) |
| `skyh5` round trip within 1e-12 Jy | 0 Jy difference; the reloaded model compares equal |
| Flux linearity S(c)/S(1) = c within 1e-12 | max error 0 |
| Total flux unchanged by the Alt/Az update within 1e-12 Jy; altitudes in [−90°, 90°] | change 0 Jy; altitudes −70.9° to 76.3°, 38 of 64 sources above the horizon |
| Zero-flux catalog below 1e-15 Jy before and after the round trip | 0 Jy over 8,192 values |
| Result tables non-empty | 7 files, all non-empty |

How strong these checks are: the spectral comparison against extended precision is the only one with a nonzero error (rounding of the float64 power law). The scaling error is exactly 0 most likely because the tested factors 0.5, 1, 2 and 4 are powers of two, which multiply exactly in floating point; the position update is not expected to change the flux arrays (I did not read the package source to confirm), so conserved flux is the expected outcome; and the zero-flux null is trivial for a multiplicative model. They confirm that the package behaves as documented on these inputs and do not probe edge cases such as negative or extreme indices, polarized fluxes, extended sources or HEALPix maps.

Resources: each activity is short (1.4 to 9.1 s) and has one Docker statistics sample, so CPU seconds are recorded as 0, meaning too short to estimate. Observed memory values were 14.7 to 35.2 MiB; these are observed samples, not true peaks, and `aggregate` recorded no memory sample (“not collected”). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Limitations: one run; no 2-slot or larger run; a 64-source point-source catalog only; Stokes I is the only nonzero polarization; no astropy IERS download, so coordinate results use the bundled table.

## 7. Images and walkthrough

![Spectra and the sources above the horizon](assets/spectra-and-altaz-sky.png)

Left: the exact power laws for the four spectral indices for source `s00` and the 32 channels returned by `SkyModel` for α = −0.8 (dots on the exact curve). Right: the 38 sources above the horizon in altitude and azimuth at the chosen time, with marker size proportional to flux. The catalog is synthetic.

![Error summary against the pre-declared limits](assets/accuracy-summary.png)

Left: the largest relative error of the spectrum for each spectral index; Right: the largest error in the flux ratio for each scale factor. The dashed line is the 1e-12 limit; zero errors are drawn at a floor of 1e-17.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured timeline of the single daemon run. The figures come from the measured run; none is illustrative.
