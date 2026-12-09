# Canonical and grand-canonical Monte Carlo for model argon

This benchmark uses **mcpy 1.5.1** and ASE's Lennard-Jones calculator to sample model argon. Canonical sampling tests the potential-energy trace of a fixed 32-atom FCC cell. Grand-canonical sampling asks how the mean number of atoms in a separate periodic box changes with temperature and reservoir chemical potential.

![Initial 32-atom FCC argon supercell](assets/input.png)

## Workflow

1. Build a periodic FCC input with a 5.26 Å lattice constant and record the parameters.
2. Run five independent activities. The canonical baseline uses 2,000 displacement trials at 300 K. Three grand-canonical activities each sample three chemical potentials, one activity per temperature. The control repeats the canonical protocol with zero displacement.
3. Join the results and render the energy, mean uptake and configuration samples.

For canonical sampling, the benchmark uses the mcpy Metropolis loop with single-point energies instead of geometry relaxation. The potential uses σ = 3.4 Å, ε = 0.0103 eV and a 7.5 Å cutoff. The grand-canonical box is 12 Å on a side and starts empty. The three chemical-potential offsets (−0.4, 0 and +0.4 eV) are relative to −0.76 eV. Each condition has 1,200 trials with equal selection weights for insertion, deletion, and displacement. Mean particle number and potential energy use the second half of each trace. The CSV acceptance columns use mcpy's conditional rates for viable proposals, with zero as the convention when no proposals of that move type were viable.

The results are for an illustrative finite Lennard-Jones model, not an experimental equation of state. The energy-stationarity check is descriptive and does not prove equilibration or independent samples. Consecutive GIF frames are accepted-chain configurations, not time-resolved dynamics. The workflow reports one measured Docker execution and does not claim cross-profile speedup or repeated-run byte identity.

## Results

All eight AkôFlow activities completed. 6 of 6 scientific checks passed. Canonical move acceptance was 26.80%; the tail mean was -1.1204 eV. The final-half versus middle-quarter difference was 1.42% of the full trace range. At 400 K, mean particle counts at increasing chemical potential were 0.00, 0.00, 12.17. The zero-displacement control had 100% acceptance and maximum energy drift 0 eV.

![Canonical energy trace and the zero-displacement control](assets/energy.png)

![Mean particle count versus temperature and reservoir chemical potential](assets/uptake.png)

![Projected canonical configurations, coloured by depth](assets/argon.gif)

[Input structure](results/input.extxyz) · [Parameters](results/spec.json) · [Validation](results/validation.json) · [Canonical trace](results/nvt.csv) · [Canonical configurations](results/nvt.extxyz) · [Grand-canonical summary](results/sweep.csv) · [Null](results/null.json)

Run `python3 scripts/create_workflow.py > workflow.json` to generate the definition, or import the published Hub version. All scientific activities run offline after Docker preparation.

## Authors and reference

Riccardo Farris, Emanuele Telari, Konstantin M. Neyman, and Albert Bruix, “mcpy: Canonical & Grand Canonical Monte Carlo for atomistic systems with machine-learning potentials,” *Journal of Open Source Software* 11(128), 11110 (2026), [doi:10.21105/joss.11110](https://doi.org/10.21105/joss.11110). The upstream code is MIT-licensed. This Community Explorer adaptation uses a classical ASE Lennard-Jones calculator, not a machine-learned potential. Synthetic structures and tables are CC0-1.0 and generated figures are CC BY 4.0.

[Upstream source](https://github.com/farrisric/mcpy/tree/v1.5.1) · [PyPI release](https://pypi.org/project/mcpy-gcmc/1.5.1/)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 6.85 | 51.2 | 1 |
| gcmc300 | 32.35 | 69.7 | 3 |
| gcmc400 | 55.62 | 69.6 | 5 |
| gcmc200 | 29.21 | 69.6 | 2 |
| baseline | 60.15 | 70.0 | 5 |
| null | 3.54 | 47.3 | 1 |
| report | 2.95 | 56.7 | 1 |
| render | 9.43 | 56.8 | 1 |
