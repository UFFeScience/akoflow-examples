# Offline astronomical time and LEO passes with Skyfield

This workflow measures how terrestrial and barycentric time differ, how
low-Earth orbits move over the ellipsoid, and when a satellite crosses
an observatory's elevation threshold. It provides a fixed-snapshot
numerical benchmark, not a current pass schedule.

1. Record the three fixed orbital element sets and station coordinates.
2. Evaluate 365 days of UTC, TAI, TT and TDB offsets in 2025. Propagate
   ISS, Terra and NOAA 19 in independent 24-hour, minute-cadence
   activities. Predict 48-hour elevation crossings at Rio de Janeiro,
   Greenwich and Mauna Kea.
3. Compare node-crossing periods against the TLE mean motion, validate
   complete passes, and render the time offsets, ground tracks and
   elevation profiles.

Subpoints and altitudes use WGS84. The 10° passes are geometric, without
refraction, obstructions, sunlight, or weather. Peak elevation is not
necessarily the instant of minimum range. The workflow records whether
the range at culmination is lower than at both threshold crossings.
Satellite windows are anchored to each satellite's own element epoch.

## Author, references, and input provenance

Brandon Rhodes (2019), *Skyfield: High precision research-grade positions
for planets and Earth satellites generator*, Astrophysics Source Code
Library [ascl:1907.024](https://ascl.net/1907.024). This workflow uses
[Skyfield 1.55](https://pypi.org/project/skyfield/1.55/) under MIT and its
bundled time tables. Retain the upstream notices when redistributing it.
The fixed [CelesTrak GP snapshot](https://celestrak.org/NORAD/documentation/gp-data-formats.php)
was retrieved on 2026-12-09 for catalog IDs 25544, 25994 and 33591. The
embedded element epochs are in December 2026, not the 2025 time-scale
test year. The JSON alongside the source preserves each record and its
query URL. Neither a network connection nor a planetary ephemeris is
required during execution.

## Run

Import v1 from the Hub and use the installed CPU Docker profile
`community-docker-4slots`. The five scientific branches can be scheduled
up to four at a time. This is one execution without a slot-equivalence
replay.

## Measured results

The TDB–TT annual peak-to-peak variation was 3.272 ms. The maximum orbital period discrepancy was 0.062 min. The simulation found 72 complete passes, with 0 range-order exceptions. 9 of 9 scientific checks passed.

![Annual difference between barycentric and terrestrial time in 2025](assets/timescale.png)

Annual difference between barycentric and terrestrial time in 2025.

![Subpoint ground tracks and orbital altitude over 24 hours](assets/groundtracks.png)

Subpoint ground tracks and orbital altitude over 24 hours.

![Elevation profiles at Rio de Janeiro, Greenwich and Mauna Kea](assets/passes.png)

Elevation profiles at Rio de Janeiro, Greenwich and Mauna Kea.
