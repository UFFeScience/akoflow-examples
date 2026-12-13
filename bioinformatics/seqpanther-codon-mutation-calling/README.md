# Codon mutation calling with SeqPanther on a synthetic viral genome

Hub v1: [public workflow and run](HUB_URL) · `HUB_URI`

## 1. Overview

SeqPanther is a small toolkit for reading mutations out of short-read alignments. `codoncounter` reports, for every codon that differs from the reference, the nucleotide change, the codon change, the amino-acid change and the fraction of reads that carry it. `cc2ns` turns those tables into a list of substitutions, and `nucsubs` writes them into a consensus sequence. This workflow asks three questions on a 3,000 bp synthetic virus with six planted point mutations (three synonymous, three nonsynonymous):

1. Does `codoncounter` recover every planted mutation, its amino-acid change and its allele frequency at 50x coverage?
2. How do recall, precision and allele-frequency error change with read depth (10x, 30x, 100x) and planted allele frequency (0.2, 0.5, 0.9)?
3. Does a mutation-free alignment give no calls, and does `cc2ns` plus `nucsubs` patch exactly one chosen site into a consensus without touching anything else?

Everything is **synthetic**: the reference, the gene annotation and the aligned reads are generated inside the workflow with seed 42. No real sequencing data are used. The page shows a genome map with the planted mutations, a four-panel accuracy figure, and the measured one-slot timeline. All result tables are downloadable CSV/JSON files.

## 2. Provenance and credits

