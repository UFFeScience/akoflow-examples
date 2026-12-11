# Run-chart shift sweep, Shewhart SPC spike detection and a constant-process null with qicharts2

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-1381-qicharts2-run-spc-null?version=1) · `akoflow://hub/publications/1d9b2c21-193f-447f-8e52-f772eb8a4885/versions/1`

## 1. Overview

Statistical process control (SPC) charts help hospital quality-improvement teams tell a real change in a measure from ordinary random variation. A *run chart* plots values over time around their median and applies the Anhøj rules: a signal is raised if there is an unusually long run of points on one side of the median or unusually few crossings of it. A *Shewhart chart* (types `p` for proportions, `u` for rates, `i` for individual measurements) draws control limits three standard deviations around a centerline and flags points outside them. `qicharts2` is an R package that draws these charts and returns the rule results.

This workflow tests the package on **synthetic** series where the truth is known: a 48-period series with a planted step shift of 0, 0.5, 1.5 or 3 standard deviations in the second half (run chart); 40-period `p`, `u` and `i` series with two planted spikes of +4 standard deviations at periods 15 and 30 (do the charts flag them, and are the centerlines near the true values?); and a constant series that should raise no signal. A supplementary study repeats the spike design over 200 further random seeds. You can see the run-chart sweep, the three control charts, and the measured timeline.

**Main findings.** The run chart signals the 3-standard-deviation shift and not the null, as expected, but not the 1.5-standard-deviation shift. All three charts flag both planted spikes in the issue's seed, but one centerline misses its error target (the `p` chart, by sampling variation), and on a constant series the package returns undefined (`NA`) control limits rather than zero-width ones. Two of the four pre-declared checks are therefore **not met**.

## 2. Provenance and credits

