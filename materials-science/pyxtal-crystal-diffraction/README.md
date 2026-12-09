# Crystal generation and powder diffraction with PyXtal

Can symmetry-constrained crystal generation preserve the requested composition and produce distinct powder diffraction patterns? This benchmark generates synthetic MgO, Si and TiO₂ structures and analyses model silicon polymorphs. The fixtures are not energy-relaxed or experimentally characterized, so their symmetry is not a claim of physical stability.

![Representative symmetry-constrained atomic arrangements](assets/structures.png)

Colours distinguish species within each panel. The orthorhombic TiO₂ fixture uses four Ti and eight O atoms to accommodate the chosen space group.

## Workflow

Staging writes the target groups, species, counts and seeds. Three analyses then run independently:

- **Generation** requests groups 225, 194, 62 and 1, verifies exact composition and compares the recovered group and atomic distances against tolerance rules.
- **Diffraction** simulates Cu Kα patterns for fixed-lattice diamond silicon, a hexagonal silicon model and a triclinic control. Repeated diamond generation uses different seeds but the same lattice and fixed Wyckoff site. Cosine similarity uses normalized, broadened patterns on a shared angle grid.
- **Invariance** rotates the diamond lattice, scales it by 1.05, and checks peak positions against the Bragg-law prediction. An over-packed generation attempt tests rejection with one bounded generation call. A 90-second timeout is recorded as inconclusive and does not count as rejection.

The report evaluates the stated tolerances and the final activity renders the figures.

![Simulated powder patterns for three synthetic silicon structures](assets/patterns.png)

Curves use the same wavelength and a fixed display broadening. This comparison is not an instrument calibration.

![Diffraction peaks before and after uniform lattice scaling](assets/bragg.png)

Increasing lattice spacing shifts corresponding Bragg peaks to smaller angles at fixed wavelength.

## Run and inspect

Import this revision from the AkôFlow Hub and run in real mode with Docker. The recipe pins PyXtal 1.1.5 and Spglib 2.8.0. The validation JSON stores checks and the peak CSV lists simulated diffraction results. Execution telemetry describes one real run.

## Authors and reference

Scott Fredericks, Kevin Parrish, Dean Sayre, and Qiang Zhu (2021), “PyXtal: A Python library for crystal structure generation and symmetry analysis,” *Computer Physics Communications* 261, 107810. [DOI](https://doi.org/10.1016/j.cpc.2020.107810)

Credit for crystal generation and diffraction goes to the [PyXtal contributors](https://github.com/qzhu2017/PyXtal) under the MIT license. Generated crystal inputs are offered under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) and original figures under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

4 of 5 scientific checks passed. Powder-pattern cosine similarity was 1.000 for the diamond repeat and 0.113 for diamond versus triclinic. Maximum Bragg scaling residual was 2.22e-16. Checks outside target: packed.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| diffraction | 8.06 | 49.0 | 1 |
| generation | 9.10 | 55.0 | 1 |
| invariance | 96.94 | 220.6 | 9 |
| render | 6.06 | 49.5 | 1 |
| report | 3.99 | 49.6 | 1 |
| stage | 13.38 | 111.1 | 2 |
