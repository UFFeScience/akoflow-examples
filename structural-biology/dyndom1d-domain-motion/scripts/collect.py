#!/usr/bin/env python3
"""Collect outputs, measurements and evidence from the completed 1-slot daemon run."""
import csv, json, os, shutil, subprocess, tarfile, urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[1]
api = os.environ.get("AKOFLOW_API_URL", "http://127.0.0.1:8080/akoflow-api").rstrip("/")
token = os.environ["AKOFLOW_API_TOKEN"]
container = os.environ.get("AKOFLOW_SERVER_CONTAINER", "akoflow-akoflow-server-1")
W = "community-dyndom1d-hinge-v2"
RUN = "community-dyndom1d-one-slot-v2"
PNGS = ["fig1_domain_hinge_projection.png", "fig2_angle_and_window_sweep.png", "fig3_null_control_summary.png"]


def get(path):
    req = urllib.request.Request(f"{api}/{path}", headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


tmp = root / ".collect"
shutil.rmtree(tmp, ignore_errors=True)
tmp.mkdir()
for name in PNGS + ["results-bundle.tar.gz", "validation_report.json"]:
    subprocess.run(["docker", "cp", f"{container}:/akoflow/workspace/runs/{RUN}/{W}-render/outputs/{name}", str(tmp / name)], check=True, capture_output=True)
for d in ("results", "outputs", "assets", "evidence", "inputs-synthetic"):
    (root / d).mkdir(exist_ok=True)
with tarfile.open(tmp / "results-bundle.tar.gz") as b:
    b.extractall(tmp / "bundle")
for n in PNGS:
    shutil.copy(tmp / n, root / "outputs" / n)
    shutil.copy(tmp / n, root / "assets" / n)
shutil.copy(tmp / "results-bundle.tar.gz", root / "outputs/results-bundle.tar.gz")
for p in sorted((tmp / "bundle").iterdir()):
    folder = "inputs-synthetic" if p.name in ("sequences.fasta", "clade-labels.csv") else "results"
    shutil.copy(p, root / folder / p.name)

mrows, srows, trows = [], [], []
detail = get(f"execution-runs/{RUN}/")
run = detail["run"]
(root / "evidence/one-slot-run.json").write_text(json.dumps({"run": run, "activities": [
    {k: a.get(k) for k in ("activityId", "status", "allocatedResourceId", "startedAt", "finishedAt", "attempt")} for a in detail["activities"]]}, indent=2, sort_keys=True) + "\n")
summ = {m["activityId"]: m for m in get(f"execution-runs/{RUN}/activity-metrics/")["items"]}
t0 = min(a["startedAt"] for a in detail["activities"] if a.get("startedAt"))
for a in sorted(detail["activities"], key=lambda x: x.get("startedAt") or 0):
    name = a["activityId"].removeprefix(W + "-")
    m = summ.get(a["activityId"])
    slot = a["allocatedResourceId"].rsplit("-", 1)[-1]
    d = a["finishedAt"] - a["startedAt"]
    trows.append(["one-slot", name, slot, f"{a['startedAt']-t0:.3f}", f"{a['finishedAt']-t0:.3f}", f"{d:.3f}"])
    mrows.append(["one-slot", RUN, name, a["status"], slot, f"{d:.3f}", m["samples"] if m else "not collected",
                  f"{m['cpuSeconds']:.3f}" if m else "not collected", f"{m['averageCpuCores']:.3f}" if m else "not collected",
                  f"{m['peakMemoryBytes']/2**20:.1f}" if m and m["peakMemoryBytes"] else "not collected"])
    samples = get(f"execution-runs/{RUN}/activities/{a['activityId']}/metrics/?attempt=1")["items"]
    if not samples:
        srows.append(["one-slot", name, "not collected", "not collected", "not collected"])
    for s in samples:
        srows.append(["one-slot", name, f"{s['observedAt']-t0:.3f}", f"{s['cpuSeconds']:.3f}", s["memoryBytes"] or "not collected"])
print("run", run["makespanSeconds"], run["completedActivityCount"], run["activityCount"])
for fn, h, rows in (("activity-metrics.csv", ["profile", "run_id", "activity", "status", "slot", "runtime_s", "samples", "cpu_seconds_estimate", "average_cpu_cores", "observed_peak_memory_mib"], mrows),
                    ("cpu-memory-series.csv", ["profile", "activity", "seconds_since_run_start", "cumulative_cpu_seconds_estimate", "memory_bytes"], srows),
                    ("activity-timeline.csv", ["profile", "activity", "slot", "start_s", "finish_s", "duration_s"], trows)):
    with open(root / "results" / fn, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(h); w.writerows(rows)
shutil.rmtree(tmp, ignore_errors=True)
