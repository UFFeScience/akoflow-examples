# Atomic populations and bond orders with cclib

Do different population analyses conserve electrons and agree on the direction of charge transfer? This workflow compares three analytic electronic-structure fixtures. A symmetric two-site model and a polar two-site model share an atomic-orbital overlap of 0.65. Their occupied states differ by a rotation in an orthogonalized representation. A dissociated four-orbital control has identity overlap and one doubly occupied orbital on each site.

These are synthetic matrices, not electronic-structure calculations on real molecules. The site reference charges are effective valence counts, and the polar case does not model any specified pair of elements.

![Atomic partial charges reported by three population methods](assets/charges.png)

A positive partial charge means the population assigned fewer electrons than the reference count. The three methods are not expected to give identical magnitudes on the polar fixture.

## Workflow

The staging activity constructs the overlap and molecular-orbital coefficient matrices, with orbitals orthonormal in the overlap metric. Three analyses then run in parallel:

- **Population** compares C-squared, Mulliken and Löwdin populations and checks total electron counts.
- **Bonds** computes the overlap-weighted density trace, Mayer bond order and the closed-shell occupied overlap population.
- **Invariance** reverses the atomic-orbital index order, while maintaining the same atom identities and occupations. Mulliken, Löwdin and Mayer results are compared against the original ordering.

The report evaluates the proposed thresholds and the final activity creates the plots.

![Mayer and overlap populations and density-trace residuals](assets/bonds.png)

Mayer bond order and overlap population are different quantities. The dissociated control should have zero intersite value for both.

![Absolute changes under reversal of the atomic-orbital basis order](assets/invariance.png)

Zero or smaller-than-floor numerical changes are plotted at 1e-17. The threshold is 1e-6.

## Run and inspect

Import this version from the Hub and run it with Docker in real mode. The recipe pins cclib 1.8.1 and the numerical analysis dependencies. The validation JSON and summary CSV contain the measured residuals and estimates. This benchmark constructs cclib data objects directly and does not exercise any quantum-chemistry output parser.

## Authors and reference

Noel M. O’Boyle, Adam L. Tenderholt, and Karol M. Langner (2008), “cclib: A library for package-independent computational chemistry algorithms,” *Journal of Computational Chemistry* 29(5), 839–845. [DOI](https://doi.org/10.1002/jcc.20823)

The algorithms are provided by the [cclib contributors](https://github.com/cclib/cclib), under BSD-3-Clause. The generated fixtures are offered under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), and the original figures are licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

5 of 6 scientific checks passed. Mayer bond orders (symmetric, polar, and dissociated) were 1.000, -0.013, 0.000. Largest basis-order change was 6.66e-16. Checks outside target: polar.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| bonds | 4.46 | 40.3 | 1 |
| invariance | 5.06 | 31.4 | 1 |
| population | 5.12 | 33.8 | 1 |
| render | 5.79 | 40.5 | 1 |
| report | 3.78 | 37.5 | 1 |
| stage | 7.19 | 24.3 | 1 |
