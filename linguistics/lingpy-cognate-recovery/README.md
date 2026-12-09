# Phonetic alignment and cognate recovery with LingPy

Can a sound-class aligner recover known relationships between words after regular sound changes? This benchmark creates four fictional sister languages for 40 synthetic concept IDs, with known cognate sets and controlled lexical replacements. A second wordlist assigns independently generated forms to the same concepts as a null control.

![Examples of aligned synthetic IPA forms in four fictional sister languages](assets/alignments.png)

After generation, three independent activities compare sound-class alignment (SCA) with Needleman–Wunsch token mismatch distance, fit SCA and LexStat cognate clusters with UPGMA, and evaluate the null list with the SCA pipeline. LexStat estimates correspondence scores using 1,000 randomizations. The final activities check separation between cognate and unrelated form distances and render summary figures.

![Normalized phonetic distance distributions for cognates, replacements and null pairs](assets/distances.png)

![B-Cubed precision, recall and F-score for the structured and null wordlists](assets/bcubed.png)

This is a synthetic control, not a claim about any real language or language family. Clustering is within concepts. In the null list, every gold cluster is a singleton, so we also report the fraction of cross-language pairs grouped together. One execution profile is used.

## Authors and references

Johann-Mattis List, Mary Walworth, Simon J. Greenhill, Tiago Tresoldi, and Robert Forkel (2018), *Sequence comparison in computational historical linguistics*, **Journal of Language Evolution** 3(2), 130–144, [DOI 10.1093/jole/lzy006](https://doi.org/10.1093/jole/lzy006). See the [LingPy 2.6.14 release](https://pypi.org/project/lingpy/2.6.14/), the [LexStat documentation](https://lingpy.readthedocs.io/en/latest/docu/compare/lexstat.html) and the [cognate evaluation documentation](https://lingpy.org/docu/evaluate/acd.html). LingPy retains its GPL-3.0 terms.

The benchmark adapts these methods with original, synthetic IPA wordlists. The generated TSVs and figures may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import it with a local Docker runtime. The workflow uses pinned Python packages and no runtime network access.

## Measured results

2 of 3 scientific checks passed. B-Cubed F-score: SCA 1.000, LexStat 1.000. The mean SCA separation between replacements and true cognates was 0.628; the unrelated null mean was 0.658. Checks outside target: null_calibration.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| alignment | 7.81 | 37.7 | 1 |
| cognates | 13.11 | 57.8 | 1 |
| control | 8.41 | 58.1 | 1 |
| render | 6.16 | 39.8 | 1 |
| report | 4.85 | 36.4 | 1 |
| stage | 6.68 | 33.2 | 1 |
