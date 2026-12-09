# Confined groundwater flow with FloPy and MODFLOW 6

Can a finite-volume groundwater solver reproduce a known hydraulic head gradient, the time response of a pumping well, and conservation of water in a heterogeneous aquifer? This benchmark uses three synthetic cases with no external observations.

![Simulated confined-aquifer head map and cross-section compared with the analytical solution](assets/steady.png)

The input activity writes the aquifer specification. Three independent branches then solve a steady confined gradient with fixed heads, a fully penetrating transient pumping well, and steady flow through two conductivity zones. The transient and heterogeneous cases use three confined layers. The steady reference uses 5 km between the fixed-head cell centers. The well pumps 1,000 m³/day for ten days. The transient grid uses 50 m cells near the well and expands outward to keep the boundaries far from the analytical comparison locations. The last two activities check model outputs and generate figures.

![MODFLOW 6 transient drawdown and analytical Theis curves at three radii](assets/theis.png)

![Head gradient across the low-conductivity zone and cumulative water budgets](assets/heterogeneous.png)

The comparison uses analytical Theis drawdown for an infinite, homogeneous confined aquifer. A finite Cartesian grid and discrete time steps introduce approximation error, particularly close to the well. The water-budget check uses cumulative volumes from the MODFLOW listing. This is a single-profile benchmark, not a site-specific groundwater assessment.

## Authors and references

Mark Bakker, Vincent Post, Christian D. Langevin, Joseph D. Hughes, Jeremy T. White, J. Jeffrey Starn, and Michael N. Fienen (2016), *Scripting MODFLOW Model Development Using Python and FloPy*, **Groundwater** 54(5), 733–739, [DOI 10.1111/gwat.12413](https://doi.org/10.1111/gwat.12413). The workflow uses [FloPy 3.12.0](https://pypi.org/project/flopy/3.12.0/) and the USGS [MODFLOW 6.7.0 solver release](https://github.com/MODFLOW-ORG/modflow6/releases/tag/6.7.0). The pumping reference uses Charles V. Theis (1935), *The relation between the lowering of the piezometric surface and the rate and duration of discharge of a well using ground-water storage*, [DOI 10.1029/TR016i002p00519](https://doi.org/10.1029/TR016i002p00519).

This is an original synthetic method benchmark. FloPy and the USGS solver retain their upstream terms. Workflow-generated data and figures may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import the definition with a local Docker runtime. The image build installs the pinned Python stack and the official CPU solver. The six activities do not require network access at runtime.

## Measured results

6 of 6 scientific checks passed. Maximum steady head error was 4.67e-10 m.  Theis relative RMSE: 100 m 0.56%, 250 m 0.28%, 500 m 0.42%. Maximum budget discrepancy was 0%.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| heterogeneous | 6.52 | 60.0 | 1 |
| render | 7.10 | 60.2 | 1 |
| stage | 7.70 | 15.2 | 1 |
| steady | 8.10 | 62.0 | 1 |
| theis | 21.27 | 131.3 | 2 |
| validate | 4.82 | 49.2 | 1 |
