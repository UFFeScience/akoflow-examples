# Spectra, source separation, and rhythm with librosa

Can the same analysis distinguish sustained tones from short clicks and
recover the rhythm of the clicks? This workflow builds an eight-second
synthetic recording at 22.05 kHz from three sustained tones (440,
659.25, and 880 Hz), a click every half-second, and low-level noise.

1. Generate the mixture and clean reference sources.
2. Run three independent analyses. Check STFT round-trip reconstruction
   and harmonic peaks, compare harmonic and percussive separation against
   the known sources, and estimate onset timing and global tempo.
3. Validate the outputs and render STFT, Mel and constant-Q views, the
   separated sources, and the detected onset and beat grids.

The rhythm branch uses a 256-sample hop to reduce tempo quantization.
Onset matches are one-to-one within 80 ms, with a stricter mean timing
error target of 25 ms. The click at time zero is excluded from recall.
The HPSS test separates synthetic sustained tones and broadband attacks.
It is not a benchmark for instrument or voice isolation in real recordings.

## Listen

[Mixture](assets/mixture.wav) · [Estimated harmonic source](assets/harmonic.wav) ·
[Estimated percussive source](assets/percussive.wav)

## Authors and reference

Brian McFee, Colin Raffel, Dawen Liang, Daniel P. W. Ellis, Matt McVicar,
Eric Battenberg, and Oriol Nieto (2015),
[librosa: Audio and Music Signal Analysis in Python](https://doi.org/10.25080/Majora-7b98e3ed-003),
Proceedings of the 14th Python in Science Conference.
This workflow uses [librosa 1.0.1](https://pypi.org/project/librosa/1.0.1/)
under the ISC license. Preserve upstream notices when redistributing the
package. All audio is generated locally using seed 42, with no sampled
recordings or external dataset.

## Run

Import v1 from the Hub and select the installed CPU Docker profile
`community-docker-4slots`. The three analyses can overlap. Results are
from one execution, without a separate slot-equivalence replay.

## Measured results

Maximum tone-frequency error was 0.17 Hz. HPSS source correlations were 1.000 and 0.975. Tempo was 120.19 BPM, with 100.0% onset recall and mean timing error 15.5 ms. 8 of 8 scientific checks passed.

![STFT, Mel and constant-Q views of the same synthetic recording](assets/spectral.png)

STFT, Mel and constant-Q views of the same synthetic recording.

![Mixture and estimated harmonic and percussive sources](assets/hpss.png)

Mixture and estimated harmonic and percussive sources.

![Detected onsets and estimated beats against the 120 BPM click grid](assets/rhythm.png)

Detected onsets and estimated beats against the 120 BPM click grid.
