# Distortions in the cosmic microwave background after a heating burst

This workflow compares the full spectroxide Boltzmann solver with an analytic Green's function approximation. The numerical solver accounts for Compton scattering, double Compton emission, bremsstrahlung and cosmic expansion. The approximation is faster and describes the spectrum using fitted visibility functions and standard distortion shapes. These are synthetic energy-injection cases, not observations.

![Blackbody reference and the energy injections used in the experiment](assets/inputs.png)

## Workflow

Prepare records the compiled solver revision and the synthetic injection design. Three independent activities then run the two-method comparison at redshift 300,000, sweep six injection redshifts between 5,000 and 3,000,000, and evaluate a zero-injected-energy PDE control. The energy fraction for the nonzero runs is 10⁻⁵. The spectral comparison uses an integrated relative L₂ error in photon occupation number over dimensionless frequency 0.1–20. The plots show x³ times the occupation-number distortion to make changes around the blackbody peak easier to see.

The PDE control retains the cosmological evolution. No externally injected energy does not necessarily imply zero physical signal because adiabatic cooling of the baryons can still create a small distortion. The raw full-grid maximum and the restricted-window maximum are both reported.

![Full PDE and Green approximation spectra and their difference](assets/spectra.png)

![Fitted μ and y amplitudes as a function of injection redshift](assets/visibility.png)

## Authors and references

- Ethan Baker, Hongwan Liu, and Siddharth Mishra-Sharma (2026), “spectroxide: A code package for computing cosmic microwave background spectral distortions,” *SciPost Physics Codebases*, 90. [Article and DOI](https://doi.org/10.21468/SciPostPhysCodeb.90)
- This workflow builds the unmodified MIT-licensed Rust solver and uses the Python implementation from the [pinned spectroxide source revision](https://github.com/bakerem/spectroxide/tree/99b611719767cf1ac62853148cfb8be0022c449e).
- Jens Chluba (2013), “Green's function of the cosmological thermalization problem,” *MNRAS*, 434, 352–357. [Method paper](https://doi.org/10.1093/mnras/stt1025)

## Measured results

All six AkôFlow activities completed. 4 of 5 scientific checks passed. The benchmark PDE–Green occupation-number discrepancy was 4.33%. The PDE μ amplitude peaked at redshift 100,000. The zero-injection maximum |Δn| was 3.25 on the full grid and 8.16e-08 in the comparison window. Checks not met include blackbody full floor.

[Validation](results/validation.json) · [Baseline spectra](results/baseline.csv) · [Redshift sweep](results/sweep.csv) · [Zero-injection control](results/null.json)
