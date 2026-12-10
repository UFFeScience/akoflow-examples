# What IceCube and Daya Bay constrain together

This workflow evaluates the Newtrinos.jl three-flavour likelihood on a 195-point grid in the mixing angle θ₂₃ and mass splitting Δm²₃₁. IceCube's atmospheric-neutrino sample and Daya Bay's reactor-antineutrino sample use different baselines and observables. The separate surfaces show which parts of the joint result each dataset constrains.

## Authors, experiments and data

Philipp Eller and David Schultheiß, [Newtrinos.jl: A Julia Package for Global Analysis of Neutrino Data](https://doi.org/10.21105/joss.09644), *Journal of Open Source Software* 11 (2026), 9644. This example uses registered Newtrinos.jl 0.1.1 under its MIT license and adapts the upstream joint-analysis example.

Atmospheric data and detector simulation are credited to the IceCube Collaboration and its [DeepCore verification data release](https://doi.org/10.7910/DVN/B4RITM). Reactor data are credited to the Daya Bay Collaboration and its [3,158-day oscillation analysis](https://doi.org/10.1103/PhysRevLett.130.161802) and [public data release](https://doi.org/10.5281/zenodo.17587229). The Daya Bay branch uses the package's simple prompt-spectrum model. Experimental inputs are read as shipped in the package, and the result exports derived likelihood grids rather than event data.

## Workflow

**Prepare** writes the common θ₂₃ and Δm²₃₁ grid. **IceCube** and **Daya Bay** independently evaluate their likelihoods and the identity-mixing control. **Combine** adds the two log likelihoods at each shared grid point, records each best grid point and compares the joint optimum with the no-oscillation control. **Render** plots the surfaces and slices.

Import the workflow from the Hub and run with Docker. The scan holds other oscillation and nuisance parameters at their package defaults. The curves show minima over the displayed angle grid only. These are conditional likelihood comparisons, not a fully profiled global fit, confidence intervals or a calibrated significance for the no-oscillation hypothesis. The bound on local parallelism is intended to limit peak Julia memory.

## Evidence

![IceCube, Daya Bay and joint conditional likelihoods](assets/likelihood-surfaces.png)

The stars mark the best evaluated points. The panels share a deviance color scale, clipped above 16 to keep the vicinity of each minimum visible.

![Mass-splitting slices minimized over the angle grid](assets/mass-splitting-slices.png)

Each curve minimizes its own conditional surface over the sampled angle values. A flatter curve implies less information on the displayed mass-splitting range, given the fixed model settings.

## Measured results

All five activities completed. The joint grid maximum was at θ₂₃ = 0.7950 rad and Δm²₃₁ = 0.002739 eV². The observed no-oscillation conditional deviance was 6761.22.

[Best grid points](results/best-grid-points.csv) · [Joint likelihood](results/joint-scan.csv) · [Validation](results/validation.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 32.29 | 272.2 | 3 |
| icecube | 217.34 | 2085.9 | 20 |
| dayabay | 150.14 | 1923.1 | 15 |
| combine | 5.95 | 73.6 | 1 |
| render | 116.72 | 1143.8 | 11 |
