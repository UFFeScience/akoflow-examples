# Undersampled discrete-entropy bias sweep, uniform-alphabet scaling and a degenerate null with DiscreteEntropy.jl

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1382-discreteentropy-bias-scaling-null) · `akoflow://hub/publications/fdadb27a-41e6-4ef6-9c16-35cc80b3d70a/versions/1`

## 1. Overview

The Shannon entropy of a discrete distribution (how many bits of surprise a typical draw carries) is easy to compute when the probabilities are known, but when it has to be estimated from a sample of counts the obvious "plug-in" (maximum-likelihood, MLE) estimate is systematically too low, especially when there are few samples per possible symbol. Many bias-corrected estimators have been proposed. `DiscreteEntropy.jl` is a Julia package that implements dozens of them.

This workflow tests seven of them on **synthetic** data where the true entropy is known exactly: samples from a Zipf distribution over 100 symbols with 50 to 2,000 draws (0.5 to 20 samples per symbol, 20 replicates each); uniform alphabets of 4, 16, 64 and 256 symbols with 20 samples per symbol, where the entropy is log₂ K; and a degenerate distribution with all counts in one symbol, whose entropy is exactly 0. The estimators are the MLE, Miller–Madow, Chao–Shen, Grassberger, Zhang, Jeffrey (Bayesian, Jeffreys prior) and NSB. You can see the estimators' bias curves, the scaling with alphabet size and the null result, plus the measured timeline.

**Main findings.** Every corrected estimator beats the MLE when data are scarce, and every estimator is within 1.5% of log₂ K on uniform alphabets, so two of the three scientific checks are met. The third is **not met**: on a point mass, Grassberger returns a small negative entropy (−0.0007 bits) and NSB fails with an error, so not every estimator returns a finite, non-negative value.

## 2. Provenance and credits

