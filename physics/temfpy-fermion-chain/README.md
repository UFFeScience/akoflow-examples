# Free-fermion ground states as matrix product states with TeMFpy

How much bond dimension does a matrix product state need to reproduce the ground state of an open chain? This workflow constructs a half-filled 24-site spinless chain, converts its exact Slater correlation matrix to a matrix product state (MPS), and checks the energy, correlations and entanglement against direct diagonalization.

## Authors and reference

This example adapts the method and software by Simon H. Hille and Attila Szabó, [TeMFpy, SciPost Physics Codebases 91 (2026)](https://doi.org/10.21468/SciPostPhysCodeb.91). The MPS observables are evaluated with TeNPy. Inputs are generated analytically in the workflow. No external dataset is required.

## Workflow

1. **Prepare** diagonalizes the one-particle hopping Hamiltonian and constructs a staggered potential without hopping as a control.
2. **Baseline**, **sweep** and **null** can run in parallel. The baseline uses a bond-dimension cap of 32. The sweep compares caps of 8, 16, 32 and 64. The null checks the atomic-limit product state, whose bond dimension should be one. TeMFpy 0.3.3 raises a singular-matrix error for the exactly diagonal projector. In that case the workflow records the error and constructs the exact occupation product state directly in TeNPy. The control does not count as a successful TeMFpy conversion.
3. **Report** checks observed quantities against the reference and the control. **Render** makes the figures from those outputs.

Import the workflow from the AkôFlow Hub and execute it using Docker. The [image recipe](source/Dockerfile) pins the numerical dependencies. One CPU thread per activity is sufficient for this chain. This is a small open-boundary example, not a benchmark of interacting systems or large-chain performance.

## Inputs and evidence

![Single-particle Hamiltonians and exact entropy](assets/inputs.png)

The hopping matrix couples neighboring sites. The purely diagonal control leaves the half-filled sites unentangled.

![Exact correlation matrix, reconstructed matrix and residual](assets/correlations.png)

This comparison shows where the MPS differs from the exact one-body correlations. Read the residual scale separately from the two correlation maps.

![Bond-dimension convergence and bipartite entropy](assets/convergence.png)

The errors and entropy show what improves as the MPS retains more Schmidt states. The atomic-limit control provides a zero-entanglement comparison.

## Measured results

All six AkôFlow activities completed. 3 of 4 scientific checks passed. Relative energy error was 7.53e-09, and the relative Frobenius error of the correlation matrix was 1.07e-05. The atomic-limit control had actual bond dimension 1 and central entropy -0 nats. Checks not met include physical invariants.

[Validation](results/validation.json) · [Bond-dimension sweep](results/sweep.csv) · [Atomic-limit control](results/null.json)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 6.40 | 11.5 | 1 |
| null | 6.07 | 61.5 | 1 |
| sweep | 13.29 | 61.6 | 1 |
| baseline | 6.89 | 51.0 | 1 |
| report | 3.07 | 55.1 | 1 |
| render | 11.67 | 62.9 | 1 |
