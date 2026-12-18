# Validation report (#1416, synthetic data)

| id | criterion | passed | observed |
|---|---|---|---|
| C1a | ARI_sce >= 0.85 | True | 0.9111 |
| C1b | NMI_sce >= 0.82 | True | 0.9119 |
| C1c | Silhouette_sce >= 0.40 and no NaN/Inf | True | 0.4437 |
| C2a | ARI_sce >= median(ARI_single) - 0.02 | False | {'ari_sce': 0.9111, 'median_single': 0.9355} |
| C2b | SCE run-to-run ARI variance < single-SOM variance | True | {'var_sce_AB': 0.0016587289182575596, 'var_single': 0.00590381361921796} |
| C3a | Silhouette_null <= 0.18 | True | 0.0923 |
| C3b | Silhouette gap >= 0.22 | True | 0.3514 |
| C3c | ARI_null vs shuffled in [-0.05, 0.05] | True | 0.00031 |
| C4a | ARI_repeat >= 0.9999 | True | 1.0 |
| C4b | weight max |diff| <= 1e-10 | True | 0.0 |
| C5a | 2-slot speedup >= 1.25x | not measured | not measured (1-slot reference run only) |
| C5b | expected outputs exist and are non-empty | True | ['single_som_runs.csv', 'sce_ensembles.csv', 'lattice_sensitivity.csv', 'dataset_manifest.json'] |
