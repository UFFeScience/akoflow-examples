# Orbital conservation and integrator comparisons with REBOUND

How do adaptive and fixed-step integrators conserve energy and angular momentum in the same gravitational problem? This benchmark builds four analytical initial conditions. It uses an eccentric binary with initial eccentricity 0.5, a circular binary, an outer Solar System analogue, and two planets with an initial orbital period ratio near 2:1. The systems are synthetic and do not use an ephemeris.

![Planetary trajectories over the first twenty simulated years](assets/orbits.gif)

The animation shows actual heliocentric trajectory samples from the near-2:1 pair, with short trails. A near-commensurate period ratio alone does not establish resonant libration.

## Workflow

The first activity stages the initial conditions. Three analyses then run independently:

- **Conservation** compares IAS15, WHFast and Leapfrog over 100 eccentric binary orbits. Both fixed-step methods use the same step of 0.01 in simulation units.
- **Outer planets** compares IAS15 and WHFast over 1,000 years for stability of orbital elements and conservation of total angular momentum.
- **Controls** compares the IAS15 circular orbit with the analytical radius and period and tracks eccentricity in the near-2:1 pair.

A report evaluates the tolerances and the final activity renders the plots and animation. Length is in AU, mass in solar masses, and time is in years divided by 2π in the simulation. Fixed-step outputs use the actual integrated times and are not forced to a shortened final step. The 100-orbit test reports sampled maxima and compares the two half-run envelopes, not a proof of indefinite boundedness.

![Relative energy and angular momentum errors in the eccentric binary](assets/conservation.png)

The logarithmic axes floor values smaller than 1e-18 for display only.

![Osculating eccentricities over one thousand years](assets/secular.png)

The small differences between integrators can be hidden where their curves overlap. Relative changes in the semimajor axes are recorded separately in the validation JSON.

![Circular radius residual and eccentricity of the near-2:1 pair](assets/controls.png)

## Run and inspect

Import this revision from the AkôFlow Hub and run with Docker in real mode. The recipe pins REBOUND 5.2.4. The validation JSON and summary CSV contain the measured errors and thresholds. The resource CSVs report one actual Docker run.

## Authors and references

Hanno Rein and Shang-Fei Liu (2012), “REBOUND: an open-source multi-purpose N-body code for collisional dynamics,” *Astronomy & Astrophysics* 537, A128. [DOI](https://doi.org/10.1051/0004-6361/201118085)

Hanno Rein and David S. Spiegel (2015), “IAS15: a fast, adaptive, high-order integrator for gravitational dynamics, accurate to machine precision over a billion orbits,” *Monthly Notices of the Royal Astronomical Society* 446, 1424–1437. [DOI](https://doi.org/10.1093/mnras/stu2164)

Hanno Rein and Daniel Tamayo (2015), “WHFast: a fast and unbiased implementation of a symplectic Wisdom–Holman integrator for long-term gravitational simulations,” *Monthly Notices of the Royal Astronomical Society* 452, 376–388. [DOI](https://doi.org/10.1093/mnras/stv1257)

Credit for the integrators goes to the [REBOUND contributors](https://github.com/hannorein/rebound). REBOUND and the workflow's analysis source are GPL-3.0-only. The [full license](source/COPYING) is bundled. The original plots and animation are offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

3 of 5 scientific checks passed. Peak relative energy errors (IAS15, WHFast, Leapfrog) were 1.78e-15, 8.06e-14, 6.42e-05. The circular radius and period errors were 4.44e-16 AU and 8.53e-14 simulation time units. Checks outside target: whfast_bound, outer_stability.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| conservation | 4.79 | 33.7 | 1 |
| controls | 4.26 | 47.2 | 1 |
| render | 18.21 | 95.2 | 2 |
| report | 2.51 | 36.2 | 1 |
| secular | 4.68 | 46.5 | 1 |
| stage | 4.54 | 28.5 | 1 |
