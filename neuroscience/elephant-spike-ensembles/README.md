# Spike-train regularity and synchrony with Elephant

Can estimators distinguish regular firing from shared firing when the nominal rate is the same? This synthetic benchmark compares three ensembles of 20 spike trains, each recorded for 20 seconds at a nominal rate of 20 Hz. The ensembles are independent Poisson, independent Gamma renewal with shape 4, and a compound Poisson ensemble with single-neuron and all-neuron events. In the last ensemble, the model assigns 30% of each neuron's expected rate to shared events. No biological recording or external dataset is used.

![Rasters of the three generated datasets](assets/raster.png)

The first two seconds of the inputs show how regular Gamma intervals differ from Poisson firing. Shared events appear as vertical alignments in the correlated ensemble.

## Workflow

Staging generates the three ensembles with seed 42. Three branches run independently:

- **Regularity** measures the interspike interval coefficient of variation and local variation. It estimates count Fano factors across non-overlapping one-second windows within each train.
- **Rates** uses a Gaussian kernel with 50 ms standard deviation, evaluated every 10 ms. It also records rates from total counts.
- **Synchrony** measures pairwise Pearson correlation of 10 ms counts and Van Rossum distance with a 20 ms time constant.

A report checks proposed target ranges and records estimates. The final activity renders the figures.

![Regularity statistics and smoothed population firing rates](assets/regularity-rates.png)

The rate traces show the first five seconds. The checks use the entire 20-second record. A finite window does not have to reach the Gamma renewal process's asymptotic Fano factor.

![Pairwise count correlation matrices for all three ensembles](assets/synchrony.png)

Diagonals are omitted. All panels use the same scale. Correlation in this example reflects the shared-event generator, not a claim about physiological coupling.

## Run and inspect

Import this revision from the AkôFlow Hub, select a Docker environment, and run in real mode. The bundled image recipe pins Elephant 1.2.1 and its numerical dependencies. See the generated validation JSON for all checks and the summary CSV for the cross-ensemble measurements. Results describe a single seeded run.

## Authors and references

Michael Denker, Alper Yegenoglu, and Sonja Grün (2018), “Collaborative HPC-enabled workflows on the HBP Collaboratory using the Elephant framework,” *Neuroinformatics 2018*, P19. [DOI](https://doi.org/10.12751/incf.ni2018.0019)

Credit for the analysis library goes to the [Elephant contributors](https://github.com/NeuralEnsemble/elephant), RRID:SCR_003833. [Software archive DOI](https://doi.org/10.5281/zenodo.1186602)

Elephant is distributed under BSD-3-Clause. The synthetic inputs are offered under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Original figures are licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

10 of 10 scientific checks passed. Poisson and Gamma ISI CV were 0.995 and 0.492. Mean pairwise count correlation was 0.001 for independent Poisson and 0.284 for the shared-event ensemble.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| rates | 7.52 | 52.9 | 1 |
| regularity | 8.44 | 64.6 | 1 |
| render | 7.94 | 54.8 | 1 |
| report | 4.47 | 47.1 | 1 |
| stage | 6.00 | 47.3 | 1 |
| synchrony | 4.66 | 66.3 | 1 |
