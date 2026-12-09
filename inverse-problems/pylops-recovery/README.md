# Matrix-free signal and image recovery with PyLops

Recovering a signal from blurred, missing, or noisy measurements does not
require constructing the full system matrix. This workflow uses forward
operators and their adjoints to solve three inverse problems with known
synthetic ground truth.

1. Generate a sparse reflectivity trace blurred by a 25 Hz Ricker wavelet,
   a complex three-tone signal observed at 30% of its time indices, and a
   piecewise-constant phantom with Gaussian noise.
2. Run three independent branches. Test adjointness and compare two
   Tikhonov solvers for deconvolution. Recover Fourier coefficients from
   partial measurements with FISTA. Denoise the phantom with anisotropic
   total variation, using a forward gradient and Split Bregman.
3. Compare with ground truth, record which criteria passed, and render the
   input and reconstructed signals.

The recovery methods use fixed regularization parameters. The spectral test
has no added measurement noise; its challenge is missing samples. TV is
evaluated at the same intensity range before and after denoising. The
benchmarks are method demonstrations, not results on field seismic data.

## Authors and reference

Matteo Ravasi and Ivan Vasconcelos (2020),
[PyLops—A linear-operator Python library for scalable algebra and optimization](https://doi.org/10.1016/j.softx.2019.100361),
*SoftwareX*, 11, 100361. This example adapts the
[PyLops operator and solver API](https://pylops.readthedocs.io/en/latest/api/)
using [PyLops 2.9.0](https://pypi.org/project/pylops/2.9.0/) under LGPL-3.0.
Preserve upstream notices when redistributing the package. The inputs are
generated locally with seed 2026 and require no external dataset.

## Run

Import v1 from the Hub and select the installed CPU Docker environment
with `community-docker-4slots`. Three analyses can run in parallel with
one worker thread each. The measurements come from one execution,
without a separate slot-equivalence replay.

## Measured results

Tikhonov reduced reflectivity RMSE by 51.5% and achieved correlation 0.444. FISTA recovered bins [19, 71, 163] with 53.96 dB SNR. TV gained 3.52 dB PSNR and changed the true mean by 0.22%. 6 of 9 scientific checks passed. Checks outside target: deconvolution_correlation, tv_psnr, tv_rmse.

![Synthetic reflectivity, noisy blur and Tikhonov reconstruction](assets/deconvolution.png)

Synthetic reflectivity, noisy blur and Tikhonov reconstruction.

![Observed time samples and recovered Fourier peaks](assets/spectral.png)

Observed time samples and recovered Fourier peaks.

![Synthetic phantom, noisy input, TV reconstruction and absolute error](assets/tv.png)

Synthetic phantom, noisy input, TV reconstruction and absolute error.
