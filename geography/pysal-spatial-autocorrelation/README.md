# Spatial autocorrelation on a synthetic lattice with PySAL

This benchmark compares three ways to summarize spatial structure. Global Moran’s I and Geary’s C describe the whole lattice. Local Moran’s I classifies local associations. Getis–Ord Gi* measures clusters of high and low values.

![Three synthetic inputs: planted clusters, alternating checkerboard and independent noise](assets/inputs.png)

The inputs are three 16 × 16 synthetic lattices. The first contains planted high and low blocks with noise, the second alternates signs, and the third contains independent Gaussian noise. The seed is 42. There are no external datasets.

## Authors and reference

Sergio J. Rey, Luc Anselin, Pedro Amaral, Dani Arribas-Bel, Renan Xavier Cortes, James David Gaboardi, Wei Kang, Elijah Knaap, Ziqi Li, Stefanie Lumnitz, Taylor M. Oshan, Hu Shao, and Levi John Wolf (2022), “The PySAL Ecosystem: Philosophy and Implementation,” *Geographical Analysis* 54(3), 467–487. [DOI 10.1111/gean.12276](https://doi.org/10.1111/gean.12276). This is a method adaptation using [esda 2.10.0](https://pypi.org/project/esda/2.10.0/) under the BSD-3-Clause license. [Source and license](https://github.com/pysal/esda/tree/v2.10.0).

## Workflow

1. Generate the three synthetic fields and planted-block masks.
2. Run three independent branches. Compute global indices using Queen weights, with a Rook sensitivity check on the checkerboard. Measure Local Moran High–High and Low–Low precision on the planted field. Compute Getis–Ord Gi* analytical and permutation-standardized scores. Tests use 999 permutations and one worker.
3. Report the metrics and proposed numerical checks.

Queen counts both edges and corners. In the alternating checkerboard, diagonals connect equal values while edges connect opposite values. Rook counts only edges. Local Moran classifications use a nominal unadjusted permutation cutoff of 0.05. They are exploratory, not a multiple-testing corrected discovery map. Analytical and permutation-standardized Gi* scores have different reference distributions.

Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow using the Docker runtime. There are five activities and no network access is needed at runtime.

## Measured results

Run `pysal-four-slot-v1` completed all five activities.

![Moran scatterplots for clustered, checkerboard and noise fields](assets/global.png)

| Field and weights | Global Moran's I | Geary's C |
| --- | ---: | ---: |
| Clusters, Queen | 0.7364 | 0.2826 |
| Checkerboard, Queen | -0.0490 | 1.0449 |
| Checkerboard, Rook | -1.0000 | 1.9922 |
| Noise, Queen | -0.0346 | 1.0237 |

![LISA classifications for the synthetic clustered field](assets/lisa.png)

Local Moran identified **41** High–High cells and **46** Low–Low cells. Precision against the planted masks was **87.8%** and **78.3%**, respectively. The local-mean and global Moran indices differed by **0.002877**. The common local definition divides by sample variance, introducing a factor of (n−1)/n relative to the global normalization.

![Analytical and permutation-standardized Getis–Ord Gi* maps](assets/hotspots.png)

Analytical z means were **1.447** inside the hot block and **-1.478** inside the cold block. The corresponding permutation-standardized means were **4.099** and **-4.273**. The analytic scores had Spearman rank correlation **0.988** with the Queen neighbor lag without self.

Proposed checks not met: queen_checkerboard, lisa_precision, lisa_algebra, hotspot_z. No second scheduling profile was run.
