# Nonlinear time-series networks with pyunicorn

Which features of a time series survive when it is converted into a graph? This benchmark compares a sine wave, the Lorenz-63 system and Gaussian white noise. Each synthetic series has 800 samples. The workflow uses fourth-order Runge–Kutta for Lorenz-63, discards its first 2,000 integration steps and uses seed 42 for the random controls. No observational data are used.

![Input time series and their recurrence matrices](assets/recurrence.png)

The top row shows the actual generated inputs. In the bottom row a dark point links nearby states in a three-dimensional delay embedding. Bright and dark structures in the matrices distinguish repeated trajectories from dispersed states.

## Workflow

The staging activity generates the three signals. Three independent activities then run in parallel:

- **Recurrence networks.** Use three delay coordinates spaced five samples apart and target a recurrence rate of 0.05. Compare transitivity, edge density, average path length and assortativity.
- **Visibility graphs.** Build natural visibility graphs directly from the scalar series and inspect connectivity, clustering and degree distributions.
- **Shuffled null.** Shuffle the Lorenz amplitudes 20 times, then re-embed each shuffled series. Re-embedding matters because shuffling an unembedded amplitude sequence only relabels a recurrence graph. The shuffle tests temporal ordering, not nonlinearity against a linear autocorrelated null.

The report evaluates the proposed thresholds. The final activity renders the figures.

![Complementary cumulative natural-visibility degree distributions](assets/visibility.png)

The curves show what fraction of samples connect to at least the indicated number of visible points.

![Lorenz recurrence transitivity versus shuffled controls](assets/surrogate.png)

The empirical upper-tail p-value uses the add-one correction. With 20 surrogates its smallest possible value is 1/21. This small synthetic benchmark does not establish general discriminator accuracy.

## Run and inspect

Import this revision from the AkôFlow Hub, choose a Docker environment, and run in real mode. The container builds pyunicorn 1.0.0 from the upstream distribution. Read the numerical checks in the generated validation JSON and the cross-regime statistics in the summary CSV. The execution metrics refer to one observed run.

## Authors and references

Jonathan F. Donges, Jobst Heitzig, Boyan Beronov, Marc Wiedermann, Jakob Runge, Qing Yi Feng, Liubov Tupikina, Veronika Stolbova, Reik V. Donner, Norbert Marwan, Henk A. Dijkstra, and Jürgen Kurths (2015), “Unified functional network and nonlinear time series analysis for complex systems science: The pyunicorn package,” *Chaos* 25, 113101. [DOI](https://doi.org/10.1063/1.4934554)

Edward N. Lorenz (1963), “Deterministic Nonperiodic Flow,” *Journal of the Atmospheric Sciences* 20, 130–141. [DOI](https://doi.org/10.1175/1520-0469%281963%29020%3C0130%3ADNF%3E2.0.CO%3B2)

The analysis uses [pyunicorn v1.0.0](https://github.com/pik-copan/pyunicorn/tree/v1.0.0), licensed BSD-3-Clause. The synthetic input and original figures are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

6 of 6 scientific checks passed. Recurrence transitivity (periodic, Lorenz-63, noise) was 1.000, 0.659, 0.470. The shuffled null gave an upper-tail empirical p of 0.0476.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| null | 7.34 | 36.6 | 1 |
| recurrence | 7.19 | 35.3 | 1 |
| render | 7.44 | 38.9 | 1 |
| report | 2.86 | 39.5 | 1 |
| stage | 8.62 | 22.7 | 1 |
| visibility | 8.55 | 35.1 | 1 |
