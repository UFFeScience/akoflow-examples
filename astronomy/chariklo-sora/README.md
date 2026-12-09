# Chariklo's silhouette from a stellar occultation

On 22 June 2017, Chariklo passed in front of a distant star. The timing of the star's disappearance and return at each telescope gives a chord across Chariklo's silhouette. This workflow projects those observations into a common sky plane and estimates a projected ellipse. Five Namibian stations contributed six observation tracks, including two telescopes at Windhoek and a non-detection at Hakos.

![Locations of the five observing sites in Namibia](assets/sites.png)

## Authors, references, and licenses

Altair R. Gomes-Júnior, Bruno E. Morgado, Gustavo Benedetti-Rossi, Rodrigo C. Boufleur, Flavia L. Rommel, Martin V. Banda-Huarca, Yücel Kılıç, Felipe Braga-Ribas, and Bruno Sicardy, “SORA: Stellar Occultation Reduction and Analysis,” *Monthly Notices of the Royal Astronomical Society* 511(1) (2022), 1167–1181. The Rio Group developed SORA. [DOI: 10.1093/mnras/stac032](https://doi.org/10.1093/mnras/stac032)

The observation times, timing offsets, and SPICE kernels come from the [SORA tutorial at the pinned revision](https://github.com/riogroup/SORA/tree/838fa41d9e4f2832a8da0c1b5034adfa229eee62/docs/guidelines). The software is distributed under the [MIT license](https://github.com/riogroup/SORA/blob/v0.3.3/LICENSE). The tutorial explicitly increases timing uncertainties for illustration. The fit is a demonstration of limb estimation using those inputs.

## Activities

1. Project both contacts of every positive chord using SORA and the Chariklo and planetary SPICE kernels. Sample the Hakos observation interval to locate its trajectory.
2. Run four independent bounded least-squares batches from different deterministic starts. The loss weights contact residuals by the projected timing uncertainties and adds a penalty if the fitted limb crosses the sampled non-detection track.
3. Select the lowest-loss solution, write its apparent shape and sky-plane offset, and render the measured chords and estimated limb.

The four fits can run concurrently after projection. This implementation uses a multistart point estimate with a soft penalty. Confidence envelopes and astrometric covariance are outside this implementation.

To generate the portable import definition, run `python3 scripts/create_workflow.py > workflow.json`. Import it into AkôFlow with a local Docker runtime named `community-docker-local`. Four available slots allow all fit shards to run together. Each activity is limited to one CPU and 512 MiB.

## Measured result

Run `chariklo-four-slot-v2` completed all six activities and recorded seven outputs. The four fit shards converged from 48 starts. The daemon timestamps show a peak of 3 overlapping fit activities. The apparent semi-major axis was 138.01 km, the flattening was 0.082, and the major-axis position angle was 34.96° east of north. The fitted center was 15.03 km west and 1.20 km south of the reference.

![Observed occultation chords and estimated limb of Chariklo](assets/chariklo-limb.png)

The colored segments join the observed contacts. The dashed line is the sampled Hakos non-detection track.
