# Dispatch, unit commitment and investment with oemof.solph

How do batteries, thermal-unit constraints, and carbon pricing change the least-cost operation or design of an energy system? This benchmark uses one synthetic week of hourly electricity and heat demand with solar and wind generation profiles.

![Synthetic electricity and heat demand and renewable availability over 168 hours](assets/inputs.png)

The first activity generates the inputs. Three independent analyses then solve an hourly linear dispatch with and without a battery, compare binary thermal-unit commitment with its continuous relaxation, and optimize new electricity and heat capacity under carbon prices of €30 and €150 per tonne. The last activities validate balances, feasibility and scenario differences and build the plots.

![Dispatch and battery state of charge above, thermal output and minimum load below](assets/dispatch.png)

![Installed power and storage capacity and operational CO₂ by carbon price](assets/investment.png)

The optimization uses single-threaded CPU HiGHS. The investment branch includes wind, solar, a heat pump, combined heat and power, and heat storage. Gas emissions are modeled at the fuel input. The model uses simplified costs for one week and is not a forecast or a real system planning model. The workflow uses one execution profile.

## Authors and references

Uwe Krien, Patrik Schönfeldt, Jann Launer, Simon Hilpert, Cord Kaldemeyer, and Guido Pleßmann (2020), *oemof.solph—A model generator for linear and mixed-integer linear optimisation of energy systems*, **Software Impacts** 6, 100028, [DOI 10.1016/j.simpa.2020.100028](https://doi.org/10.1016/j.simpa.2020.100028). The benchmark uses the MIT-licensed [oemof.solph v0.6.7 release](https://github.com/oemof/oemof-solph/tree/v0.6.7), [Pyomo](https://www.pyomo.org/) and the [HiGHS solver](https://highs.dev/).

The input profiles and figures are original synthetic benchmark artifacts, not upstream data. They may be reused under CC BY 4.0 with attribution to the AkôFlow Community Explorer.

## Reproduce

Run `python3 scripts/create_workflow.py > workflow.json` and import the definition with a local Docker runtime. The build pins the solver and modeling packages. The activities need no runtime network access.

## Measured results

7 of 7 scientific checks passed. The battery changed weekly dispatch cost from €50672.39 to €45020.84. The integer model cost €765.49 more than its relaxation. Modeled emissions changed from 195.96 t to 41.15 t under the higher carbon price.

## Execution measurements

[Per-activity metrics](results/activity-metrics.csv) · [CPU and memory time series](results/cpu-memory-series.csv)

The Docker daemon captured the samples listed for each activity. A CPU-time estimate of zero for a single-sample activity does not imply zero CPU use. Memory is the observed peak, not necessarily the true peak.

| Activity | Runtime (s) | Observed memory (MiB) | Samples |
|---|---:|---:|---:|
| commitment | 11.47 | 34.4 | 1 |
| dispatch | 11.03 | 38.1 | 1 |
| investment | 10.95 | 32.5 | 1 |
| render | 5.97 | 40.0 | 1 |
| report | 4.63 | 31.7 | 1 |
| stage | 11.09 | 19.4 | 1 |
