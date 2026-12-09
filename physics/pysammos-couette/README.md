# Granular Couette shear with Pysammos

How do kernel width and grid spacing change the continuum fields inferred from discrete particles? This example creates 4,000 synthetic particles with a prescribed linear velocity gradient and coarse-grains their mass, momentum, and kinetic stress. A second calculation sets every particle velocity to zero without changing the positions.

## Author / reference

Claudia Elijas-Parra, Eric C. P. Breard, John P. Morrissey, P. J. Zrelak, and Mark Naylor (2026), “Pysammos 1.0.0: a discrete-to-continuum transformation Python tool to analyse the rheology of granular materials,” *Geoscientific Model Development* 19, 9519–9553, [doi:10.5194/gmd-19-9519-2026](https://doi.org/10.5194/gmd-19-9519-2026). The original [Pysammos modules](https://github.com/Claudia-Elijas/pysammos/tree/1abef185aa7f0e20aa406f465c184ba5b0fda160) are GPL-3.0. The image retrieves them unmodified along with the upstream license. Synthetic data and tables are CC0-1.0. Figures are CC BY 4.0.

## Workflow

1. Generate the particle positions, masses, and velocities with a fixed seed. Particle diameter is 2 mm and the prescribed shear rate is 20 s⁻¹.
2. Run three independent branches. Compute the reference fields, sweep three widths by three spacings, and check a static snapshot with the same positions and zero velocities.
3. Compare integrated and discrete mass, fit the interior velocity profile, measure smoothing of density, and verify that static velocity, strain rate, and kinetic stress vanish. Then render the input and result figures.

This adaptation uses the upstream truncated Gaussian normalization and native scalar reducer. A SciPy neighbor search provides particle-to-grid lists. Mass conservation integrates over the padded grid that contains kernel support, while shear and fluctuation diagnostics use the interior. The kinetic component is the local second central moment of velocity, not a contact-stress estimate or a reproduction of the paper's DEM cases. No external DEM input is required.

## Input and results

![Particle positions colored by prescribed velocity](assets/input.png)

![Interior velocity, density, and kinetic-stress profiles](assets/profiles.png)

![Kernel and grid sensitivity](assets/sweep.png)

## Reproduce

Generate a workflow JSON with `python3 scripts/create_workflow.py` and import it into AkôFlow. Scientific activities run on the CPU with one thread per process. Results describe a single successful run without a repeat-run or slot-speedup comparison.

## Measured results

All six AkôFlow activities completed. 4 of 5 scientific checks passed. The fitted shear rate was 19.969 s⁻¹ versus 20 s⁻¹ prescribed, with R²=1.00000. Worst full-grid mass error was 0.296%. Static maximum kinetic stress was 0 Pa. Criteria not met: smoothing_monotonic.

[Validation details](results/validation.json) · [Sweep results](results/sweep.csv)

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak. A dash indicates that no memory sample was recorded for that activity.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| prepare | 13.98 | 98.4 | 2 |
| null | 23.50 | 94.0 | 2 |
| sweep | 116.86 | 392.2 | 11 |
| baseline | 23.44 | 93.0 | 2 |
| report | 13.54 | 102.8 | 2 |
| render | 18.73 | 97.6 | 2 |
