# Pastas — Seppe well-field monitoring network (TFN models vs TimML)

Reproduction of Example 2 of Collenteur et al. (2019), *Estimation of Groundwater Abstraction Effects on Heads Using Time Series Models* (Groundwater, doi:10.1111/gwat.12925), with Pastas 2.0.1 and TimML 6.9.0. 44 piezometers around the Seppe well field (Brabant Water) are calibrated with Pastas transfer-function-noise models (recharge + Hantush pumping response); the estimated steady-state drawdowns are compared with a two-layer TimML analytical model.

Data: `pastas/pastas` tag v2.0.1 (MIT), `doc/examples/groundwater_paper/Ex2_monitoring_network` (heads KNMI/DINO, pumping Brabant Water). 51 files are verified by SHA-256 at image build; activities run offline.

Workflow: `stage-inputs` -> 4x `calibrate-shard-k` (11 wells each) -> `compare` -> `gallery`.

Run: `./run.sh` (4 slots) or `plan-1slot.yaml`. Evidence of the runs is in `evidence/reference/`.
