# Wavelet benchmarks for signals and images

How much structure can wavelets recover from a noisy transient, a changing tone, and a compressed image? This workflow tests those three cases with known synthetic references so that each result can be measured against its input.

![Synthetic transient, linear chirp and compression phantom](assets/inputs.png)

From left to right, the inputs are a 4,096-sample clean transient, a two-second chirp sampled at 512 Hz, and a 256 × 256 phantom with shapes and fine banding. The workflow generates all inputs with NumPy, including noise with seed `20261209`. None of these are observational data or third-party images.

## Authors and reference

Gregory R. Lee, Ralf Gommers, Filip Waselewski, Kai Wohlfahrt, and Aaron O’Leary (2019), “PyWavelets: A Python package for wavelet analysis,” *Journal of Open Source Software* 4(36), 1237. [Article and citation](https://doi.org/10.21105/joss.01237). This is an adaptation of the library methods, not a reproduction of an empirical dataset. The image pins [PyWavelets 1.10.0](https://pypi.org/project/PyWavelets/1.10.0/). The software’s MIT and BSD notices remain under the [upstream license](https://github.com/PyWavelets/pywt/blob/v1.10.0/LICENSE).

## Workflow

1. Generate the clean signal, fixed noise, chirp and phantom.
2. Run three branches in parallel. The discrete transform checks reconstruction and coefficient energy, then measures hard and soft denoising at 5, 10 and 20 dB. The continuous transform reports a scale-normalized complex Morlet ridge against the analytic frequency. The 2D transform retains the largest 2%, 5%, 10% and 25% of coefficients by magnitude and reports energy and reconstruction PSNR on a unit intensity scale.
3. Aggregate the numerical checks into JSON and CSV. Ridge validation excludes the first and last quarter second because wavelets near the edges see less signal support. The phantom benchmark measures coefficient retention, not the byte rate of an image codec.

Run `python3 scripts/create_workflow.py > workflow.json` to generate the portable definition. Import it into AkôFlow, select the Docker runtime and execute the five activities. The pinned Python 3.12 base and image recipe are included. Dependencies are installed at build time. Activities use no external data at runtime.

## Measured results

Run `wavelets-four-slot-v2` completed all five activities. These are the results from that run.

![Denoising example and soft-threshold gain by wavelet and input SNR](assets/dwt.png)

The left panel compares a noisy 5 dB input with the known clean signal and the db4 reconstruction. The right panel shows the soft-threshold gain by wavelet. The dotted line marks the proposed 3 dB gain target at 5 and 10 dB input.

| Wavelet | Reconstruction max error | Parseval relative error | Soft gain at 5 dB | Soft gain at 10 dB |
| --- | ---: | ---: | ---: | ---: |
| db4 | 2.66e-15 | 2.22e-16 | 13.64 dB | 12.31 dB |
| sym6 | 2.2e-12 | 1.87e-14 | 13.13 dB | 11.83 dB |
| coif3 | 3.55e-15 | 2.22e-16 | 13.28 dB | 12.02 dB |

![Morlet scalogram with detected and analytic chirp ridges](assets/cwt.png)

The cyan ridge follows the analytic frequency (white dashed line) with median absolute error **0.086 Hz** in the unshaded interior.

![Original phantom beside reconstructions at four coefficient fractions](assets/compression.png)

Retaining 10% of the coefficients preserved **99.99%** of coefficient energy. PSNR across the 2%, 5%, 10% and 25% reconstructions was 33.93, 40.80, 51.69, 93.17 dB.

Proposed numerical checks met: parseval, denoising, ridge, compaction, psnr_monotonic. Checks not met: reconstruction. No second execution profile was used. Resource measurements refer to this run.
