# Biotite alignment, UPGMA/NJ phylogeny and k-mer distances on a synthetic protein family

Hub v1: [HUB_URL](HUB_URL) · `HUB_URI`

## 1. Overview

Biotite is a Python library for sequence and structure analysis. This workflow uses it on a small, deterministic family of 12 synthetic protein sequences (two clades of six leaves, seed 2026) and asks three questions:

1. Do BLOSUM62 pairwise alignment distances separate the two clades?
2. Do alignment-free 3-mer distances (Jaccard and cosine) agree with the alignment distances?
3. Do UPGMA and Neighbor-Joining trees built from the alignment distances recover the two clades?

All sequences are **synthetic**, generated inside the workflow (ancestor of 150 residues, clade substitution rate 0.25, leaf rate 0.08, indel rate 0.01). They are not real proteins. The page shows distance heatmaps, an alignment-versus-k-mer scatter plot and both trees. All result tables are downloadable CSV files.

## 2. Provenance and credits

Biotite, by Patrick Kunzmann and Kay Hamacher: Kunzmann and Hamacher, “Biotite: a unifying open source computational biology framework in Python,” *BMC Bioinformatics* 19, 346 (2018), [doi:10.1186/s12859-018-2367-z](https://doi.org/10.1186/s12859-018-2367-z). Upstream: [biotite-dev/biotite](https://github.com/biotite-dev/biotite).

What was adapted: a new batch script calls Biotite's optimal alignment (`align_optimal`, BLOSUM62, gap penalty (-10, -1)), `upgma` and `neighbor_joining`. The k-mer distances and the validation are plain NumPy/SciPy code written for this workflow. This is a method demonstration, not a reproduction of a published table.

Licenses: Biotite is BSD-3-Clause. The synthetic data carry no third-party terms.

Issue: [UFFeScience/akoflow-community-explorer#832](https://github.com/UFFeScience/akoflow-community-explorer/issues/832).

## 3. Workflow

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes 12 synthetic sequences and clade labels. |
| `align` | `generate` | 66 optimal pairwise alignments; distance = 1 − score / min(self-scores). |
| `kmer` | `generate` | 3-mer Jaccard and cosine distance matrices. |
| `trees` | `align` | UPGMA and Neighbor-Joining trees (Newick). |
| `validate` | `align`, `kmer`, `trees` | Evaluates three pre-declared criteria. |
| `render` | all upstream | Draws figures and re-emits all results in one archive. |

`align` and `kmer` are independent and could run concurrently on 2+ slots. All activities use one CPU and 960 MiB, no network, no Hub credentials.

## 4. Run and import

Import from the Hub URI above into AkôFlow Desktop. The image is rebuilt from the embedded recipe: digest-pinned `python:3.12-slim-bookworm`, `biotite` 2.0.0, `numpy` 2.5.5, `scipy` 1.18.1, `matplotlib` 3.11.2. From a checkout with the daemon API, [`run.sh`](run.sh) registers the workflow and plan (`AKOFLOW_SUBMIT=1` submits). Source: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json).

## 5. Inputs and outputs

Inputs: synthetic FASTA and clade labels in [`inputs-synthetic/`](inputs-synthetic/). Outputs: [`results/`](results/) (distance matrices, pairwise alignments, Newick trees, validation report, metrics CSVs); `outputs/results-bundle.tar.gz`; figures in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-biotite-one-slot-v1` on one slot: 6 of 6 activities completed, makespan 69.0 s. **Two or more slots were not measured**, so no speedup or scaling claim is made, and run-to-run determinism was not checked.

Scientific checks ([`results/validation_report.json`](results/validation_report.json)):

| Criterion | Result |
| --- | --- |
| C1 matrix invariants (symmetric, zero diagonal, finite, non-negative) | passed |
| C2 clade separation (between/within mean ratio > 1.5 and an edge splitting the clades in both trees) | passed: alignment ratio 3.25, Jaccard ratio 1.68; UPGMA and NJ both split clade A from clade B |
| C3 alignment vs k-mer Spearman ρ ≥ 0.85 and p < 1e-10 | **not met**: ρ = 0.827 (Jaccard), 0.826 (cosine), p ≈ 1e-17 |

C3 is a scientific result, not an operational failure: the correlation is strong and highly significant but below the pre-declared 0.85 threshold on this family with k = 3. The threshold was not changed after seeing the result.

Resources: Docker samples about every 10 s, so most activities have a single sample; CPU seconds show 0.000 (too short to estimate), memory values (26 to 32 MiB) are observed samples, not true peaks. `generate` and `kmer` memory were not collected. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope: synthetic data, 12 sequences, one run.

## 7. Images and walkthrough

![Clustered alignment and k-mer distance heatmaps](assets/distance_matrix_heatmap.png)

Clustered distance heatmaps for the 12 synthetic sequences; the two clades appear as blocks.

![Alignment distance versus k-mer distance](assets/alignment_vs_kmer_correlation.png)

Pairwise alignment distance against k-mer distance (Spearman ρ ≈ 0.83, below the 0.85 criterion).

![UPGMA and NJ trees](assets/phylogenetic_trees_upgma_nj.png)

UPGMA and Neighbor-Joining trees from the alignment distances. All figures come from the measured run; the sequences are synthetic.
