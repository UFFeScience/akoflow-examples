# Transmission lines, SOLT calibration and reflectometry with scikit-rf

This synthetic test bench asks whether a passive two-port behaves as expected, how much fixture error a short/open/load/thru (SOLT) calibration removes, and how accurately a step response locates a known mismatch.

![Synthetic DUT reflection on a Smith chart and insertion/return response](assets/network.png)

The curves show the reference device under test, a lossy 50 Ω line followed by a 75 Ω section between 50 Ω reference ports. The sweep contains 1,001 frequencies from 10 MHz to 10 GHz. There are no measured inputs or external datasets.

## Authors and reference

Alexander Arsenovic, Julien Hillairet, Jackson Anderson, Henrik Forsten, Vincent Ries, Michael Eller, Noah Sauber, Robert Weikle, William Barnhart, and Franz Forstmayr (2022), “scikit-rf: An Open Source Python Package for Microwave Network Creation, Analysis, and Calibration,” *IEEE Microwave Magazine* 23(1), 98–105. [DOI 10.1109/mmm.2021.3117139](https://doi.org/10.1109/mmm.2021.3117139). This is a method adaptation using [scikit-rf 2.3.0](https://pypi.org/project/scikit-rf/2.3.0/) under the [upstream BSD-3-Clause license](https://github.com/scikit-rf/scikit-rf/blob/v2.3.0/LICENSE.txt).

## Workflow

1. Synthesize the DUT, ideal and fixture-embedded calibration standards, and an isolated reflection reference. Write Touchstone files.
2. Run three independent activities. Check reciprocity and passivity of the reference DUT. Recover all four complex S-parameters with two-port SOLT. Use DC extrapolation and a band-limited step response to locate the known impedance discontinuity.
3. Report measured errors and checks, then render the frequency, calibration and time-domain figures.

For the TDR branch the 50 Ω line has a separate lossless reference with propagation speed 2 × 10⁸ m/s. The discontinuity at 0.4 m gives a 4 ns round trip and theoretical reflection +0.20. The semi-infinite 75 Ω termination excludes far-end echoes. This isolates the first step and is not a TDR result for the finite lossy DUT. The calibration uses idealized deterministic fixtures and standards, so its recovery error does not estimate real instrument uncertainty.

Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow using the Docker runtime. The six activities run offline once the image is built.

## Measured results

Run `rfbench-four-slot-v2` completed all six activities. The maximum S-matrix singular value was **0.998669**, maximum input-port power sum was **0.996921**, and reciprocity error was **1.24e-14**.

![DUT before and after SOLT with complex S-parameter error](assets/calibration.png)

The worst complex S-parameter error over the sweep was **1.94** before calibration and **4.24e-15** after. The error plot uses all four complex parameters even though the left panel shows only the transmission magnitude.

![Band-limited step response of the isolated impedance mismatch](assets/tdr.png)

The positive step appeared at **4.003 ns**, equivalent to **0.400 m** at the simulated wave speed. The measured plateau was **0.2000**, compared with theoretical **+0.20**.

Proposed numerical checks not met: none. No second scheduling profile was run.
