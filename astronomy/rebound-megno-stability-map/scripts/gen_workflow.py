#!/usr/bin/env python3
"""Generate workflow.yaml.in and 1-slot/2-slot plans."""
from pathlib import Path
root = Path(__file__).resolve().parents[1]
W = "community-rebound-megno-stability-map-v1"; NT = 8
acts = [("prepare", ["prepare"], [])]
acts += [(f"tile-{t}", ["tile", str(t)], ["prepare"]) for t in range(NT)]
acts += [("assemble", ["assemble"], [f"tile-{t}" for t in range(NT)])]
acts += [("validate", ["validate"], ["assemble"] + [f"tile-{t}" for t in range(NT)])]
L = [f"name: {W}", "spec:", "  namespace: community-explorer", "  activities:"]
for n, args, deps in acts:
    L += [f"    - name: {n}", "      runtime: community-docker-balanced-local", '      cpuLimit: "1"', "      memoryLimit: 960Mi"]
    if deps: L.append("      dependsOn: [" + ", ".join(deps) + "]")
    L += ["      command:", "        executable:", "          source: {type: build, artifactBuildRef: RECIPE_BUILD_ID}",
          "          delivery: {strategy: auto, targetFormat: oci}", "        entrypoint: python",
          "        arguments: [" + ", ".join(['"/app/study.py"'] + [f'"{a}"' for a in args]) + "]"]
L.append("  dataDependencies: []")
(root / "workflow.yaml.in").write_text("\n".join(L) + "\n")
for prof, slots in (("one-slot", 1), ("two-slot", 2)):
    pid = f"community-rmegno-{prof}-v1"; free = [0]*slots; fin = {}; order = [0]*slots; rows = []
    for n, a, deps in acts:
        ready = max([fin[d] for d in deps] + [0]); s = min(range(slots), key=lambda x: max(free[x], ready))
        st = max(free[s], ready); fin[n] = st + 1; free[s] = fin[n]
        rows.append(f"    - {{id: {pid}-{len(rows):03d}, activityId: {W}-{n}, resourceId: community-docker-balanced-slot-{s}, orderOnResource: {order[s]}, priority: {len(rows)}, metadata: {{runtimeId: community-docker-balanced-local}}}}")
        order[s] += 1
    (root / f"plan-{prof}.yaml").write_text("\n".join(["plan:", f"  id: {pid}", f"  workflowVersionId: {W}-v1",
        "  executionScopeId: community-docker-balanced-scope", "  networkTopologyId: community-docker-balanced-topology",
        "  source: imported", "  algorithm: manual", '  algorithmVersion: "1"', "  objective: custom",
        "  predicted: {makespanSeconds: 1200, cost: 0, feasible: true}", "  assignments:"] + rows) + "\n")
print(len(acts), "activities")
