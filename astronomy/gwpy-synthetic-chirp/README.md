# A synthetic gravitational-wave chirp with GWpy

A chirp rises in frequency over time. This workflow places a known chirp in colored Gaussian noise and compares three ways to examine it. The noise-only control uses the identical noise realization, so differences reflect the injected signal. Both records are synthetic and make no claim about a real detector event.

## Authors, references, and licenses

Duncan M. Macleod, Joseph S. Areeda, Scott B. Coughlin, Thomas J. Massinger, and Alexander L. Urban, “GWpy: A Python package for gravitational-wave astrophysics,” *SoftwareX* 13 (2021), 100657. GWpy supplies the spectral estimation, whitening and Q-transform routines. [DOI: 10.1016/j.softx.2021.100657](https://doi.org/10.1016/j.softx.2021.100657)

The workflow uses [GWpy](https://github.com/gwpy/gwpy) 4.1.0 under GPL-3.0-or-later. The synthetic time series is generated in the workflow from seed 42, with 32,768 samples at 2,048 Hz. No detector strain is downloaded.

## Activities

1. Generate the input and control. Apply a smooth frequency-dependent weighting to seeded Gaussian noise and add a 40–220 Hz synthetic chirp to one copy.
2. Estimate the control noise amplitude spectral density and use it to whiten and band-pass both records. Report the background standard deviation after the 30–350 Hz band-pass.
3. Compute Q-transform spectrograms for both records, with the same time and frequency display bounds. Report peak normalized tile energy and location.
4. Compute the matched-filter signal-to-noise ratio by correlating both records with the known template, weighted by the control noise spectrum.

The three analysis branches can run concurrently after input generation. To generate a portable definition, run `python3 scripts/create_workflow.py > workflow.json` and import it in an AkôFlow daemon with the `community-docker-local` runtime.

## Measured result

Run `gwpy-four-slot-v2` completed all four activities. The matched filter recovered the injected chirp with peak SNR **39.06** at **8.0000 s**. The noise-only control peak was **4.72**. The peak Q-transform energy was **216.20** at **7.960 s** and **194.8 Hz**, compared with **16.94** for the control. The background standard deviation after the 30–350 Hz band-pass was **0.486** in the whitened signal record.

![Time-frequency Q-transform of injection and noise control](assets/qtransform.png)

The two panels share a color scale. The narrow upward track in the injection panel can be compared with fluctuations in the noise-only control.

![Control spectrum and band-limited whitened records](assets/whitening.png)

![Matched-filter response around the known injection time](assets/matched-filter.png)

The background standard deviation is measured after the band-pass, which removes power outside the passband and changes the full-band whitening normalization. These results describe this synthetic input and the implemented settings.
