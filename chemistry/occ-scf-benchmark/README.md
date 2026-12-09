# Small-molecule SCF with Open Computational Chemistry

How much does the computed single-point energy of water change with the basis, and can the same calculator recover a bound minimum for molecular hydrogen? This example runs OCC's published Python binding, occpy 0.10.1, on generated Cartesian geometries.

![Water input geometry for the single-point calculations](assets/geometry.png)

The O–H distance is 0.958 Å and the H–O–H angle is 104.5°. These coordinates are fixed rather than optimized.

## Workflow

Stage writes the water geometry and hydrogen bond-length grid. Three independent activities compute neutral singlet water energies for RHF and B3LYP with STO-3G, 3-21G, and 6-31G, scan the H₂ curve at RHF/6-31G, and test energy invariance under a translation, a rotation, and both combined. Report checks the empirical energy ordering on this geometry, a bound sampled minimum near 0.74 Å, and rigid-body energy agreement within 10⁻⁸ hartree. Render makes the result figures.

![Water total energies by basis and electronic-structure method](assets/basis.png)

These basis sets are not assumed mathematically nested. The RHF ordering is tested for this calculation. An absolute B3LYP energy below an RHF energy is not a variational guarantee or a measure of which method is more accurate.

![Hydrogen relative energy as a function of H–H distance](assets/hydrogen.png)

The curve is referenced to its lowest sampled energy. The marked distance is a sampled minimum, not a geometry optimization. Restricted Hartree–Fock does not provide a quantitatively accurate dissociation limit for stretched H₂.

## Run and inspect

Import this v1 publication in AkôFlow Hub and run it with Docker. It uses the public OCC wheel and its bundled basis data. See the [water coordinates](results/water.xyz), [basis comparison](results/water.csv), [hydrogen scan](results/hydrogen.csv), [invariance control](results/control.json), and [validation](results/validation.json).

## Author and reference

Peter R. Spackman (2026), “Open Computational Chemistry (OCC) - A portable software library and program for quantum chemistry and crystallography,” *Journal of Open Source Software* 11(117), 9609. [Paper and DOI](https://doi.org/10.21105/joss.09609) · [Source repository](https://github.com/peterspackman/occ) · [Software archive](https://doi.org/10.5281/zenodo.10703204).

The upstream [GPL notice](source/LICENSE.txt) and [LGPL notice](source/COPYING.LESSER) accompany the build. No experimental dataset is used.

## Measured results

4 of 4 scientific checks passed. The H₂ sampled minimum is at 0.74 Å (-1.12675531 hartree). The maximum water rigid-body energy change is 2.84e-14 hartree. Water RHF energies: sto-3g -74.96304856 hartree, 3-21g -75.58542324 hartree, 6-31g -75.98397883 hartree.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| stage | 2.21 | 0.0 | 1 |
| control | 3.84 | — | 0 |
| scan | 2.16 | — | 0 |
| baseline | 3.36 | — | 0 |
| report | 1.02 | — | 0 |
| render | 3.99 | 32.6 | 1 |
