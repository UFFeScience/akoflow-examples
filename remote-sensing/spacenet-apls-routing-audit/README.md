# SpaceNet APLS routing metric fixture and connectivity audit

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-66-spacenet-apls-routing-audit?version=1) · `akoflow://hub/publications/b34b7332-1202-42a1-89c2-11f78cd55021/versions/1`

## 1. Overview

APLS (Average Path Length Similarity) scores a road network extracted from a satellite image by comparing shortest-path lengths between the same pairs of points in the ground-truth graph and in the proposed graph. A proposal that misses a bridge or invents a shortcut changes the shortest paths and is penalised, even if most pixels are right. This workflow runs the CosmiQ Works `apls` code on the small SpaceNet 3 Las Vegas fixture that ships with the code, varies the snap tolerance that matches the two graphs, checks the metric on a synthetic three-node chain with known answers, and compares the result with the values archived in the repository.

The fixture is real SpaceNet data (a ground-truth road graph and a proposal for one Las Vegas image tile); the A-B-C chain controls are synthetic and marked as such. You can see the scores per tolerance next to the archived values, the control outcomes, and the measured one-slot and two-slot timelines. All result tables are downloadable.

## 2. Provenance and credits

Code: Adam Van Etten and the CosmiQ Works contributors, [CosmiQ/apls](https://github.com/CosmiQ/apls) at commit `4a78807cafde62b773e3a1190177526853c61207` (Apache-2.0; the licence is kept in `source/upstream/LICENSE.txt`). Method: A. Van Etten, *City-Scale Road Extraction from Satellite Imagery v2: Road Speeds and Travel Times*, WACV 2020 ([paper](https://openaccess.thecvf.com/content_WACV_2020/html/Van_Etten_City-Scale_Road_Extraction_from_Satellite_Imagery_v2_Road_Speeds_and_WACV_2020_paper.html)). Data: the SpaceNet 3 roads dataset ([SpaceNet](https://www.spacenet.ai/spacenet-roads-dataset/), CC BY-SA 4.0; the GeoJSON, proposal CSV and pickled graphs are the copies shipped in the Apache-2.0 repository at that commit and are redistributed here with attribution under the same terms; the RGB image is replaced by a georeference stub, see section 4).

Fixture sizes and SHA-256 values are in [`inputs/fixture-manifest.json`](inputs/fixture-manifest.json): the GeoJSON is 18,526 bytes and the proposal CSV 6,481 bytes, as stated in the issue; the original TIFF (2,889,592 bytes, SHA-256 `b8edfac1…08b3f`) is recorded but not shipped. The software environment is Debian bookworm packages at pinned versions (GDAL 3.6.2, NumPy 1.24.2, NetworkX 2.8.8, GeoPandas 0.12.2, ...) on a digest-pinned base image, plus `utm` 0.7.0 from PyPI.

Issue: [UFFeScience/akoflow-community-explorer#66](https://github.com/UFFeScience/akoflow-community-explorer/issues/66).

## 3. Workflow

Seven activities.

| Activity | Depends on | What it does |
| --- | --- | --- |
| `prepare` | none | Checks fixture sizes and SHA-256 against the recorded values (and the stub's georeference against the original's), records git blob IDs, loads both pickled graphs and records node and edge counts, total length in metres and missing edge weights. |
| `apls-snap-02`, `apls-snap-04`, `apls-snap-08` | `prepare` | Independent runs of the upstream `apls.py` with max snap distance equal to the TOPO hole size of 2, 4 and 8 m (4 m is the reference setting), length-weighted. Each emits both directional scores, the combined score, TOPO and SP values and a log tail. |
| `controls` | `prepare` | Calls the upstream path-difference primitive on a synthetic A-B-C chain (100 m edges): identical, disconnected, 1.5 times longer and 5 times longer proposal paths, against an expectation computed separately. |
| `reduce` | all above | Recomputes the combined score as the harmonic mean of the two directions and compares it with upstream, compares the reference run with the archived values, and writes the validation report. |
| `report` | all above | Draws the figure and re-emits every result in one archive, because intermediate workspaces are released after use. |

The two directions (ground truth onto proposal and proposal onto ground truth) come out of one upstream call, so the parallel branches here are snap tolerances, not directions. Each activity uses one CPU and a 960 MiB limit and has no network access or Hub credentials at run time.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/b34b7332-1202-42a1-89c2-11f78cd55021/versions/1`. The image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)); network access is needed at that step for the Debian packages and `utm`. The Dockerfile installs packages in several layers so a slow build can resume.

**Departure from the issue: georeference stub instead of the TIFF.** The metric only reads the image's size, CRS and affine transform. The 2.9 MB TIFF would be embedded in the planning context once per activity and push it past the Hub snapshot limit (24 MiB; the first complete run had a 28 MB context and could not be published). The build context therefore ships [`RGB-PanSharpen_AOI_2_Vegas_img0.tif`](source/upstream/apls/data/images/RGB-PanSharpen_AOI_2_Vegas_img0.tif) as a 10.6 KB zero-filled stub with the same 1300 × 1300 size, EPSG:4326 and transform, and `prepare` verifies those values. Scores with the stub and with the original TIFF were identical to every printed digit in a throwaway run before the final runs. No pixel data of the original is used by the metric.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit and `AKOFLOW_PROFILE=two-slot` for the 2-slot plan. Plans: [`plan-one-slot.yaml`](plan-one-slot.yaml), [`plan-two-slot.yaml`](plan-two-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). The workflow code is [`source/study.py`](source/study.py).

**Compatibility patch.** The pinned upstream code does not run unchanged on current libraries. [`source/apply_compat.py`](source/apply_compat.py) patches a copy at image build time (the pristine copy stays in the image) and records before and after SHA-256 values in `inputs/fixture-manifest.json`: `DataFrame.append` replaced by `concat`; a geometry column set before assigning a CRS; `nx.connected_component_subgraphs` and `Graph.node` replaced by their current forms; and `add_travel_time`, which returned `None` when no speed key exists, now skips the edge (the length-weighted score does not use travel time). The README command of that commit also does not run as written (`--wkt_file` is not an argument, and the GeoJSON-and-WKT mode looks for an image name the fixture does not ship); the workflow uses the pickled-graph mode (`gt_pkl_prop_pkl`) of the same fixture instead.

## 5. Inputs and outputs

Inputs: the ground-truth graph (71 nodes, 90 edges, 4,461.3 m of road) and the proposal graph (83 nodes, 108 edges, 4,748.4 m) of tile `AOI_2_Vegas_img0`, with the georeference stub of the matching RGB image. All lengths are in metres. Settings: length weight, snap distance equal to hole size, other upstream defaults.

Outputs: [`results/`](results/) holds the scores per setting, the control results, the validation report, per-activity metrics and the determinism tables; `outputs/results-bundle.tar.gz` carries the same result files; the figure is in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-apls-one-slot-r4` (7 of 7 activities completed, makespan 149.8 s) and `community-apls-two-slot-r4` (7 of 7 completed, makespan 120.1 s, ratio 1.25). Earlier attempts failed in image preparation or, for the first complete pair (r3, with the full TIFF), could not be published because of the context size; their scores were identical to these. The 1-slot run is the reference and the published one. Only 1 and 2 slots were measured because the host has 4 logical CPUs.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)): **all 5 pre-declared checks passed**: fixture sizes, hashes and the stub georeference match; no edge lacks a length; the independent harmonic mean agrees with the upstream combined score to 5.6e-17 (limit 1e-6); the four synthetic controls match the expected values; all scores are finite and in [0, 1].

