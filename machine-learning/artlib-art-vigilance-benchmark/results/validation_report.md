# Validation report (#1419)

- C1 PASS: >=2 of 3 families best ARI>=0.80 and NMI>=0.82; 0 NaN/Inf -> {"passing": ["FuzzyART", "GaussianART", "HypersphereART"], "finite": true, "FuzzyART": {"rho": 0.85, "ari": 0.999, "nmi": 0.9985}, "GaussianART": {"rho": 0.3, "ari": 0.9417, "nmi": 0.942}, "HypersphereART": {"rho": 0.7, "ari": 1.0, "nmi": 1.0}}
- C2 PASS: n_clusters(0.85) >= n_clusters(0.30) for FuzzyART and HypersphereART -> {"FuzzyART": {"n_0.30": 5, "n_0.85": 7}, "HypersphereART": {"n_0.30": 5, "n_0.85": 6}}
- C3 FAIL: null ARI<=0.05, NMI<=0.08, ARI_best-ARI_null>=0.75 (best configuration) -> {"model": "HypersphereART", "rho": 0.7, "ari_null": 0.0005, "nmi_null": 0.0887, "margin": 0.9995, "max_null_ari_any_config": 0.0005}
- C4 PASS: FuzzyART repeat: ARI between runs == 1.0, max_abs_diff <= 1e-12 -> {"ari_between_runs": 1.0, "max_abs_diff": 0.0}
- C5 NOT MEASURED: 2-slot makespan speedup >= 1.25x -> "not measured (only the 1-slot reference run was executed)"
- C6 PASS: all expected tables exist and are non-empty (figures checked by render-gallery) -> ["dataset_real.csv", "dataset_null.csv", "dataset_manifest.json", "control_determinism_metrics.json", "fuzzy_art_metrics.json", "gaussian_art_metrics.json", "hypersphere_art_metrics.json"]
