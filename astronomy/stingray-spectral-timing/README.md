# X-ray spectral timing with Stingray

Can a timing pipeline recover a quasi-periodic oscillation and the delay between two count-rate signals? This benchmark builds synthetic soft and hard light curves with a 1.5 Hz QPO, a 0.2 Hz input width, and a hard-band delay of 50 ms.

![Short excerpt from the synthetic soft and hard count series](assets/inputs.png)

The example shows an eight-second excerpt. Each band contains 1,024 seconds at 16 samples per second. Both have correlated red noise and independent Poisson counting noise. The seed is 2026, and no observing data or external downloads are used at runtime.

## Authors and reference

Daniela Huppenkothen, Matteo Bachetti, Abigail L. Stevens, Simone Migliari, Paul Balm, Omar Hammad, Usman Mahmood Khan, Himanshu Mishra, Haroon Rashid, Swapnil Sharma, Evandro Martinez Ribeiro, and Ricardo Valles Blanco (2019), “Stingray: A Modern Python Library for Spectral Timing,” *The Astrophysical Journal* 881(1), 39. [DOI 10.3847/1538-4357/ab258d](https://doi.org/10.3847/1538-4357/ab258d). This is a method adaptation using [Stingray 2.3.2](https://pypi.org/project/stingray/2.3.2/) under its [upstream MIT license](https://github.com/StingraySoftware/stingray/blob/v2.3.2/LICENSE.rst).

## Workflow

1. Generate both light curves, together with a manifest of the injected parameters.
2. Run three independent activities on 32-second segments. Estimate the Leahy-normalized power and high-frequency mean, fit the QPO on the soft band, and compute cross-spectral lag and coherence.
3. Combine the outputs and evaluate the numerical checks. A positive lag here means the hard band is delayed. Stingray receives the hard series first to give that sign. The reported QPO-band lag is a cross-power-weighted average over 1.2–1.8 Hz. Raw coherence is bounded for the check, and the intrinsic estimate is shown separately.

The exact Poisson expectation of 2 applies to pure, Poisson-distributed counts. The measured high-frequency mean can also contain residual source power. This is a synthetic recovery exercise, not evidence of an observed astronomical QPO.

Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and import into AkôFlow using the Docker runtime. The workflow runs five activities.

## Measured results

Run `stingray-four-slot-v1` completed all five activities. The periodograms average **32** segments.

![Leahy-normalized power spectra for both bands](assets/power.png)

The mean Leahy power in the shaded 4–7.5 Hz band was **2.149** (soft) and **2.152** (hard), against the pure Poisson reference of 2.

![Soft-band Lorentzian fit and the injected QPO frequency](assets/qpo.png)

The fitted centroid was **1.5046 ± 0.0052 Hz** and the fitted FWHM was **0.220 Hz**. The quoted centroid uncertainty is local to the fit.

![Cross-spectral hard lag and coherence around the simulated QPO](assets/cross.png)

The hard-band lag was **50.16 ms**, against the injected 50 ms. The cross-power-weighted raw coherence in the shaded QPO band was **0.942**. The plot also includes the noise-corrected intrinsic estimate and does not treat it as a bounded raw coherence value.

Proposed checks not met: none. No second scheduling profile was run.
