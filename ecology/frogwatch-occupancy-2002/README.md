# Frogwatch occupancy under imperfect detection

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-62-frogwatch-occupancy?version=1) · `akoflow://hub/publications/92511cb6-5140-42c3-b867-01e0a6940c07/versions/1`

This AkôFlow workflow reanalyzes the two-species Maryland Frogwatch example in
MacKenzie et al. (2002). It fits the four Table 1 combinations of constant or
pond-habitat-dependent occupancy and constant or temperature-dependent
detection to American toad and spring peeper survey histories. It keeps survey
absences distinct from days when a site was not visited.

## Scientific source and scope

Darryl I. MacKenzie, James D. Nichols, Gideon B. Lachman, Sam Droege, J. Andrew
Royle, and Catherine A. Langtimm, “Estimating Site Occupancy Rates When
Detection Probabilities Are Less Than One,” *Ecology* 83 (2002), 2248–2255,
[doi:10.1890/0012-9658(2002)083[2248:ESORWD]2.0.CO;2](https://doi.org/10.1890/0012-9658%282002%29083%5B2248%3AESORWD%5D2.0.CO%3B2).
The workflow uses the authors' archived data, code description, and model
definitions from [Ecological Archives E083-041](https://esapubs.org/archive/ecol/E083/041/suppl-1.htm).

The input is Figshare article [10.6084/m9.figshare.3522362.v1](https://doi.org/10.6084/m9.figshare.3522362.v1),
identified as CC0 1.0. `data/manifest.json` records the original archive MD5
and checksums for each extracted input. The archived records contain 29 sites
per species; 10 American toad sites and 24 spring peeper sites have at least
one detection. Mean visits are 8.9 and 9.6 per site. Temperature is
standardized over surveyed site-days only; zero values on unvisited days are
placeholders and are not treated as observations.

## Workflow

Two independent activities fit all four occupancy/detection models, one per
species. A third activity joins the results and renders `occupancy-models.png`.
Each fit uses `unmarked` 1.5.2 and an independent implementation of the
site-history likelihood. It verifies the two log-likelihoods agree within
`1e-5`. A fixed-seed, 200-replicate nonparametric site bootstrap estimates the
standard error of the mean site occupancy. The model formulas, AIC differences,
weights, estimates, bootstrap results, counts, and checks are exported as JSON
and CSV.

The build uses R 4.4.2 from a digest-pinned `rocker/r-ver` image. `unmarked`
1.5.2 is included as a checksummed source archive; the Docker recipe installs
its declared R dependencies during image preparation. The only network use is
that image-preparation installation. Scientific activities have no network
access, Hub credentials, or host Docker socket.

## Measured results

The installed AkôFlow daemon ran `community-frogwatch-occupancy-one-slot-v3`
with all three activities completed. The two model-fit activities took 290.0 s
for American toad and 128.9 s for spring peeper; aggregation took under one
second. The run makespan was 461.2 s. The daemon captured CPU and memory samples
for each activity; the two model fits averaged about one CPU core and peaked at
271 MB and 277 MB, respectively. The aggregate activity peaked at 125 MB. The
Hub execution capture includes the activity metrics, execution events, logs,
and generated file references.

| Species | Model | ΔAIC | Weight | Mean occupancy (ψ) | Site-bootstrap SE |
| --- | --- | ---: | ---: | ---: | ---: |
| American toad | ψ(habitat), p(temperature) | 0.00 | 0.303 | 0.495 | 0.124 |
| American toad | ψ(.), p(temperature) | 0.42 | 0.246 | 0.493 | 0.128 |
| American toad | ψ(habitat), p(.) | 0.49 | 0.237 | 0.488 | 0.121 |
| American toad | ψ(.), p(.) | 0.70 | 0.214 | 0.492 | 0.125 |
| Spring peeper | ψ(habitat), p(temperature) | 0.00 | 0.703 | 0.841 | 0.080 |
| Spring peeper | ψ(.), p(temperature) | 1.72 | 0.297 | 0.848 | 0.079 |
| Spring peeper | ψ(habitat), p(.) | 40.49 | <0.001 | 0.842 | 0.074 |
| Spring peeper | ψ(.), p(.) | 42.18 | <0.001 | 0.849 | 0.074 |

![Table 1 occupancy estimates and bootstrap uncertainty](./assets/occupancy-models.png)

The plot shows the eight fitted model means and site-bootstrap standard errors.
Dashed lines show the observed fraction of sites with at least one detection.
Detailed model fits and the exact run record are in [`evidence/summary.json`](./evidence/summary.json), [`evidence/table1-results.csv`](./evidence/table1-results.csv), and [`evidence/run-one-slot-v3.json`](./evidence/run-one-slot-v3.json). Per-activity CPU/memory series: [American toad](./evidence/metrics-fit-american-toad-v3.json), [spring peeper](./evidence/metrics-fit-spring-peeper-v3.json), and [aggregation](./evidence/metrics-aggregate-v3.json). This workflow audits the published example; it does not estimate current amphibian distributions.

## Run with AkôFlow

Register the portable build context, then register the environment scope,
workflow, and one-slot plan with `./run.sh`. Set `AKOFLOW_SUBMIT=1` to submit
the preflighted run. `AKOFLOW_PROFILE=two-slot` selects the two-slot comparison;
the same source data, formulas, bootstrap seed, and solver settings are retained.

The versioned URI and receipt are recorded in [`evidence/hub-publication.json`](./evidence/hub-publication.json). The execution is complete; anonymous import on a clean installation remains pending.

## Credits and software

Scientific attribution belongs to MacKenzie and coauthors; the dataset was
collected by volunteers in Frogwatch USA. This workflow is original MIT-
licensed packaging and validation code. `unmarked` is GPL (>= 3); see
[`THIRD_PARTY_NOTICES.md`](./THIRD_PARTY_NOTICES.md).
