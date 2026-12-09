# Motifs, discords, and regimes with STUMPY

A matrix profile records how close each window in a time series is to
its nearest nontrivial neighbor. Low distances can reveal repeated motifs.
High distances can flag unusual windows. The neighbor indices can also
identify when recurring patterns change.

1. Generate three 2,000-sample fixtures with seed 42. Plant two copies of
   a motif and an isolated discord, a change in oscillation frequency, and
   a joint motif across two channels.
2. Run three independent branches. Use STUMP for the univariate profile,
   FLUSS for the corrected arc curve and sampling boundary, and MSTUMP
   for the one- and two-dimensional profiles and the joint subspace.
3. Compare the recovered indices with the planted truth, then render the
   raw fixtures, profile distances and segmentation.

The window length is fixed at 50 and the profile uses z-normalized
distance. Positions are window starts, not centers. A high discord
score depends on the background distribution and window length. These
fixtures test known cases and do not establish event-detection accuracy
on arbitrary real signals.

## Author and reference

Sean M. Law (2019),
[STUMPY: A Powerful and Scalable Python Library for Time Series Data Mining](https://doi.org/10.21105/joss.01504),
*Journal of Open Source Software*, 4(39), 1504. This workflow uses
[STUMPY 1.14.1](https://pypi.org/project/stumpy/1.14.1/) under BSD-3-Clause.
Preserve the upstream notices when redistributing the package. All
series are synthetic and generated locally.

## Run

Import v1 and use the installed CPU Docker profile
`community-docker-4slots`. Three analysis activities can overlap with
one worker thread each. The time measurements include first-call Numba
compilation. There is no separate slot-equivalence replay.

## Measured results

The univariate motif starts were [320, 740] with distance 0.1239. The highest discord score was 7.10 times the median. FLUSS located the change 33 samples from the planted boundary. Joint motif starts were [420, 1420]. 6 of 8 scientific checks passed. Checks outside target: discord_index, fluss_boundary.

![Univariate fixture, planted motifs and discord, and recovered indices](assets/motif.png)

Univariate fixture, planted motifs and discord, and recovered indices.

![Corrected arc curve and planted versus recovered regime change](assets/fluss.png)

Corrected arc curve and planted versus recovered regime change.

![Two-channel fixture and one- and two-dimensional matrix profiles](assets/multi.png)

Two-channel fixture and one- and two-dimensional matrix profiles.
