# Recovering injected ion hops with site-analysis

Given a trajectory of Li ions in a periodic crystal, how many of the true site-to-site hops can we recover from coordinates alone? This example uses **site-analysis 1.11.0** to assign ions to fixed-radius spheres, nearest-centre Voronoi cells, and cubes defined by oxygen vertices. It compares all three against the injected transitions, measures missed assignments as a function of spherical cutoff and vibration, and tests for false hops when none were injected.

![One ion's input positions, coloured by frame, on the synthetic lattice](assets/input.png)

## Workflow

The input stage defines a 10 Å cubic periodic box, 64 candidate sites, 32 mobile ions and 200 frames. The trajectories are synthetic, not a material-specific MD simulation or experimental measurement. All branches reconstruct the same deterministic inputs from seed 202609606. Each moving scenario includes 36 scripted hops separated by five frames. The Gaussian vibration is independently sampled in the three Cartesian directions. Coordinates are wrapped to the periodic cell. The cube vertices are fixed, so this does not test distortion of a vibrating oxygen framework.

1. **Stage** renders the input lattice and records the known hop count.
2. **Baseline** compares spherical, Voronoi and polyhedral projections and exports the nonzero transition matrices.
3. **Sweep** tests all nine combinations of cutoff and vibration.
4. **Null** runs the Voronoi projection on a vibrating trajectory with no injected hops.
5. **Report** joins the outputs and evaluates the predeclared scientific checks.

The three middle activities are independent. The Docker recipe uses Python 3.12 and single-thread numerical libraries. To reproduce the workflow definition, run `python3 scripts/create_workflow.py > workflow.json` and import the definition into the installed AkôFlow Docker environment, or import the published Hub version. No network access or external credentials are required by the scientific activities after image preparation.

## Results

All five AkôFlow activities completed. 5 of 5 scientific checks passed. The injected count was 36. Spherical, Voronoi and polyhedral projections recovered 36, 36 and 36 hops respectively. The vibrating-only null produced 0 observed hops. At a 0.6 Å cutoff, the unassigned fractions at σ = 0.05, 0.15 and 0.25 Å were 0.00%, 0.05% and 12.59%.

![Recovered transition counts and the cutoff-by-vibration assignment error grid](assets/results.png)

[Validation](results/validation.json) · [Baseline](results/baseline.json) · [Transition matrices](results/transitions.csv) · [Sweep](results/sweep.csv) · [Null](results/null.json) · [Input manifest](results/truth.json)

The transition counter compares adjacent frames with both endpoints assigned. An unassigned frame is not itself counted as an inter-site transition. The demonstration uses one measured execution and does not claim cross-run byte identity or a multi-profile speedup.

## Author and reference

Benjamin J. Morgan (University of Bath and The Faraday Institution), “site-analysis: A Python package for site-projection analysis of molecular dynamics trajectories,” *Journal of Open Source Software* 11(122), 9606 (2026), [doi:10.21105/joss.09606](https://doi.org/10.21105/joss.09606). The library is MIT-licensed. The workflow and synthetic benchmark are a Community Explorer adaptation, not an artifact from the paper. The generated data and derived tables are CC0-1.0 and the generated figures are CC BY 4.0.

[Upstream source](https://github.com/bjmorgan/site-analysis) · [PyPI release](https://pypi.org/project/site-analysis/1.11.0/)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 8.81 | 12.4 | 1 |
| sweep | 30.97 | 72.5 | 3 |
| null | 6.37 | 72.7 | 1 |
| baseline | 15.42 | 55.4 | 2 |
| report | 3.97 | 41.7 | 1 |