David A. Kelly and Ilaria Pia La Torre, “DiscreteEntropy.jl: Entropy Estimation of Discrete Random Variables with Julia,” *Journal of Open Source Software* 9(103), 7334 (2024), [doi:10.21105/joss.07334](https://doi.org/10.21105/joss.07334). Software: [kellino/DiscreteEntropy.jl](https://github.com/kellino/DiscreteEntropy.jl), version 0.2.1 (the issue names tag `v0.2.1`, commit `b95b5bd3…`; the image installs the registered release 0.2.1 from the Julia General registry, and I did not check that its source equals that commit). The paper describes the software, so this is a **method adaptation**, not a reproduction of a figure of the paper.

Licenses and terms: DiscreteEntropy.jl is MIT-licensed. The image is the digest-pinned official `julia:1.11` (Julia 1.11.9), with Debian bookworm Python and Matplotlib used only to draw the figures. The Julia package versions resolved at build time are recorded in the image (`/opt/julia-manifest.toml`). The data are generated here and carry no third-party terms.

Issue: [UFFeScience/akoflow-community-explorer#1382](https://github.com/UFFeScience/akoflow-community-explorer/issues/1382).

## 3. Workflow

Six activities form three independent branches after the data are generated:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Draws the count tables with `MersenneTwister(42)`: Zipf (K = 100, s = 1.1; true entropy 4.986805 bits) at N/K = 0.5, 1, 2, 5 and 20 with 20 replicates each; four uniform alphabets; and the degenerate cases. |
| `undersampled` | `generate` | Applies the seven estimators to every Zipf sample and summarizes mean estimate, absolute bias and RMSE by N/K. |
| `uniform` | `generate` | Applies the estimators to the four uniform samples and compares with log₂ K. |
| `degenerate` | `generate` | Applies them to a single bin holding all 1,000 counts and to the same counts padded to 50 bins. |
| `validate` | `generate` and the three branches | Evaluates the pre-declared checks and writes a validation report. |
| `render` | all upstream results | Draws the figures (Python) and re-emits every result file in one archive, because intermediate workspaces are released after use. |

`undersampled`, `uniform` and `degenerate` are independent and could run concurrently. Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access at run time or Hub credentials. The estimator subset was fixed in a pilot before the measured run, from the names the package exports: the issue named Miller–Madow, Grassberger, NSB and Chao–Shen explicitly, and Zhang and Jeffrey were added as examples of the other families. Estimators left out: PYM (about 50 s per call at N = 100 in the pilot, and it raised an error on the point mass in the pilot), Laplace, Shrink and Schürmann (not needed to answer the questions). Entropies are converted from nats to bits.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/fdadb27a-41e6-4ef6-9c16-35cc80b3d70a/versions/1`. The image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)): the Julia package installation and precompilation is slow, about 19 minutes on the reference host (not counted in the makespan below); if the first attempt reports a prerequisite or build deadline, rerun, because completed layers are cached. From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, about 1 GiB of free memory and about 4 GiB of free disk for the image.

## 5. Inputs and outputs

Inputs: none to download. The count tables are in [`results/`](results/) ([`zipf_undersampled_counts.csv`](results/zipf_undersampled_counts.csv), [`uniform_scaling_counts.csv`](results/uniform_scaling_counts.csv), [`degenerate_null_counts.csv`](results/degenerate_null_counts.csv)) with the seed and package versions in [`results/generator.json`](results/generator.json).

Outputs: the per-sample estimates ([`undersampled-raw.csv`](results/undersampled-raw.csv)), the summaries by N/K and by alphabet size, the point-mass result and the validation report are in [`results/`](results/). `outputs/results-bundle.tar.gz` is the archive produced by the run; the figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-discreteentropy-one-slot-r2` (6 of 6 activities completed, makespan 300.4 s; the run took 24.4 minutes in total because of image preparation). `community-discreteentropy-one-slot-r1` was rejected at once with “Prerequisite check timed out or was cancelled” before any activity started and is not published. **Only one slot was measured: runs with 2 or more slots were not made**, so there is no speedup, overlap or slot-scaling result, and the issue's operational-scaling criterion (criterion 4, second bullet) was **not evaluated**.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)):

| Check | Result |
| --- | --- |
| C1 At N/K = 0.5, 1, 2 some corrected estimator has lower absolute bias than the MLE; at N/K = 20 all estimators are within 2.5% of the true entropy | **met.** All 6 corrected estimators are better than the MLE at each of the three ratios; at N/K = 20 the relative errors are 0.14% to 1.38% (MLE 0.46%). |
| C2 Uniform alphabets: every estimator within 1.5% of log₂ K and strictly increasing with K | **met.** Largest error 1.21% (MLE and Chao–Shen at K = 4); all curves increase. |
| C3 Point mass: MLE at most 1e-12 bits; every estimator finite and non-negative | **not met.** The MLE is exactly 0 bits, but Grassberger returns −0.00072 bits and NSB raises a `DomainError` (integrand NaN), in both the single-bin and the padded 50-bin version. Chao–Shen returns −0.0 (negative zero, which compares as non-negative). |
| C4 Result tables non-empty | met (8 files). |

Bias of the mean estimate (bits, 20 replicates; true entropy 4.987):

| N/K | MLE | Miller–Madow | Chao–Shen | Grassberger | Zhang | Jeffrey | NSB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.5 | 0.919 | 0.572 | 0.170 | 0.338 | 0.528 | 0.736 | 0.542 |
| 1 | 0.681 | 0.417 | 0.108 | 0.252 | 0.386 | 0.447 | 0.234 |
| 2 | 0.346 | 0.152 | 0.061 | 0.068 | 0.131 | 0.119 | 0.043 |
| 5 | 0.140 | 0.026 | 0.089 | 0.003 | 0.017 | 0.045 | 0.124 |
| 20 | 0.023 | 0.012 | 0.007 | 0.013 | 0.014 | 0.048 | 0.069 |

The ranking changes with the sampling regime: Chao–Shen is best below about 2 samples per symbol and NSB at 2, while at 5 and 20 samples per symbol the simple Grassberger, Miller–Madow and Zhang estimators are more accurate than Chao–Shen, Jeffrey and NSB, whose bias grows or stays larger there. This is one distribution (Zipf with s = 1.1), 20 replicates and absolute bias of the mean, so it does not rank the estimators in general.

Resources: `undersampled` took 136.9 s at about 1.0 CPU core (131 CPU seconds from 13 Docker statistics samples, observed memory 354 MiB); the three other Julia activities took 15 to 44 s, mostly package loading, at about 0.4 to 1.0 core, with observed memory of 300 to 502 MiB; `render` took 4.8 s with one sample, so its CPU seconds read 0 (too short to estimate). Observed memory values are samples, not true peaks. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Limitations: one run; no 2-slot or larger run; synthetic distributions only; the package source was not compared with the tagged commit; the cause of the Grassberger negative value and of the NSB failure was not investigated.

## 7. Images and walkthrough

![Estimator bias against samples per symbol](assets/undersampled-bias-curves.png)

Left: the mean estimate of the entropy of the Zipf distribution against N/K for each estimator, with the true value as a dashed line. Right: the absolute bias on a logarithmic axis. The data are synthetic.

![Uniform-alphabet scaling](assets/uniform-scaling-curve.png)

Left: estimates against alphabet size with log₂ K as a dashed line. Right: relative error with the 1.5% limit.

![Point-mass null](assets/degenerate-null-summary.png)

The estimated entropy of a point mass (true value 0) for each estimator in the two versions of the case; the NSB bars are marked as errors, and the Grassberger value is slightly below zero.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured timeline of the single daemon run. The figures come from the measured run; none is illustrative.
