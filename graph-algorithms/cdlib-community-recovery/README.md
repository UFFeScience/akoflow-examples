# Community recovery under network mixing with CDlib

How much can community detection recover when edges increasingly cross known group boundaries? The three input graphs each have 400 nodes and four planted blocks. Each panel below shows the adjacency matrix in planted node order. As mixing grows, the dense diagonal blocks become harder to distinguish from the rest of the graph.

![Input adjacency matrices for strong, moderate and weak planted communities](assets/input-networks.png)

After input generation, three independent branches run. The first compares Louvain, Leiden, greedy modularity and label propagation on the exclusive partitions. It reports recovery with normalized mutual information (NMI), adjusted Rand index (ARI) and variation of information, alongside modularity, conductance and internal density. The second evaluates DEMON and four-clique percolation on an 80-node overlapping fixture with eight shared nodes. The third independently compares partitions with one another and tests metric identities. The final activities aggregate the checks and render the plots.

![Recovery and structural quality as inter-block mixing increases](assets/recovery-and-quality.png)

![Pairwise NMI by mixing regime, including comparison to the planted partition](assets/partition-similarity.png)

The graphs are deterministic synthetic fixtures, not social-network observations. The overlapping fixture uses a structured ring of dense communities, so it is a sanity check, not evidence of general performance on noisy networks. The workflow uses one execution profile and one seed per mixing regime.

## Authors and references

Giulio Rossetti, Letizia Milli, and Rémy Cazabet (2019), *CDLIB: a python library to extract, compare and evaluate communities from complex networks*, **Applied Network Science** 4, 52, [DOI 10.1007/s41109-019-0165-9](https://doi.org/10.1007/s41109-019-0165-9). The benchmark uses the BSD-2-Clause [CDlib 0.4.1 distribution](https://pypi.org/project/cdlib/0.4.1/) and [official documentation](https://cdlib.readthedocs.io/en/stable/). Overlapping NMI uses the normalization proposed by Aaron F. McDaid, Derek Greene, and Neil Hurley (2011), [arXiv:1110.2515](https://arxiv.org/abs/1110.2515).

The benchmark is a method adaptation. The generated graph data and figures may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import the definition into AkôFlow with a local Docker runtime. The pinned CPU-only image needs no network access during activity execution.

## Measured results

4 of 4 scientific checks passed. Mean NMI by mixing regime: strong 1.000, moderate 0.715, weak 0.027. Overlapping NMI: DEMON 1.000, 4-clique 1.000.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| comparison | 12.48 | 59.5 | 1 |
| crisp | 25.94 | 58.1 | 3 |
| overlapping | 20.31 | 58.1 | 2 |
| render | 8.53 | 39.7 | 1 |
| stage | 16.78 | 134.3 | 2 |
| validate | 5.69 | 37.7 | 1 |
