# Validation report (#1417, synthetic corpus)

| id | criterion | passed | observed |
|---|---|---|---|
| C1 | >= 2 of 3 models incl. KeyNMF reach ARI>=0.70, NMI>=0.72, TD>=0.75, 0 NaN/Inf | True | `{"keynmf": {"ARI": 1.0, "NMI": 1.0, "TD": 1.0, "nonfinite": 0, "meets": true}, "s3": {"ARI": 0.6104, "NMI": 0.7247, "TD": 0.75, "nonfinite": 0, "meets": false}, "gmm": {"ARI": 1.0, "NMI": 1.0, "TD": 1.0, "nonfinite": 0, "meets": true}}` |
| C2 | null KeyNMF ARI<=0.05, NMI<=0.08, ARI gap>=0.65 | True | `{"ARI_null": 0.0, "NMI_null": 0.0062, "ARI_gap": 1.0}` |
| C3 | KeyNMF repeat ARI>=0.9999 and max|diff|<=1e-10 | True | `{"ARI_repeat": 1.0, "max_abs_diff": 0.0}` |
| C4 | 2-slot speedup >= 1.25x | not measured | `"not measured (single 1-slot reference run)"` |
| C5 | expected outputs exist and are non-empty (gallery checked in render-gallery) | True | `["corpus.json", "null_corpus.json", "embeddings.npy", "keynmf_metrics.json", "s3_metrics.json", "gmm_metrics.json", "null_determinism_metrics.json"]` |
