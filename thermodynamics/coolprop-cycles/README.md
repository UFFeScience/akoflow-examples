# Saturation, Rankine and cooling cycles with CoolProp

This benchmark asks whether the same equations of state can recover temperature from independent properties, predict how boiler pressure and superheat affect a Rankine cycle, and keep calculated cooling performance below the reversible limit.

![Saturated liquid and vapor curves for water, R134a and carbon dioxide](assets/saturation.png)

The curves show liquid and vapor boundaries from the property models. No experimental datasets or external downloads are used. Each model uses the built-in pure-fluid parameters.

## Authors and reference

Ian H. Bell, Jorrit Wronski, Sylvain Quoilin, and Vincent Lemort (2014), “Pure and Pseudo-pure Fluid Thermophysical Property Evaluation and the Open-Source Thermophysical Property Library CoolProp,” *Industrial & Engineering Chemistry Research* 53(6), 2498–2508. [DOI 10.1021/ie4033999](https://doi.org/10.1021/ie4033999). This workflow adapts the property library for a numerical benchmark. It pins [CoolProp 8.1.0](https://pypi.org/project/CoolProp/8.1.0/) under the [upstream MIT license](https://github.com/CoolProp/CoolProp/blob/v8.1.0/LICENSE).

## Workflow

1. Freeze fluid choices, model efficiencies and parameter grids.
2. Run three independent activities. Saturation calculations compare pressure–enthalpy temperature inversion against the original state and the Clausius–Clapeyron prediction against a finite-difference slope. The Rankine branch compares ideal and nonideal power cycles for water and R245fa. The refrigeration branch compares R134a and subcritical CO₂ with a compressor isentropic efficiency of 0.80.
3. Report physical bounds, numerical checks and the water boiling reference at 101,325 Pa. Locations on the CO₂ grid at or above the critical temperature are recorded as outside the subcritical model, not extrapolated. The idealized cycles do not represent an installed system.

Run `python3 scripts/create_workflow.py > workflow.json` and import the result into AkôFlow using the Docker runtime. The five activities run without networking once the image is built.

## Measured results

Run `coolprop-four-slot-v1` completed all five activities. The normal boiling point of water was **373.12430 K**.

| Fluid | Maximum temperature round-trip error (K) | Maximum relative Clausius–Clapeyron slope error |
| --- | ---: | ---: |
| Water | 5.21e-07 | 5.94e-08 |
| R134a | 1.57e-07 | 1.35e-07 |
| CO2 | 1.79e-07 | 2.52e-08 |

![Nonideal Rankine efficiency over boiler pressure and superheat](assets/rankine.png)

The figure shows achievable efficiency under the model's component assumptions across the boiler-pressure grid. The maximum nonideal efficiency on this grid was **36.32%** for water and **14.84%** for R245fa. These maxima come from different pressure and temperature grids and are not a same-condition fluid comparison.

![Cooling COP curves for R134a and subcritical carbon dioxide](assets/refrigeration.png)

R134a COP ranged from **2.46** to **13.89**. Subcritical CO₂ ranged from **2.15** to **9.58**, with **18** above-critical grid points excluded. These ranges cover different condensing temperatures.

Proposed numerical checks not met: none. No second scheduling profile was run.
