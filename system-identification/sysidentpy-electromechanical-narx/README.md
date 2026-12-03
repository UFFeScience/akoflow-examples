# SysIdentPy electromechanical generator: parallel NARX/NARMAX identification audit

Community Explorer issue [#804](https://github.com/UFFeScience/akoflow-community-explorer/issues/804).

Nine AkôFlow activities identify six nonlinear model families (MetaMSS, FROLS, Entropic Regression, NARX-ARD, NARX-RandomForest, NARX-KNN and NARX-DecisionTree) on a coupled DC motor-generator bench, compare free-run and one-step-ahead RRSE, and render figures and a free-run rollout GIF.

- Software: [SysIdentPy 0.9.1](https://github.com/wilsonrljr/sysidentpy/releases/tag/v0.9.1) (BSD-3-Clause).
- Data: [wilsonrljr/sysidentpy-data](https://github.com/wilsonrljr/sysidentpy-data) at commit `4085901293ba5ed5674bb2911ef4d1fa20f3438d` (MIT), downloaded and SHA-256 checked at image build.
- Run: `./run.sh` registers the environment, workflow and plans on an AkôFlow daemon (`AKOFLOW_API_URL`, `AKOFLOW_API_TOKEN`) and starts the 6-slot run. It needs `jq` and `curl`. The image is built from `docker/Dockerfile` by an AkôFlow portable recipe.
- Evidence of the reference run (figures, hashes, run records): `evidence/reference/`.
