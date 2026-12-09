# Spectral colour conversion, adaptation and Delta E

This workflow follows three questions. How well do conversions preserve the tristimulus values of a surface? How do chromatic adaptation transforms differ between standard illuminants? How do three Delta E formulas respond to the same Lab perturbation?

![Synthetic reflectance spectra and approximate display swatches](assets/inputs.png)

The workflow creates 24 deterministic Gaussian or sigmoid reflectances sampled every 5 nm from 380 to 780 nm. Display swatches are clipped to sRGB for visualization only. The numeric conversion test keeps out-of-gamut values unbounded.

## Authors and reference

Thomas Mansencal, Michael Mauderer, Michael Parsons, Nick Shaw, Kevin Wheatley, Sean Cooper, Jean D. Vandenberg, Luke Canavan, and the other Colour contributors (2025), *Colour 0.4.7*. [Official software citation and full author list](https://doi.org/10.5281/zenodo.17837391). The workflow uses [Colour Science 0.4.7](https://pypi.org/project/colour-science/0.4.7/) and preserves its [upstream BSD-3-Clause license](https://github.com/colour-science/colour/blob/v0.4.7/LICENSE). The package supplies the CIE 1931 2° standard observer and CIE illuminant data. The reflectance surfaces and Lab perturbations are synthetic.

## Workflow

1. Generate and plot the 24 reflectance spectra.
2. Run three independent activities. Integrate under D65 and compare Lab and sRGB round trips. Compare Von Kries, Bradford and CAT02 transforms for D65 to A and back. Calculate CIE76, CIE94 and CIEDE2000 for neutral and chromatic Lab examples perturbed along a fixed direction.
3. Compare numerical checks and write a summary. The conversion branch estimates the D65 white point by integrating a perfect diffuser. The adaptation branch uses nominal CIE white chromaticities. The symmetry check applies only to CIE76 and CIEDE2000, not to the reference-dependent CIE94 formula. Monotonicity is checked along the chosen perturbation direction, not asserted in general.

Generate the portable definition with `python3 scripts/create_workflow.py > workflow.json` and import into AkôFlow with the Docker runtime. The five activities need no runtime network access.

## Measured results

Run `colour-four-slot-v1` completed all five activities.

![Chromaticity diagram with synthetic patches and the sRGB primary triangle](assets/conversion.png)

The integrated D65 perfect diffuser had **x = 0.312721** and **y = 0.329031**. Maximum XYZ residual was **2.78e-16** after the Lab round trip and **2.7e-05** after the unclipped sRGB round trip. **0** patches produced sRGB coordinates outside the display interval.

![Chromaticity shift vectors for three adaptation transforms](assets/adaptation.png)

Blue points are D65 coordinates and orange points are the predicted adapted coordinates under CIE A.

| Transform | Maximum XYZ round-trip error | Maximum chromaticity shift |
| --- | ---: | ---: |
| Von Kries | 3.33e-16 | 0.1821 |
| Bradford | 2.78e-16 | 0.1832 |
| CAT02 | 3.33e-16 | 0.1724 |

![Colour difference formulas across five perturbation radii](assets/difference.png)

The largest forward–reverse discrepancy for CIE94 was **2.3491** for the tested examples. It was not held to the symmetry criterion.

Proposed checks not met: none. No second scheduling profile was run.
