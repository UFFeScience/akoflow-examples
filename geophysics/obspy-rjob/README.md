# Three-component seismic diagnostics with ObsPy

This workflow takes a colocated vertical, north and east seismogram and asks when signal energy increases, where it sits in frequency, and how the instrument's recorded motion is oriented. It uses the observed RJOB example bundled with ObsPy, not a synthetic arrival.

![Raw three-component RJOB waveforms](assets/input.png)

The axes show recorded counts, not calibrated ground displacement or velocity. The three components share the same time axis.

## Authors, reference and data

Moritz Beyreuther, Robert Barsch, Lion Krischer, Tobias Megies, Yannik Behr, and Joachim Wassermann (2010), “ObsPy: A Python Toolbox for Seismology,” *Seismological Research Letters* 81(3), 530–533. [DOI 10.1785/gssrl.81.3.530](https://doi.org/10.1785/gssrl.81.3.530). This is a method adaptation, not a replication of an event catalog. It uses the built-in [ObsPy 1.5.2](https://pypi.org/project/obspy/1.5.2/) example loaded by `obspy.read()`. The helper loads the packaged [example.npz arrays](https://github.com/obspy/obspy/blob/1.5.2/obspy/core/data/example.npz) and assigns fixed trace headers. Credit for the waveform distribution and software goes to the ObsPy project. Preserve the [upstream LGPL license and notices](https://github.com/obspy/obspy/blob/1.5.2/LICENSE.txt).

## Workflow

1. Ingest the RJOB EHZ, EHN and EHE traces. Check alignment, taper and detrend, and generate a plot of the raw input.
2. Run three independent activities. Recursive STA/LTA compares 1-second and 10-second windows after a 1–10 Hz bandpass. A spectral branch measures Welch PSD, displays the vertical spectrogram, and measures Hilbert envelope peaks on detrended traces. A polarization branch measures covariance eigenvalues in sliding 2-second windows and rotates the strongest window over a 5° horizontal grid.
3. Combine branch results and report the proposed numerical checks. An STA/LTA trigger is not a manually picked P or S arrival. The radial/transverse energy ratio identifies a horizontal axis with 180° ambiguity, not a uniquely determined back-azimuth.

Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow with the Docker runtime. All five activities run offline after the image is built.

## Measured results

Run `obspy-four-slot-v2` completed all five activities. The trace starts at **2009-08-24T00:20:03.000000Z**. Each channel contains **3,000 samples at 100 Hz**, covering 29.99 s from the first to last sample.

![STA/LTA curves, detection threshold and trigger windows](assets/triggers.png)

Orange bands show the detected windows. The dotted line is the 3.5 onset threshold. The release threshold is 1.0.

| Channel | First trigger onset (s) | Peak STA/LTA | Welch peak (Hz) | Hilbert envelope peak (s) |
| --- | ---: | ---: | ---: | ---: |
| EHZ | None | 1.53 | 0.39 | 8.03 |
| EHN | None | 1.31 | 0.39 | 6.44 |
| EHE | None | 1.52 | 0.39 | 5.73 |

![Welch spectra and vertical spectrogram](assets/spectral.png)

The left panel compares spectral power across components. The right panel shows how the vertical component's spectrum changes over the record.

![Horizontal particle motion, polarization measures and rotation sweep](assets/polarization.png)

The strongest covariance window is centered at **6.50 s**. Rectilinearity was **0.472**, planarity **0.405** and incidence **59.6°**. The best horizontal axis on the grid was **0° modulo 180°**, with a radial/transverse energy ratio of **1.74**.

Proposed numerical checks not met: triggers_all, trigger_onset_match, vertical_envelope_within_trigger. No second scheduling profile was run.
