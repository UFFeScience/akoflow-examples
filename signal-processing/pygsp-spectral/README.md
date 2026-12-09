# Spectral graph signal processing with PyGSP

How does a signal diffuse over an irregular sensor graph? How close is an
eigendecomposition-free polynomial filter to exact spectral filtering? This
CPU benchmark uses 256 synthetic vertices to measure diffusion, approximation
error, and noise removal. It does not use real sensor measurements.

## Workflow

1. Generate a seeded irregular sensor graph and three input signals: a unit
   impulse, an exactly bandlimited signal, and a noisy copy at 5 dB input SNR.
2. Run three independent analyses in parallel. On the sensor graph, check
   Parseval's identity and track the Dirichlet energy of the diffusing impulse.
   On a separate 16×16 grid, compare PyGSP's Chebyshev and exact filtering for
   Heat and Mexican Hat kernels. On the sensor graph, recover the bandlimited
   signal with an exponential low-pass window.
3. Aggregate numeric results, record which scientific thresholds passed, and
   render the results. Exact filtering serves as a baseline, not as evidence
   of a polynomial performance advantage at this small scale.

## Author and reference

Michaël Defferrard, Lionel Martin, Rodrigo Pena, and Nathanaël Perraudin,
[PyGSP: Graph Signal Processing in Python](https://doi.org/10.5281/zenodo.1003157),
Zenodo software archive (2017). This workflow adapts the
[PyGSP 0.6.1 filter API](https://pygsp.readthedocs.io/en/stable/reference/filters.html).
For the underlying method, see David I. Shuman, Sunil K. Narang, Pascal
Frossard, Antonio Ortega, and Pierre Vandergheynst,
[The Emerging Field of Signal Processing on Graphs](https://doi.org/10.1109/MSP.2012.2235192),
IEEE Signal Processing Magazine 30(3), 83–98 (2013).

[PyGSP](https://github.com/epfl-lts2/pygsp) is BSD-3-Clause. The graph and signal
data are generated locally using seed 42; there is no separately licensed
external dataset. Preserve the upstream notices when redistributing its code.
The denoising filter uses the known synthetic spectral cutoff, so this is a
controlled recovery benchmark, not a tuned result on unseen data.

## Run

Import v1 from the AkôFlow Hub and select the installed CPU Docker environment
with four scheduling slots. The three independent analysis activities can
overlap, with one worker thread and 512 MiB scheduling budget per activity.
The reported evidence comes from one successful run, without a separate
single-slot equivalence or speedup benchmark.

## Measured results

Parseval relative error was 4.44e-16. Dirichlet energy fell from 1.453 to 0.0005271. At degree 40, the relative errors were 1.09e-14 for Heat and 0.00391 for Mexican Hat. The filter gained 1.03 dB and reduced RMSE by 11.2%. 5 of 8 scientific checks passed. Missed thresholds: snr_gain, rmse_reduction, MexicanHat_final.

![Heat diffuses outward from a central sensor over four scales](assets/heat.png)

Heat diffuses outward from a central sensor over four scales.

![Chebyshev approximation error by polynomial degree](assets/chebyshev.png)

Chebyshev approximation error by polynomial degree.

![Clean, noisy, and recovered signals and their graph Fourier energy](assets/denoise.png)

Clean, noisy, and recovered signals and their graph Fourier energy.
