#!/usr/bin/env python3
"""Generate workflow.yaml.in and the 1-slot/2-slot plans from the kernel graph (NT=6)."""
import os, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "source")); os.chdir(root)
import types
for m in ("numpy", "scipy", "scipy.linalg"):
    sys.modules[m] = types.ModuleType(m)
sys.modules["numpy"].float64 = float; sys.modules["numpy"].finfo = lambda t: types.SimpleNamespace(eps=2.220446049250313e-16)
sys.modules["scipy.linalg"].blas = sys.modules["scipy.linalg"].lapack = None
sys.modules["scipy"].linalg = sys.modules["scipy.linalg"]
import study
W = "community-tiled-cholesky-kernel-graph-v2"
acts = [("generate", "generate", [], [])]
for nid, op, i, j, k, preds in study.nodes():
    acts.append((nid, "kernel", [op.lower(), str(i), str(j), str(k)], preds))
final = [n for n, op, i, j, k, p in study.nodes() if (op == "POTRF") or (op == "TRSM")]
acts.append(("gather", "gather", [], final + ["generate"]))
acts.append(("render", "render", [], ["gather", "generate"]))
lines = [f"name: {W}", "spec:", "  namespace: community-explorer", "  activities:"]
for name, cmd, args, deps in acts:
    lines += [f"    - name: {name}", "      runtime: community-docker-balanced-local", '      cpuLimit: "1"', "      memoryLimit: 960Mi"]
    if deps: lines.append("      dependsOn: [" + ", ".join(deps) + "]")
    lines += ["      command:", "        executable:", "          source: {type: build, artifactBuildRef: RECIPE_BUILD_ID}",
              "          delivery: {strategy: auto, targetFormat: oci}", "        entrypoint: python",
              "        arguments: [" + ", ".join(['"/app/study.py"', f'"{cmd}"'] + [f'"{a}"' for a in args]) + "]"]
lines.append("  dataDependencies: []")
(root / "workflow.yaml.in").write_text("\n".join(lines) + "\n")
# plans: list scheduling by level; 1 slot = serial in topological order, 2 slots = earliest-free slot
names = [a[0] for a in acts]
for prof, slots in (("one-slot", 1), ("two-slot", 2)):
    pid = f"community-tchol-{prof}-v2"
    free = [0] * slots; fin = {}; order = [0] * slots; rows = []
    for n in names:
        deps = [a[3] for a in acts if a[0] == n][0]
        ready = max([fin[d] for d in deps] + [0]); s = min(range(slots), key=lambda x: max(free[x], ready))
        st = max(free[s], ready); fin[n] = st + 1; free[s] = fin[n]
        rows.append(f"    - {{id: {pid}-{len(rows):03d}, activityId: {W}-{n}, resourceId: community-docker-balanced-slot-{s}, orderOnResource: {order[s]}, priority: {len(rows)}, metadata: {{runtimeId: community-docker-balanced-local}}}}")
        order[s] += 1
    (root / f"plan-{prof}.yaml").write_text("\n".join(["plan:", f"  id: {pid}", f"  workflowVersionId: {W}-v1",
        "  executionScopeId: community-docker-balanced-scope", "  networkTopologyId: community-docker-balanced-topology",
        "  source: imported", "  algorithm: manual", '  algorithmVersion: "1"', "  objective: custom",
        "  predicted: {makespanSeconds: 700, cost: 0, feasible: true}", "  assignments:"] + rows) + "\n")
print(len(acts), "activities")
