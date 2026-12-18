#!/usr/bin/env python3
"""Collect outputs, measurements and evidence from the two completed daemon runs."""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[1]
api = os.environ.get("AKOFLOW_API_URL", "http://127.0.0.1:8080/akoflow-api").rstrip("/")
token = os.environ["AKOFLOW_API_TOKEN"]
container = os.environ.get("AKOFLOW_SERVER_CONTAINER", "akoflow-akoflow-server-1")
W = "community-sklearn-migrator-cross-version-v1"
RUNS = {"one-slot": "community-sklmig-one-slot-r1"}
OUT = ["results-bundle.tar.gz"]


def get(path):
    req = urllib.request.Request(f"{api}/{path}", headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=120) as response:
        return json.load(response)


for d in ("results", "outputs", "assets", "evidence"):
    (root / d).mkdir(exist_ok=True)
import tarfile
src = f"{container}:/akoflow/workspace/runs/{RUNS['one-slot']}/{W}-generate-gallery/outputs/results-bundle.tar.gz"
subprocess.run(["docker", "cp", src, str(root / "outputs/results-bundle.tar.gz")], check=True, capture_output=True)
with tarfile.open(root / "outputs/results-bundle.tar.gz") as t:
    t.extractall(root, filter="data")
for p in sorted((root / "results").glob("*.png")):
    shutil.move(p, root / "outputs" / p.name); shutil.copy(root / "outputs" / p.name, root / "assets" / p.name)

metrics_rows, series_rows, timeline_rows = [], [], []
for profile, run_id in RUNS.items():
    detail = get(f"execution-runs/{run_id}/")
    run = detail["run"]
    (root / f"evidence/{profile}-run.json").write_text(json.dumps({"run": run, "activities": [
        {k: a.get(k) for k in ("activityId", "status", "allocatedResourceId", "startedAt", "finishedAt", "attempt")}
        for a in detail["activities"]]}, indent=2, sort_keys=True) + "\n")
    summaries = {m["activityId"]: m for m in get(f"execution-runs/{run_id}/activity-metrics/")["items"]}
    t0 = min(a["startedAt"] for a in detail["activities"] if a.get("startedAt"))
    for a in sorted(detail["activities"], key=lambda x: x.get("startedAt") or 0):
        name = a["activityId"].removeprefix(W + "-")
        m = summaries.get(a["activityId"])
        timeline_rows.append([profile, name, a["allocatedResourceId"].rsplit("-", 1)[-1],
                              f"{a['startedAt'] - t0:.3f}", f"{a['finishedAt'] - t0:.3f}", f"{a['finishedAt'] - a['startedAt']:.3f}"])
        metrics_rows.append([profile, run_id, name, a["status"], a["allocatedResourceId"].rsplit("-", 1)[-1],
                             f"{a['finishedAt'] - a['startedAt']:.3f}",
                             m["samples"] if m else "not collected",
                             f"{m['cpuSeconds']:.3f}" if m and m["samples"] > 1 else "not collected",
                             f"{m['averageCpuCores']:.3f}" if m and m["samples"] > 1 else "not collected",
                             f"{m['peakMemoryBytes'] / 2**20:.1f}" if m and m["peakMemoryBytes"] else "not collected"])
        samples = get(f"execution-runs/{run_id}/activities/{a['activityId']}/metrics/?attempt=1")["items"]
        if not samples:
            series_rows.append([profile, name, "not collected", "not collected", "not collected"])
        for s in samples:
            series_rows.append([profile, name, f"{s['observedAt'] - t0:.3f}", f"{s['cpuSeconds']:.3f}" if len(samples) > 1 else "not collected", s["memoryBytes"] or "not collected"])
    run_row = (profile, run["makespanSeconds"], run["completedActivityCount"], run["activityCount"])
    print("run", *run_row)
with open(root / "results/activity-metrics.csv", "w", newline="") as handle:
    w = csv.writer(handle, lineterminator="\n")
    w.writerow(["profile", "run_id", "activity", "status", "slot", "runtime_s", "samples", "cpu_seconds_estimate", "average_cpu_cores", "observed_peak_memory_mib"])
    w.writerows(metrics_rows)
with open(root / "results/cpu-memory-series.csv", "w", newline="") as handle:
    w = csv.writer(handle, lineterminator="\n")
    w.writerow(["profile", "activity", "seconds_since_run_start", "cumulative_cpu_seconds_estimate", "memory_bytes"])
    w.writerows(series_rows)
with open(root / "results/activity-timeline.csv", "w", newline="") as handle:
    w = csv.writer(handle, lineterminator="\n")
    w.writerow(["profile", "activity", "slot", "start_s", "finish_s", "duration_s"])
    w.writerows(timeline_rows)
