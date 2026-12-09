# Persistence diagram distances and images with Persim

How do persistence-diagram distances respond to controlled perturbations, and can persistence images separate one-loop, two-loop and near-diagonal noise patterns? The workflow generates finite synthetic diagrams directly, without computing a filtration from point clouds.

![Synthetic input diagrams and mean exact distances versus perturbation scale](assets/stability.png)

One activity generates 30 diagrams per class plus bounded perturbations of ten reference diagrams. Three independent branches then compute exact bottleneck and Wasserstein distances, compare Sliced Wasserstein and the distance induced by the heat kernel, and build persistence images. The final activities check the thresholds and render the plots.

![Sliced versus exact Wasserstein distance, colored by perturbation strength](assets/sliced.png)

![Mean persistence images for the one-loop, two-loop and noise classes, sharing a color scale](assets/images.png)

Sliced Wasserstein uses 50 projections. Images use a fixed 20 × 20 grid, Gaussian smoothing, and a weight proportional to persistence. Nearest-centroid accuracy uses a stratified held-out split. This controlled benchmark checks method behavior, not generalization to real data. Only one AkôFlow execution profile is used.

## Authors and references

Nathaniel Saul, Michael Catanzaro, Kostya Lyman, and Roberto Panai (2024), *scikit-tda/scikit-tda: v1.1.1*, Zenodo, [DOI 10.5281/zenodo.12785932](https://doi.org/10.5281/zenodo.12785932). The workflow uses the MIT-licensed [Persim v0.4.3 release](https://github.com/scikit-tda/persim/tree/v0.4.3). The image representation follows Henry Adams, Tegan Emerson, Michael Kirby, Rachel Neville, Chris Peterson, Patrick Shipman, Sofya Chepushtanova, Eric Hanson, Francis Motta, and Lori Ziegelmeier (2017), *Persistence Images: A Stable Vector Representation of Persistent Homology*, [JMLR 18(8), 1–35](https://jmlr.org/papers/v18/16-337.html).

The diagrams, results and figures are original synthetic outputs. They may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import it with the local Docker runtime. The pinned CPU-only container requires no network during execution.

## Measured results

5 of 6 scientific checks passed. Exact and sliced Wasserstein rank correlation was 0.991. Persistence image held-out accuracy was 100.0%, with noise image norm 13.2% of the signal mean. Checks outside target: axioms.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| approx | 11.02 | 34.0 | 1 |
| exact | 7.91 | 36.5 | 1 |
| images | 7.26 | 32.0 | 1 |
| render | 6.29 | 40.0 | 1 |
| report | 4.93 | 34.8 | 1 |
| stage | 6.32 | 30.7 | 1 |
