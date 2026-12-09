# Time-series images and classification with pyts

The same one-dimensional signal can be represented as a texture, a sequence
of symbolic words, or a set of convolution features. This example compares
those representations on a synthetic benchmark with known class labels.

1. Generate 300 Cylinder–Bell–Funnel series with 128 samples each and fix
   five stratified, shuffled folds. Generate four analytical waveforms to
   illustrate the image representations.
2. Run four independent branches. Encode the waveforms as GASF, GADF, MTF
   and recurrence images. Compare the BOSSVS and SAXVSM dictionaries, ROCKET
   with a ridge classifier, and one-nearest-neighbor DTW on the same outer
   folds. Each estimator is fitted only on its training fold.
3. Collect accuracy, macro-F1, confusion matrices, runtime and image
   invariants, then render the comparisons.

A Markov transition **matrix** normalizes transitions between bins. A
Markov transition **field** looks up those probabilities for pairs of time
indices, then aggregates pixels here. The field rows need not sum to one.
The workflow records the proposed row-sum test as a diagnostic and does not
treat a mismatch as evidence of a faulty implementation.

## Authors and references

Johann Faouzi and Hicham Janati (2020),
[pyts: A Python Package for Time Series Classification](https://www.jmlr.org/papers/v21/19-763.html),
*Journal of Machine Learning Research*, 21(46), 1–6.
This example uses [pyts 0.14.2](https://pypi.org/project/pyts/0.14.2/) under
BSD-3-Clause. The training data come from its documented
[Cylinder–Bell–Funnel generator](https://pyts.readthedocs.io/en/stable/generated/pyts.datasets.make_cylinder_bell_funnel.html).
All inputs are synthetic, and no runtime dataset download is needed. The
results are not reported scores on UCR datasets. Retain upstream notices
when redistributing the package.

## Run

Import v1 from the Hub and run with the installed CPU Docker daemon and
`community-docker-4slots`. Classifier timing includes fit and prediction,
and the first fold can include Numba compilation. One execution supplies
the evidence, with no slot-equivalence replay.

## Measured results

Mean accuracy / macro-F1 across the five folds: BOSSVS 99.0% / 99.0%; SAXVSM 96.3% / 96.3%; ROCKET 100.0% / 100.0%; DTW-kNN 99.7% / 99.7%. 15 of 16 recorded checks passed. Checks below target: mtf_row_sum_residual. The MTF row-sum diagnostic residual was 31.8.

![Examples from the three Cylinder–Bell–Funnel classes](assets/dataset.png)

Examples from the three Cylinder–Bell–Funnel classes.

![Four waveforms and their four image encodings](assets/encodings.png)

Four waveforms and their four image encodings.

![Mean cross-validation accuracy, macro F1 and runtime](assets/accuracy.png)

Mean cross-validation accuracy, macro F1 and runtime.

![Pooled, row-normalized test-fold confusion matrices](assets/confusion.png)

Pooled, row-normalized test-fold confusion matrices.
