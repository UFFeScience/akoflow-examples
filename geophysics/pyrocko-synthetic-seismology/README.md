# Synthetic seismic picking and source diagnostics with Pyrocko

Can a short-term/long-term average (STA/LTA) trigger recover known seismic arrivals as noise increases? Can an instrument response be applied and removed without distorting a band-limited signal? This benchmark builds deterministic reference signals and sources to answer both questions.

![Twelve synthetic vertical waveforms and reference versus picked P arrivals at three noise levels](assets/waveforms.png)

The input activity generates a three-component, 12-station synthetic array at 100 Hz and a controlled displacement waveform. Three independent branches then evaluate P/S arrival picking at 20, 10 and 5 dB, apply and invert a pole-zero instrument response in the 0.1–10 Hz passband, and decompose four synthetic seismic moment tensors. Pick errors are measured in a window around known synthetic arrivals, with earlier triggers counted separately. This is not blind event association.

![Response round-trip power spectra and recovered waveform residual](assets/response.png)

![Isotropic, double-couple, and compensated linear vector dipole fractions](assets/moments.png)

The moment tests distinguish the Frobenius scalar moment from the standard-decomposition normalization. Magnitude is checked using the native Pyrocko formula (`log10(M0 × 10^7)/1.5 − 10.7`). The reference convention using 9.1 in SI is also reported, but not treated as numerically identical. Nodal planes are reported only for the pure double-couple source. No second execution profile is compared.

## Authors and references

Sebastian Heimann, Marius Kriegerowski, Marius Paul Isken, Simone Cesca, Simon Daout, Francesco Grigoli, Carina Juretzek, Tobias Megies, Nima Nooshiri, Andreas Steinberg, Henriette Sudhaus, Hannes Vasyura-Bathke, Timothy Willey, and Torsten Dahm (2017), *Pyrocko – An open-source seismology toolbox and library*, GFZ Data Services, [DOI 10.5880/GFZ.2.1.2017.001](https://doi.org/10.5880/GFZ.2.1.2017.001). See [Pyrocko 2026.11.20](https://pypi.org/project/pyrocko/2026.11.20/) and the [Pyrocko manual](https://pyrocko.org/docs/current/). Pyrocko retains its GPL-3.0-or-later terms.

The signals, instrument and tensors are synthetic. The workflow uses no external seismic archive or upstream figures. Workflow-generated data and figures may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import the definition into AkôFlow with a local Docker runtime. The container build uses the pinned CPU-only Pyrocko wheel and activities run offline.

## Measured results

4 of 5 scientific checks passed. Median absolute P-picking errors (20 and 10 dB): 0.05500000000000149, 0.046212121212121815 seconds. The relative instrument-response round-trip error was 6.41e-13. Checks outside target: arrivals.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| moments | 7.67 | 41.3 | 1 |
| picks | 6.51 | 40.4 | 1 |
| render | 7.73 | 40.6 | 1 |
| report | 4.23 | 31.5 | 1 |
| spectral | 8.81 | 44.9 | 1 |
| stage | 7.56 | 38.2 | 1 |