James Emmanuel San, Stephanie van Wyk, Houriiyah Tegally, Simeon Eche, Eduan Wilkinson, Aquillah M. Kanzi, Tulio de Oliveira and Anmol M. Kiran, “SeqPanther: Sequence manipulation and mutation statistics toolset,” *Journal of Open Source Software* 8(87), 5305 (2023), [doi:10.21105/joss.05305](https://doi.org/10.21105/joss.05305). Upstream code: [codemeleon/seqPanther](https://github.com/codemeleon/seqPanther), pinned at commit `d6ed2e58183efd3ce47517ceb3473b15f3d80a71`. SeqPanther is not on PyPI, so the image installs it from that commit.

What was adapted: the workflow calls the three upstream command-line tools unchanged on generated inputs. It is a method adaptation for catalog purposes, not a reproduction of a table from the paper, which uses clinical SARS-CoV-2 and bacterial data.

Licenses and terms: SeqPanther is GPL-3.0 and is installed at image build time, not redistributed here. The paper is CC BY 4.0 (JOSS). The workflow scripts, synthetic inputs and figures are released under CC-BY-4.0, as declared in the source issue.

Issue: [UFFeScience/akoflow-community-explorer#1369](https://github.com/UFFeScience/akoflow-community-explorer/issues/1369).

## 3. Workflow

Six activities form three independent branches after data generation:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes the 3,000 bp reference, a one-ORF GFF3 file and 12 sorted, indexed BAM files: one 50x sample with six planted SNPs at different allele fractions, nine depth by allele-fraction samples, one mutation-free 50x sample and one 50x sample with all SNPs at about 0.9. |
| `call-planted-variants` | `generate` | Branch A. Runs `seqpanther codoncounter` on the 50x sample and scores calls against the planted truth. |
| `depth-af-sweep` | `generate` | Branch B. Runs `codoncounter` on the nine sweep samples and computes recall, precision and allele-fraction error. |
| `null-and-patch` | `generate` | Branch C. Runs `codoncounter` on the mutation-free sample, then `cc2ns` and `nucsubs` on the patch sample to write one selected SNP into the reference-identical consensus, and diffs the result. |
| `aggregate` | `generate` and the three branches | Evaluates seven pre-declared criteria and writes a validation report with SHA-256 checksums. |
| `render` | all upstream results | Draws the figures and re-emits all result tables in one archive, because intermediate workspaces are released after use. |

All activities run with one CPU and a 960 MiB limit, no network access and no Hub credentials. The three branches are independent and could run concurrently on more than one slot.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `HUB_URI`. The image is rebuilt from the embedded recipe: a digest-pinned `python:3.11-slim-bookworm`, Debian `samtools`, `bcftools` and `mafft`, `numpy` 2.4.6, `pandas` 3.1.2, `pysam` 0.24.1, `biopython` 1.88, `matplotlib` 3.11.2, and SeqPanther from the pinned commit. `bcftools` and `mafft` are not declared by SeqPanther's Python dependencies but `codoncounter` and `nucsubs` call them as external programs.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). The 1-slot plan [`plan-one-slot.yaml`](plan-one-slot.yaml) is the measured reference. A 2-slot plan, [`plan-two-slot.yaml`](plan-two-slot.yaml), is included but **was not run or preflighted**, so 2 or more slots were not measured. Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 logical CPU and about 1 GiB of free memory per activity.

## 5. Inputs and outputs

Inputs, all synthetic: a 3,000 bp random coding sequence (ATG start, TAA stop, no internal stops), one GFF3 CDS covering it, and BAM files of 100 bp error-free forward reads tiled at a constant depth (mapping quality 60, base quality 40). The six planted SNPs sit in codons 61, 211, 401, 521, 701 and 901. At 50x the allele fractions are 0.25, 0.40, 0.55, 0.70, 0.85 and 0.95 with the number of alternate reads fixed. In the sweep the alternate reads are drawn at random with the stated fraction. Copies: [`inputs-synthetic/`](inputs-synthetic/), checksums in [`results/datasets.csv`](results/datasets.csv).

`codoncounter` was run with minimum depth 5 (the default of 20 would hide the 10x samples), and alternate-codon and alternate-nucleotide fraction thresholds of 0.03.

Outputs: [`results/`](results/) holds the CSV and JSON tables (`codon_mutations_50x.csv`, `depth_af_sweep_metrics.csv`, `null_and_patch_check.json`, `validation_report.json`, ...). `outputs/results-bundle.tar.gz` is the archive produced by the run, and the figures are in [`assets/`](assets/).

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-seqpanther-one-slot-v1` with 6 of 6 activities completed and a makespan of 139.3 s. This is the only run; it was the first submission and no earlier run is hidden. Two or more slots were not measured, so there is no speedup or determinism-across-profiles claim.

Scientific checks (all 7 passed, [`results/validation.csv`](results/validation.csv)):

| Check | Result |
| --- | --- |
| A: recall and precision at 50x | 6 of 6 planted SNPs found, 0 false positives |
| A: amino-acid changes | 6 of 6 exact (for example `A211T`, `L901I`; synonymous sites reported as `Y61Y`, `S401S`, `A701A`) |
| A: allele-fraction error ≤ 0.03 | passed, maximum 0.030 (at the 0.85 site, estimated 0.82) |
| B: recall and precision at depth ≥ 30x | 1.0 and 1.0 in all six cells |
| B: allele-fraction RMSE falls with depth | pooled 0.111 (10x), 0.072 (30x), 0.046 (100x) |
| C: mutation-free alignment | 0 calls |
| C: `cc2ns` plus `nucsubs` on one selected SNP | only position 631 G→A differs from the reference, length unchanged |

Observations and limits found along the way:

- The 50x allele fractions are estimated 0.01 to 0.03 below the planted value at every site, apparently one read fewer than planted. SeqPanther by default ignores mismatches within 5 bases of a read end, which may explain it; this was not isolated. The 0.03 criterion passed with no margin at one site.
- At 10x with allele fraction 0.2, one of six SNPs was missed (recall 0.83) even with the minimum depth lowered to 5. This was outside the pre-declared criteria, which started at 30x.
- On the mutation-free alignment `codoncounter` raised a Python `ValueError` ("Columns must be same length as key", `CodonCounter.py` line 299) instead of writing empty tables. No calls were produced, so the zero-calls criterion passed, but the tool does not handle an empty result; the workflow treats exactly this error on the null sample as zero calls and records it in [`results/null_and_patch_check.json`](results/null_and_patch_check.json).
- `nucsubs` aligns the consensus with MAFFT and returns lowercase bases; the comparison is case-insensitive. Patching all calls from the 0.9 sample reproduced exactly the six planted substitutions.
- The planted reads are error-free, indel-free and single-ended, so this tests the codon logic and thresholds, not behavior on real sequencing noise.

Resources: runtimes were 5.2 s (`generate`), 6.0 s (`call-planted-variants`), 39.0 s (`depth-af-sweep`, nine `codoncounter` runs of about 4 s each), 19.7 s (`null-and-patch`), 1.5 s (`aggregate`) and 4.6 s (`render`). The two longer activities averaged about 1.0 CPU core. Docker samples every ~10 s, so memory values are observed samples, not true peaks: up to 107.7 MiB for the sweep. Activities with a single sample show 0 CPU seconds, which means too short to estimate, and `aggregate` recorded no memory sample (shown as “not collected”). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv). Several `codoncounter` seconds are dominated by process start and `bcftools`, so they are not a measure of method cost.

Scope: one synthetic genome, one random seed, six SNPs, single run. The results describe these tools on these inputs and are not an accuracy claim for clinical data.

## 7. Images and walkthrough

![Synthetic genome map with six planted SNPs](assets/synthetic_genome_map.png)

The synthetic 3,000 bp genome (generated, not a real virus) with the six planted SNPs, labelled by the expected amino-acid change. Green is synonymous, red is nonsynonymous.

![Coverage, allele-fraction recovery, error by depth and recall grid](assets/coverage_and_af_error.png)

Top left: the 50x depth profile, with lower depth over the first and last 100 bp. Top right: planted versus estimated allele fraction at 50x. Bottom left: absolute allele-fraction error by depth and planted fraction. Bottom right: recall for the nine depth by allele-fraction samples, where the one miss is at 10x and 0.2.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured timeline of the single daemon run. The gaps between activities are container preparation and scheduling. All figures come from the measured run; the genome map is generated from the synthetic inputs.
