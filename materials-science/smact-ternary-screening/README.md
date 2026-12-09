# Ternary inorganic composition screening with SMACT

How much does a stoichiometric ceiling and the choice of oxidation-state table affect a charge-neutral search? This benchmark screens Zn–Sn–O, Cu–In–Se and Ba–Ti–O. It also screens a custom Na–K–Li control that permits only oxidation state +1. All inputs use the bundled or explicitly generated tables, with no network data at runtime.

![Ternary diagrams of screened composition ratios](assets/ternaries.png)

Each point is a distinct composition ratio, not a crystal structure. Outlined stars mark the known composition targets Zn₂SnO₄, CuInSe₂ and BaTiO₃ whether or not they are recovered by the selected rule set.

## Workflow

The first activity records the element spaces and the positive-only control table. Three analyses run independently:

- **Baseline** enumerates candidate assignments at threshold 8 using the bundled ICSD24 table. SMACT applies charge balance and the Pauling electronegativity rule. The activity independently checks charge balance and target recall.
- **Sweep** repeats enumeration at thresholds 2, 4, 6 and 8 with ICSD24 and SMACT14. Counts distinguish distinct stoichiometric ratios from alternative oxidation assignments.
- **Control** checks that three elements restricted to +1 yield no charge-neutral ternary ratio.

The report evaluates all specified scientific checks, and the last activity renders the gallery.

![Composition counts by stoichiometric ceiling and oxidation-state table](assets/sweep.png)

A table can admit a different number of assignments even for the same element space. The threshold caps the integer stoichiometric coefficients considered by the library.

![Unique stoichiometric ratios and oxidation assignments at the baseline setting](assets/counts.png)

The screening rules eliminate some implausible assignments but do not establish structure, stability or synthesizability.

## Run and inspect

Import this revision from the AkôFlow Hub and run it in real mode with Docker. The image recipe pins SMACT 4.0.2. The result CSVs contain candidate ratios, oxidation assignments and per-threshold counts. The validation JSON records the checks, and the resource CSVs describe one execution.

## Authors and references

Kinga O. Mastej, Anthony Onwuli, Alexander Moriarty, Daniel W. Davies, Ryan Nduma, Keith T. Butler, Jiwoo Lee, Masahiro Negishi, Panyalak Detrattanawichai, Alex M. Ganose, Hyunsoo Park, Rhys E. A. Goodall, Tianshu Li, and Aron Walsh (2026), “SMACT v4: Enhanced Screening and Prediction Tools for Computational Materials Design,” *Journal of Open Source Software* 11(126), 11015. [DOI](https://doi.org/10.21105/joss.11015) · [Software archive](https://doi.org/10.5281/zenodo.22941452)

Credit for the library and its bundled oxidation-state tables goes to the [SMACT contributors](https://github.com/WMD-group/SMACT). SMACT is MIT licensed. Reported results are derived from the included ICSD24 and SMACT14 data tables. Original figures are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

4 of 4 scientific checks passed. Baseline unique-ratio counts were Zn-Sn-O 184, Cu-In-Se 128, Ba-Ti-O 47. The +1-only alkali control returned 0 assignments.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| baseline | 3.52 | 39.4 | 1 |
| controls | 5.14 | 65.6 | 1 |
| render | 4.97 | 38.9 | 1 |
| report | 3.07 | 37.3 | 1 |
| stage | 12.27 | 12.7 | 1 |
| sweep | 6.52 | 47.3 | 1 |
