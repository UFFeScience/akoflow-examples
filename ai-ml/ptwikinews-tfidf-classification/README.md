# Portuguese WikiNews 5-category news classification with TF-IDF and classical models

Hub v1: [public workflow and run](HUB_URL) · `HUB_URI`

## 1. Overview

News sites sort articles into sections such as sports or politics. This workflow asks how well **classical text classifiers** do that job on real Portuguese news. Each article is turned into a **TF-IDF** vector (word and word-pair weights that favour terms typical of one article but rare overall), and four scikit-learn models are trained on the same vectors:

- **LinearSVC** (linear support vector machine) and **Logistic Regression**: linear, discriminative models.
- **Multinomial Naive Bayes** and **Complement Naive Bayes**: fast probabilistic models; Complement NB is designed for unbalanced classes.
- A **stratified dummy** classifier (random guesses with the training class shares) as the floor.

Five categories: *Desporto* (sports), *Crime, Direito e Justiça* (crime and law), *Saúde* (health), *Economia e negócios* (economy) and *Política* (politics). Data: the **real, public** Portuguese WikiNews (WikiNotícias) dump of 2026-12-01; no synthetic data is used. The page shows the corpus class balance, the model comparison, per-class F1, the best model's confusion matrix and the measured 1-slot timeline; all result tables are downloadable CSV files.

## 2. Provenance and credits

