# Marine carbonate chemistry with PyCO2SYS

How much do modeled carbonate states change with the equilibrium constants, and can different input pairs recover the same state? This workflow compares four carbonic-acid constant formulations and illustrates how dissolved inorganic carbon and aragonite saturation respond to increasing CO₂ in a controlled synthetic calculation.

![Alkalinity and dissolved inorganic carbon input grid](assets/inputs.png)

Each displayed alkalinity–DIC pair spans five temperatures, three salinities and five pressures, for 1,875 total states. Silicate and phosphate are held fixed. This is a factorial sensitivity grid, not an observed ocean dataset. Combinations at the corners need not co-occur in nature.

## Authors and reference

Matthew P. Humphreys, Ernie R. Lewis, Jonathan D. Sharp, and Denis Pierrot (2022), “PyCO2SYS v1.8: marine carbonate system calculations in Python,” *Geoscientific Model Development* 15(1), 15–43. [DOI 10.5194/gmd-15-15-2022](https://doi.org/10.5194/gmd-15-15-2022). This is a method adaptation using [PyCO2SYS 1.8.3.4](https://pypi.org/project/PyCO2SYS/1.8.3.4/) under the [upstream GPL-3.0 license](https://github.com/mvdh7/PyCO2SYS/blob/v1.8.3.4/LICENSE). The synthetic grid has no third-party dataset.

## Workflow

1. Build the synthetic parameter grid and write its manifest.
2. Run three independent branches. Compare options 4, 10, 14 and 16 for the carbonic constants. Solve three alternate input pairs against the alkalinity–DIC reference using option 10 and total-scale pH. Propagate specified independent standard uncertainties in alkalinity, DIC and pK₁/pK₂ through the library uncertainty interface, then evaluate a 50-point fixed-alkalinity transect from 280 to 800 µatm of pCO₂.
3. Summarize the measured differences and check the proposed numerical bounds and monotonicity.

Option 10 is a computational reference, not ground truth. The ranges intentionally test the formulas across a broad grid, including some conditions outside empirical calibration ranges. The transect fixes temperature at 20 °C, salinity at 35, pressure at zero and alkalinity at 2,350 µmol/kg. It is not an ocean forecast.

Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow using the Docker runtime. The five activities run offline once the image is built.

## Measured results

Run `pyco2sys-four-slot-v1` completed all five activities.

![pH and aragonite saturation differences relative to option 10](assets/constants.png)

The distributions compare differences state by state against Lueker option 10, not against observed pH.

| Carbonic option | Total pH range | Maximum absolute pH difference vs. option 10 |
| --- | ---: | ---: |
| 4 | 6.833–8.741 | 0.0020 |
| 10 | 6.833–8.739 | 0.0000 |
| 14 | 6.834–8.733 | 0.0106 |
| 16 | 6.842–8.766 | 0.0378 |

| Re-solved input pair | Maximum absolute pH residual | Maximum absolute pCO₂ residual (µatm) |
| --- | ---: | ---: |
| TA,pH | 0 | 2.73e-12 |
| DIC,pCO2 | 0 | 9.09e-13 |
| pH,pCO2 | 0 | 9.09e-13 |

![pH and aragonite saturation along the transect and propagated pH uncertainty](assets/uncertainty.png)

Total pH changed from **8.180** to **7.794**, and aragonite saturation from **3.720** to **1.794**. The Revelle factor changed from **9.116** to **13.924**. Combined standard uncertainty in pH ranged from **0.0092** to **0.0122** under the specified inputs.

Proposed checks not met: pH_range. No second scheduling profile was run.
