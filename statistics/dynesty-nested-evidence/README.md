# Bayesian evidence with static and dynamic nested sampling

Can nested sampling estimate Bayesian evidence and recover posterior structure when the answer is known? This workflow uses a normalized correlated three-dimensional Gaussian, a two-dimensional equal-weight Gaussian mixture and a flat-likelihood control, all on a uniform box prior from −5 to +5 per coordinate. There are no observed inputs.

![Estimated and analytic log evidences for the two targets](assets/evidence.png)

Error bars represent one uncertainty reported by the sampler. The analytic evidence is the probability mass of the likelihood inside the prior box divided by its volume. For the correlated Gaussian, the workflow bounds the omitted mass with the sum of marginal tails.

## Workflow

The first activity stages the analytical specification. Three branches run independently. The static sampler fits the correlated Gaussian. The dynamic sampler fits the same Gaussian and a two-mode mixture, allowing up to two additional batches. The control branch checks the evidence of a constant likelihood and repeats the Gaussian fit with 10 added to all log-likelihood values. Each fit starts from seed 42 with 400 live points and an initial evidence stopping tolerance of 0.05. The report evaluates the specified tolerances and the last activity draws the figures.

![Weighted posterior samples from the bimodal target](assets/bimodal.png)

The weighted histogram shows probability mass, with crosses marking the analytic Gaussian component centres.

![Posterior effective sample size and likelihood calls](assets/sampling.png)

The comparison uses posterior importance-weight effective sample size. The two algorithms do not consume equal likelihood-call budgets, and this one-seed experiment does not establish relative efficiency in general.

## Run and inspect

Import this revision from the AkôFlow Hub and run in real mode with Docker. The recipe pins dynesty 3.2.0. The validation JSON contains the estimates and controls, and the summary CSV records the evidence, its reported uncertainty, effective sample size, and likelihood calls.

## Author and reference

Joshua S. Speagle (2020), “dynesty: a dynamic nested sampling package for estimating Bayesian posteriors and evidences,” *Monthly Notices of the Royal Astronomical Society* 493(3), 3132–3158. [DOI](https://doi.org/10.1093/mnras/staa278)

The sampler is provided by the [dynesty contributors](https://github.com/joshspeagle/dynesty) under the MIT license. The benchmark specification is synthetic and the original figures are offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Measured results

6 of 6 scientific checks passed. Static and dynamic Gaussian log-evidence estimates were -6.893 and -6.903, against -6.908. The positive mixture mode had posterior weight 0.491. The shift test changed log evidence by 10.00000.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| controls | 28.33 | 63.5 | 3 |
| dynamic | 37.67 | 71.6 | 3 |
| render | 4.51 | 48.5 | 1 |
| report | 2.89 | 48.4 | 1 |
| stage | 3.29 | 44.8 | 1 |
| static | 19.40 | 61.0 | 2 |