Klaifer Garcia, Pedro Shiguihara and Lilian Berton, “Breaking news: Unveiling a new dataset for Portuguese news classification and comparative analysis of approaches,” *PLOS ONE* 19(1): e0296929, 2024. DOI [10.1371/journal.pone.0296929](https://doi.org/10.1371/journal.pone.0296929). Dataset-construction code: [Klaifer/PortugueseNewsDataset](https://github.com/Klaifer/PortugueseNewsDataset) at commit `ce7f1ed55afc7da163eb978118d2178f2f1f8868` (`extractor.py`, `seletor.py`, `train_split.py`, `content/json/split_ids.csv`).

Data: [WikiNotícias](https://pt.wikinews.org/) contributors, Wikimedia dump `ptwikinews-20261201-pages-articles.xml.bz2` (33,765,085 bytes, SHA-256 `07872a9b…c07c4`).

What was adapted: the upstream article rule (exactly one of the five target categories) and the paper's train/test IDs from `split_ids.csv` are applied to the newer 2026 dump. 8,984 of the paper's 9,135 IDs (98.35%) are still present, so the paper split is used rather than a new random split. The paper's CNN and BERT models are left out (CPU only). Hyperparameters are chosen by 5-fold cross-validation on the training set only (macro F1): C ∈ {0.1, 1, 5} for LinearSVC, C ∈ {0.5, 1, 5} for Logistic Regression, α ∈ {0.1, 0.5, 1} for both Naive Bayes models. TF-IDF: word 1–2-grams, `min_df=2`, at most 50,000 features, sublinear term frequency. Seed 42.

Licenses and terms:

- Code: MIT (Klaifer/PortugueseNewsDataset).
- Data: WikiNotícias text, CC BY 2.5; the dump is downloaded during the image build and checked by SHA-256.
- Paper: CC BY 4.0. Figures and tables here were produced by this workflow.

Issue: [UFFeScience/akoflow-community-explorer#1392](https://github.com/UFFeScience/akoflow-community-explorer/issues/1392).

## 3. Workflow

Seven activities; the four classifier branches are independent:

| Activity | Depends on | What it does |
| --- | --- | --- |
| `fetch-and-extract-wikinews` | none | Checks the dump SHA-256 and parses the MediaWiki XML into article text plus categories (`wikinews_full.json.gz`). |
| `select-and-split-corpus` | `fetch-and-extract-wikinews` | Keeps articles with exactly one target category and applies the paper's train/test IDs; checks for ID overlap. |
| `train-eval-linear-svc` | `select-and-split-corpus` | TF-IDF + LinearSVC, 5-fold CV over C, test-set evaluation. |
| `train-eval-logreg` | `select-and-split-corpus` | TF-IDF + Logistic Regression, 5-fold CV over C. |
| `train-eval-multinomial-nb` | `select-and-split-corpus` | TF-IDF + Multinomial NB, 5-fold CV over α. |
| `train-eval-complement-nb` | `select-and-split-corpus` | TF-IDF + Complement NB, 5-fold CV over α, plus the stratified dummy baseline. |
| `aggregate-and-validate` | the four branches | Builds the tables and figures, checks the pre-declared criteria and re-emits all results as a bundle. |

Each activity runs with one CPU and a 960 MiB limit, offline, single-threaded (`OMP_NUM_THREADS=1`), without Hub credentials.

## 4. Run and import

Import the versioned workflow into AkôFlow Desktop from the Hub URI `HUB_URI`. The image is rebuilt from the embedded recipe: digest-pinned `python:3.11-slim-bookworm`, `numpy` 1.26.4, `scipy` 1.13.1, `scikit-learn` 1.5.2, `matplotlib` 3.8.4, `lxml` 5.3.0, `beautifulsoup4` 4.12.3, `mwparserfromhell` 0.6.6. The dump and the pinned upstream scripts are downloaded once during the build and checked by hash.

From a checkout with the AkôFlow daemon API available, [`run.sh`](run.sh) registers the workflow and plan and runs the preflight; set `AKOFLOW_SUBMIT=1` to submit. Source and recipe: [`source/`](source/). Plan: [`plan-one-slot.yaml`](plan-one-slot.yaml). Build registration: [`evidence/build-registration.json`](evidence/build-registration.json). Prerequisites: Docker, 1 to 4 logical CPUs and about 1 GiB of free memory per concurrent activity.

## 5. Inputs and outputs

Input: the WikiNotícias dump (63,207 pages, 38,345 non-redirect articles). After the single-category rule and the paper IDs: 8,984 articles, 8,083 train / 901 test, 0 overlapping IDs.

| Category | Train | Test |
| --- | --- | --- |
| Desporto | 3,066 | 342 |
| Crime, Direito e Justiça | 1,752 | 195 |
| Saúde | 1,585 | 177 |
| Economia e negócios | 1,015 | 114 |
| Política | 665 | 73 |

Outputs: [`results/`](results/) holds `extract_stats.json`, `dataset_stats.json`, `metrics_*.json` (one per classifier, with the CV grid), `metrics_summary.csv`, `per_class_metrics.csv`, `validation_report.json` and the execution tables. The extracted corpus and splits are inside `outputs/results-bundle.tar.gz` (the archive produced by the run). Figures are in [`assets/`](assets/) and `outputs/`.

## 6. Measured results

Execution: the installed AkôFlow daemon ran `community-ptwikinews-one-slot-v1` with 7 of 7 activities completed and a makespan of 974 s. This is the published reference run.

Test-set results ([`results/metrics_summary.csv`](results/metrics_summary.csv)):

| Model | Best parameter | CV macro F1 | Test macro F1 | Weighted F1 | Accuracy |
| --- | --- | --- | --- | --- | --- |
| **LinearSVC** | C = 1 | 0.834 | **0.829** | **0.894** | **0.899** |
| Logistic Regression | C = 5 | 0.828 | 0.825 | 0.889 | 0.894 |
| Multinomial NB | α = 0.1 | 0.793 | 0.799 | 0.859 | 0.862 |
| Complement NB | α = 0.1 | 0.755 | 0.752 | 0.844 | 0.859 |
| Dummy (stratified) | none | none | 0.205 | 0.262 | 0.263 |

Per-class F1 of LinearSVC ([`results/per_class_metrics.csv`](results/per_class_metrics.csv)): Desporto 0.994, Saúde 0.908, Crime 0.872, Economia 0.841, Política 0.530 (precision 0.70, recall 0.42).

Criteria fixed before execution ([`results/validation_report.json`](results/validation_report.json)):

| Criterion | Result | Observed |
| --- | --- | --- |
| C1: dump hash, 5 classes in both splits, 0 ID overlap, ≥ 1,000 articles | **passed** | 8,984 articles, 0 overlap, hash match |
| C2: LinearSVC and Logistic Regression macro F1 ≥ 0.78 and accuracy ≥ 0.80 | **passed** | 0.829 / 0.899 and 0.825 / 0.894 |
| C3: every model beats the dummy by ≥ 0.40 macro F1 | **passed** | margins 0.547 to 0.624 |
| C4: best linear model ≥ Multinomial NB − 0.02 | **passed** | 0.829 vs 0.799 |
| C5: required files present, non-empty, no NaN | **passed** | all present |
| 1-slot vs 2-slot speedup | **not measured** | only the 1-slot reference run was executed |

Observations: the linear models lead, as in the paper's classical comparison, and Naive Bayes trails by 3 to 8 macro-F1 points. Sports is almost perfectly separated. *Política* is the hard class: it is the smallest (665 training articles) and LinearSVC finds only 42% of its test articles, most of which it assigns to economy or crime. The data come from the 2026 dump, not the paper's 2022 snapshot, and 1.65% of the paper's IDs are missing, so exact equality with the paper's numbers is not expected.

Resources: on one slot the branches ran one after another. Fetch and XML extraction took 244 s; the four classifier branches took 133 to 210 s each (Logistic Regression slowest). CPU seconds are estimates from Docker samples taken about every 10 s; observed peak memory per activity was 22 to 349 MiB (sampled, not true peaks; the 12 s split and aggregate steps got one sample each, so their CPU estimate is 0). Tables: [`results/activity-metrics.csv`](results/activity-metrics.csv), [`results/cpu-memory-series.csv`](results/cpu-memory-series.csv), [`results/activity-timeline.csv`](results/activity-timeline.csv).

Scope and limitations: one dump, one seed, one split, one run, classical models only. 2-slot or larger runs were **not measured**, so no parallel speedup or cross-schedule determinism is reported.

## 7. Images and walkthrough

![Corpus class balance](assets/corpus_class_balance.png)

Articles per category in the train and test splits; sports is about a third of the corpus and politics under 10%.

![Model comparison](assets/model_comparison_f1.png)

Macro F1 and accuracy for the four classifiers and the dummy baseline on the 901 test articles.

![Per-class F1](assets/per_class_f1.png)

F1 per category and model: every model struggles most with *Política*.

![Confusion matrix of the best model](assets/confusion_matrix_best.png)

Normalised confusion matrix of LinearSVC; the off-diagonal mass sits in the politics row.

![Workflow DAG and measured 1-slot timeline](assets/dag-and-slot-timeline.png)

The DAG with four independent classifier branches, and the measured timeline of the 1-slot reference run. All figures come from the measured run; none is illustrative.
