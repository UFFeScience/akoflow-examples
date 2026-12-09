# Extended likelihood and resonance fitting with iminuit

This workflow fits a synthetic Gaussian resonance over an exponential
background. It tests how binning, the objective function, and combining
two independent detector channels affect the mass estimate and uncertainty.

1. Generate fixed-seed mass samples in a 70–120 GeV interval, including
   two channels with different resolutions.
2. Run three independent analyses. Fit the unbinned extended likelihood
   with HESSE and MINOS and draw two-parameter confidence contours.
   Compare integrated binned likelihood and weighted least squares at
   three bin counts. Profile the mass in two individual fits and a joint
   fit with independent channel nuisances and one shared mass.
3. Check convergence, covariance and parameter recovery, then render
   the spectrum and pulls, the contours and the likelihood profiles.

Signal and background densities are normalized over the fit range.
The one-parameter profile plots use a −2Δ log-likelihood scale. The
confidence percentages on the two-parameter contours apply jointly,
not to the individual coordinates. The toy samples do not contain real
detector data or systematic uncertainties.

## Authors and references

Hans Dembinski, Piti Ongmongkolkul, Christoph Deil, Henry Schreiner,
Matthew Feickert, and the other iminuit contributors (2025),
[scikit-hep/iminuit](https://doi.org/10.5281/zenodo.17565861), Zenodo.
The workflow uses [iminuit 2.33.0](https://pypi.org/project/iminuit/2.33.0/)
and its underlying Minuit2 library. See also Fred James and Matthias Roos
(1975), [Minuit: A system for function minimization and analysis of the parameter errors and correlations](https://doi.org/10.1016/0010-4655(75)90039-9),
*Computer Physics Communications*, 10(6), 343–367.
The Python wrapper is MIT-licensed and bundled Minuit2 is LGPL-2.1-or-later.
Preserve their respective notices when redistributing them. All data are
generated locally with seed 42.

## Run

Import v1 from the Hub and use the installed CPU Docker profile
`community-docker-4slots`. The three fit analyses can run in parallel.
The evidence is from one execution, with no slot-equivalence replay.

## Measured results

The unbinned fit returned mass 91.126 GeV and signal yield 759.1. The 100-bin fit differed by 0.0053 GeV. The joint mass uncertainty was 0.110 GeV. 9 of 9 scientific checks passed.

![Synthetic resonance fit and normalized residuals](assets/spectrum.png)

Synthetic resonance fit and normalized residuals.

![Joint profile-likelihood confidence contours for mass and yield](assets/contours.png)

Joint profile-likelihood confidence contours for mass and yield.

![Shared mass profile in individual and simultaneous fits](assets/profile.png)

Shared mass profile in individual and simultaneous fits.