Jacob Anhøj, “qicharts2: Quality Improvement Charts for R,” *Journal of Open Source Software* 3(25), 699 (2018), [doi:10.21105/joss.00699](https://doi.org/10.21105/joss.00699). Software: [anhoej/qicharts2](https://github.com/anhoej/qicharts2), CRAN release 0.8.1 (source tarball SHA-256 `8c76e478…4cc0`, from CRAN). The Anhøj run-chart rules are described in J. Anhøj and A. V. Olesen, *PLoS ONE* 9(11), e113825 (2014), as cited by the package. The paper describes the software, so this is a **method adaptation**: the workflow checks documented behaviour against known synthetic truth and does not reproduce a figure of the paper. The issue named a tag `v1.2.0` of the GitHub repository next to CRAN 0.8.1; the image installs the CRAN 0.8.1 tarball, so the GitHub tag was not used.

Licenses and terms: qicharts2 is GPL-3.0. It is installed as a dependency in the image (`rocker/r-ver` 4.4.1, which is GPL-licensed, pinned by digest, with ggplot2 3.5.1 and other CRAN packages from the Posit snapshot of 2024-10-30, versions in `/opt/r-packages.txt`). The workflow script ([`source/study.R`](source/study.R)) and the generated outputs are kept separate from the package. The series are generated here and carry no third-party data terms.

Issue: [UFFeScience/akoflow-community-explorer#1381](https://github.com/UFFeScience/akoflow-community-explorer/issues/1381).

## 3. Workflow

Six activities form three independent branches after the series are generated:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `generate` | none | Writes the three families of series with `set.seed(42)`: a run-chart series (baseline mean 50, standard deviation 1) at four shift sizes, `p`, `u` and `i` series with spikes at periods 15 and 30, and a constant series equal to 10. |
| `runchart` | `generate` | Runs `qic(chart = "run")` on the four shift series and extracts the Anhøj statistics. |
| `spc` | `generate` | Runs `p`, `u` and `i` charts, records the flagged periods and the centerline against the true parameter (also with the spikes excluded), then repeats the design over 200 seeds as a supplementary study. |
| `constant` | `generate` | Runs `i` and `run` charts on the constant series. |
| `aggregate` | `generate` and the three branches | Evaluates the pre-declared checks and writes the validation report. |
| `render` | all upstream results | Draws the figures and re-emits every result file in one archive, because intermediate workspaces are released after use. |

`runchart`, `spc` and `constant` are independent and could run concurrently. Each activity uses one CPU, a 960 MiB limit and a single thread, and has no network access at run time or Hub credentials. The order in which random numbers are drawn is not fixed by the issue; this workflow draws the run-chart noise first, then the `p`, `u` and `i` series. The centerline check is applied as written in the issue: within 8% overall or within 5% with the two spikes excluded (`qic(exclude = ...)`), and the criteria were applied to the first draw without selecting a seed.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `akoflow://hub/publications/1d9b2c21-193f-447f-8e52-f772eb8a4885/versions/1`. The image is rebuilt from the embedded recipe ([`source/Dockerfile`](source/Dockerfile)): a digest-pinned `rocker/r-ver` base, CRAN binaries from the Posit snapshot and the hash-checked qicharts2 tarball; the build took a few minutes on the reference host. From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, about 1 GiB of free memory and about 3 GiB of free disk for the image.

## 5. Inputs and outputs

Inputs: none to download. The series are in [`results/run_shift_series.csv`](results/run_shift_series.csv), [`results/spc_p_u_i_series.csv`](results/spc_p_u_i_series.csv) and [`results/constant_null_series.csv`](results/constant_null_series.csv); the generator settings and package versions are in [`results/generator.json`](results/generator.json).

Outputs: [`results/`](results/) holds the run-chart statistics, the control-chart summary, the constant-series result, the 200-seed replicate table and the validation report. `outputs/results-bundle.tar.gz` is the archive produced by the run; the figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-qicharts2-one-slot-r1` (6 of 6 activities completed, makespan 184.6 s). There were no failed attempts. **Only one slot was measured: runs with 2 or more slots were not made**, so there is no speedup, overlap or peak-memory comparison, and the issue's operational-scaling criterion (criterion 4, second bullet) was **not evaluated**.

Scientific checks ([`results/validation-report.json`](results/validation-report.json)):

| Check | Result |
| --- | --- |
| C1 Run chart: no signal at shift 0; signal at 3 standard deviations with a long run or few crossings; longer run than at shift 0 | **met.** Shift 0: no signal (longest run 6, limit 9; 24 crossings, minimum 18). Shift 3: signal (longest run 12; 13 crossings). |
| C2 `p`, `u`, `i` charts flag both spikes, and centerlines are within 8% overall or 5% excluding the spikes | **not met for the `p` chart**. All three charts flag periods 15 and 30. Centerline error overall / excluding spikes: `p` 13.75% / 8.16%, `u` 5.00% / 8.42%, `i` 0.23% / 0.78%. The `p` series has a sample mean above its true 0.10 by chance. |
| C3 Constant series: no signal, limit width and centerline within 1e-12 | **not met as written.** No sigma or runs signal is raised and the centerline is exactly 10, but the upper and lower control limits are `NA` for all 40 periods (zero spread), so the limit width is undefined rather than 0. |
| C4 Result tables non-empty | met (8 files). |

Other run-chart results: the shifts of 0.5 and 1.5 standard deviations raised no signal (longest runs 4 and 7, crossings 28 and 18; the crossing minimum is 18, so 18 is not below it). Only the 3-standard-deviation shift was detected with this 24 + 24 design, which is a statement about the power of the run rules at this length, not a defect.

Supplementary 200-seed study ([`results/spc-replicates.csv`](results/spc-replicates.csv); same design, seeds 1001 to 1200): both spikes were flagged in 100% of seeds for the `p` chart, 98.5% for the `u` chart and **41% for the `i` chart**; the centerline criterion was met in 86.5% (`p`), 59% (`u`) and 100% (`i`) of seeds. The median overall centerline error was 6% (`p`), 13% (`u`) and 0.8% (`i`). Likely reasons, not tested separately: the two spikes themselves shift the overall centerline of a count chart noticeably (the median error of 13% for `u` is about what two spikes of 9 counts add to a mean of 2.5), and an individuals chart estimates its limits from moving ranges, which the spikes may also inflate, so a +8 spike is not always outside the limits. So the unmet `p`-chart result in the issue's seed is sampling variation, not a package fault, and the pre-declared 5% or 8% limits are tight for 40 periods of count data.

Resources: only `spc` (the 200-seed study) ran long enough for a CPU estimate: 104.8 s, about 1.0 core (97.9 CPU seconds from 10 Docker statistics samples), observed memory 99.8 MiB. The other activities took 2.3 to 7.3 s with one sample each, so their CPU seconds read 0 (too short to estimate), with observed memory of 25 to 96 MiB; `aggregate` recorded no sample (“not collected”). Observed memory values are samples, not true peaks. Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Limitations: one run; no 2-slot or larger run; synthetic series only; the centerline and spike results depend on the random draw (see the replicate study); the issue's open question on tag versus CRAN was resolved in favour of CRAN 0.8.1.

## 7. Images and walkthrough

![Run charts with a planted step shift](assets/run-shift-sweep.png)

Run charts of the same noise with a step shift at period 25 of 0, 0.5, 1.5 and 3 standard deviations; the dashed line is the median of each series. Only the largest shift triggers the Anhøj rules. The series are synthetic.

![Shewhart p, u and i charts with planted spikes](assets/spc-charts.png)

The three control charts with the grey band between the lower and upper control limits and the dashed centerline. Red points are the sigma signals at periods 15 and 30.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG and the measured timeline of the single daemon run. The figures come from the measured run; none is illustrative.
