# Synthetic tandem mass-spectrum matching with matchms

When precursor and fragment peaks move together, ordinary cosine similarity can miss related spectra. This benchmark makes that effect measurable using 20 synthetic families, each with a reference, a noisy replicate, and a shifted surrogate. The surrogate shifts the precursor and signal fragments by 14.01565 Da. These are synthetic peak lists, not identified molecules.

![Reference spectrum mirrored against its mass-shifted counterpart](assets/mirror.png)

The workflow generates and filters 60 spectra. Filtering removes peaks outside 10–1,000 Da, normalizes to unit maximum intensity and requires at least five peaks. Three independent activities then compute full score and match-count matrices using CosineGreedy, ModifiedCosine and NeutralLossesCosine at 0.01 Da tolerance. The evaluator checks both directions independently and measures shifted-family retrieval over all 400 reference–surrogate pairs. The final activity renders the figures.

![Full similarity matrices ordered by synthetic family](assets/heatmaps.png)

![ROC curves for recognizing the 20 designated shifted analogs among 380 unrelated pairs](assets/retrieval.png)

The controlled mass shift isolates one scoring behavior. Real spectra can include unchanged peaks, different fragmentation channels, experimental noise and co-elution. This benchmark is not evidence of structural identification or performance on experimental libraries. The workflow uses one execution profile.

## Authors and references

Florian Huber, Stefan Verhoeven, Christiaan Meijer, Hanno Spreeuw, Efraín Castilla, Cunliang Geng, Justin van der Hooft, Simon Rogers, Adam Belloum, Faruk Diblen, and Jurriaan Spaaks (2020), *matchms – processing and similarity evaluation of mass spectrometry data*, **Journal of Open Source Software** 5(52), 2411, [DOI 10.21105/joss.02411](https://doi.org/10.21105/joss.02411). The workflow uses the Apache-2.0 [matchms 1.0.0 release](https://github.com/matchms/matchms/tree/1.0.0) and its documented peak matching methods.

The peak lists, tables and figures are original synthetic benchmark artifacts. They may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer. No external MS/MS or chemical identity database is required.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import the definition with the local Docker runtime. The image pins the analysis stack, and the activities run offline.

## Measured results

4 of 4 scientific checks passed. On the shifted pairs, mean CosineGreedy was 0.0000, versus 0.9996 for ModifiedCosine. ModifiedCosine had retrieval AUC 1.000.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| evaluate | 7.58 | 36.0 | 1 |
| filter | 9.25 | 39.0 | 2 |
| greedy | 29.75 | 237.4 | 3 |
| losses | 34.22 | 230.8 | 3 |
| modified | 71.62 | 269.2 | 6 |
| render | 9.39 | 43.4 | 1 |
| stage | 20.50 | 15.7 | 1 |
