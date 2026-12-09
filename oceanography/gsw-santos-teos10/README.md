# TEOS-10 diagnostics for idealized Santos Basin profiles

This benchmark tests conversions between seawater properties, contrasts stratification in subtropical and polar water columns, and estimates a relative geostrophic velocity across a synthetic east–west section.

![Idealized hydrographic input profiles for the three stations](assets/inputs.png)

The nominal stations are Santos west (24°S, 42°W), Santos east (24°S, 41°W), and Southern Ocean (65°S, 40°W). Each has 201 pressure levels from 0 to 4,000 dbar. Temperature and Practical Salinity profiles are generated analytically and are not ship or float measurements. The Absolute Salinity calculation uses the bundled GSW salinity atlas.

## Authors and reference

Fabien Roquet, Gurvan Madec, Trevor J. McDougall, and Paul M. Barker (2015), “Accurate polynomial expressions for the density and specific volume of seawater using the TEOS-10 standard,” *Ocean Modelling* 90, 29–43. [DOI 10.1016/j.ocemod.2015.04.002](https://doi.org/10.1016/j.ocemod.2015.04.002). This is a method adaptation using [GSW-Python 3.6.23](https://pypi.org/project/gsw/3.6.23/) under its [upstream BSD-3-Clause license](https://github.com/TEOS-10/GSW-Python/blob/v3.6.23/LICENSE.txt). The calculations follow the [TEOS-10 framework](https://www.teos-10.org/).

## Workflow

1. Generate the three synthetic profiles and a station manifest.
2. Run three independent activities. Convert Practical Salinity to Absolute Salinity and in-situ temperature to Conservative Temperature, then evaluate round-trip errors. Calculate buoyancy frequency squared and Turner angle across the three profiles. Compute dynamic height and geostrophic velocity for the two Santos stations relative to 2,000 dbar.
3. Aggregate the results and record the proposed numerical checks.

The section runs west to east. Positive relative velocity is to the left of that oriented section, roughly northward. The estimate assumes geostrophic balance and is relative to the reference level, not an absolute or observed Brazil Current velocity. The expected shear-sign check is specific to the prescribed warm-west/cool-east contrast.

Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and import it with the Docker runtime. The five activities require no runtime network access.

## Measured results

Run `gsw-four-slot-v1` completed all five activities.

![Temperature–salinity curves with potential density anomaly contours](assets/thermo.png)

The maximum round-trip residuals were **7.11e-15** in Practical Salinity and **1.42e-14 °C** in temperature. Calculated sound speed ranged from **1448.85** to **1534.54 m/s** across the pressure grid.

![Buoyancy frequency squared and Turner angle by pressure](assets/stability.png)

The minimum N² was **9.1e-08 s⁻²**. Peak N² at Santos west was **24.03 times** the polar peak.

![Dynamic height and relative geostrophic speed across the Santos pair](assets/geostrophy.png)

At 2,000 dbar, the maximum absolute reference dynamic height was **0 m²/s²**. The surface velocity relative to that reference was **+0.385 m/s** with northward positive.

Proposed checks not met: none. No second scheduling profile was run.
