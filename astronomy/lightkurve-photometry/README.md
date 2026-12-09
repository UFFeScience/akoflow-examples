# Transit, oscillation and noise recovery with Lightkurve

Can a light-curve analysis recover a shallow repeating transit, separate
three oscillation modes, and reproduce the noise scaling expected when
averaging independent measurements? The workflow tests these questions
on three synthetic 60-day light curves at 30-minute cadence.

1. Generate a box-shaped transit with stellar variability, a three-tone
   pulsation curve, and a noise curve with added trends.
2. Run the BLS transit search after flattening and outlier clipping,
   the Lomb–Scargle search for the three injected frequencies, and
   the CDPP and binning check in parallel.
3. Compare against the injected values and render the folded transit,
   both periodograms and the noise-scaling comparison.

The transit is a box model without limb darkening or detector systematics.
Lightkurve's CDPP proxy detrends internally, so the measured comparison
is between two inputs to that estimator rather than a direct comparison
of raw scatter and flattened scatter. The inverse-square-root check uses
the injected independent noise without the added trends.

## Authors and reference

Geert Barentsen, Christina Hedges, Zé Vinícius, Nicholas Saunders,
and the Lightkurve contributors (2021),
[lightkurve/lightkurve: Lightkurve v2.0.9](https://doi.org/10.5281/zenodo.4654522),
Zenodo. This workflow uses the newer
[Lightkurve 2.6.0](https://pypi.org/project/lightkurve/2.6.0/) under MIT.
Preserve the upstream notices when redistributing it. No Kepler or TESS
observations are used. All inputs are generated with seed 20260331 and
no archive access is required.

## Run

Import v1 and select the installed CPU Docker environment
`community-docker-4slots`. Three scientific activities can run in
parallel. The results are from one execution without a slot-equivalence
replay.

## Measured results

BLS recovered a period of 3.4500 days, depth 1463 ppm, and SNR 44.8. The largest frequency error was 0.0000 per day. The white-noise binning slope was -0.483; the CDPP proxy fell by 47.7% after external flattening. 7 of 7 scientific checks passed. The CDPP changed from 382.7 to 200.2 ppm. The original run JSON fields labeled ppm contain fractional flux; the repository summary and gallery convert those values to ppm.

![Raw and flattened light curves and transit folded at the recovered period](assets/transit.png)

Raw and flattened light curves and transit folded at the recovered period.

![BLS and Lomb–Scargle periodograms with injected parameters marked](assets/spectra.png)

BLS and Lomb–Scargle periodograms with injected parameters marked.

![Two CDPP inputs and the binning law of injected white noise](assets/noise.png)

Two CDPP inputs and the binning law of injected white noise.