| Snap = hole (m) | Ground truth onto proposal | Proposal onto ground truth | Combined (upstream) |
| ---: | ---: | ---: | ---: |
| 2 | 0.2922 | 0.3203 | 0.3056 |
| 4 (reference) | 0.8111 | 0.7081 | 0.7561 |
| 8 | 0.8938 | 0.7551 | 0.8186 |
| archived, 4 m | 0.7974 | 0.6837 | 0.7362 |

**Unmet criterion, reported as a result:** the reference run does **not** reproduce the archived values within 1e-6. The differences are +0.0137, +0.0244 and +0.0199 (about 1.7%, 3.6% and 2.7% relative). The archived file does not state its input mode, library versions or settings, so this is a compatibility-patched run on modern libraries and not a like-for-like replay. The comparison with a clean legacy run could not be made. The score depends strongly on the snap tolerance: at 2 m the graphs barely match (0.31), while 4 m and 8 m give 0.76 and 0.82.

Determinism ([`results/determinism-scores.csv`](results/determinism-scores.csv)): the three APLS scores are identical between the one-slot and two-slot runs for every setting. TOPO F1 and the SP value are **not** identical (for example TOPO F1 0.622 and 0.612 at 4 m), because upstream samples random measurement points; they are reported but not used for any check. The file-level table [`results/determinism.csv`](results/determinism.csv) therefore shows 3 of 7 files identical.

Controls ([`results/control-results.json`](results/control-results.json)): identical paths score 1.000; a proposal with node C unreachable scores 0.333; a path 1.5 times longer scores 0.500; 5 times longer scores 0.333 (the relative error is clipped to 1).

Scaling: the two-slot run was 1.25 times faster than the one-slot run (120.1 s against 149.8 s). The `prepare` activity took 10.0 s in the one-slot run and 1.5 s in the two-slot run, and the same activity took 24.1 s and 1.7 s in the earlier r3 pair; the cause was not investigated (a cold container start is one possibility), so the ratio may overstate what a second slot alone gives. Only 1 and 2 slots were measured.

Resources: [`results/activity-metrics.csv`](results/activity-metrics.csv) and [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv) hold every observed sample. Observed peak memory was 277 MiB (one slot) and 186 MiB (two slots). Docker samples about every 10 s, so many activities have a single sample, CPU seconds are estimates and memory peaks are observed values, not true peaks. Activities without a memory sample (one in the one-slot run, two in the two-slot run) are marked “not collected”.

Scope: one image tile, one proposal, three snap tolerances and one run per profile.

## 7. Images and walkthrough

![APLS scores and controls](assets/apls-scores-and-controls.png)

Left: directional and combined APLS at three snap tolerances; the dotted lines are the archived values from the repository's sample output. Right: the synthetic A-B-C chain controls and their scores.

![Workflow DAG and measured 1-slot and 2-slot timelines](assets/dag-and-slot-timeline.png)

The DAG and the measured timelines of the two daemon runs; the three APLS runs and the controls are the parallel branches. The gaps between activities are container preparation.
