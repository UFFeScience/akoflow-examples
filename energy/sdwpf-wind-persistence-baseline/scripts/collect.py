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
W = "community-sdwpf-wind-persistence-v1"
RUNS = {"one-slot": "community-sdwpf-one-slot-r1", "two-slot": "community-sdwpf-two-slot-r1"}
ACTS = [a for a in ['stage', 'forecast-constant', 'forecast-daily', 'fixtures', 'score', 'aggregate', 'render']]
PNGS = ["baseline-scores.png", "lead-time-profile.png", "turbine1-power-curve-masks.png", "example-forecast-turbine1-day230.png"]
FILES = {"render": PNGS + ["results-bundle.tar.gz"]}


def get(path):
    req = urllib.request.Request(f"{api}/{path}", headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=120) as response:
        return json.load(response)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fetch(run_id, activity, name, dest):
    src = f"{container}:/akoflow/workspace/runs/{run_id}/{W}-{activity}/outputs/{name}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["docker", "cp", src, str(dest)], check=True, capture_output=True)


tmp = root / ".collect"
shutil.rmtree(tmp, ignore_errors=True)
for profile, run_id in RUNS.items():
    for act, names in FILES.items():
        for name in names:
            fetch(run_id, act, name, tmp / profile / name)
import tarfile
for d in ("results", "outputs", "assets", "evidence", "inputs"):
    (root / d).mkdir(exist_ok=True)
for profile in RUNS:
    with tarfile.open(tmp / profile / "results-bundle.tar.gz") as bundle:
        bundle.extractall(tmp / profile / "bundle")
for name in PNGS:
    shutil.copy(tmp / "one-slot" / name, root / "outputs" / name)
    shutil.copy(tmp / "one-slot" / name, root / "assets" / name)
shutil.copy(tmp / "one-slot" / "results-bundle.tar.gz", root / "outputs" / "results-bundle.tar.gz")
for path in sorted((tmp / "one-slot" / "bundle").iterdir()):
    if path.suffix == ".npy":
        continue  # arrays stay in outputs/results-bundle.tar.gz
    folder = root / ("inputs" if path.name in ("source.json", "origin-manifest.csv", "valid-targets-by-turbine-origin.csv") else "results")
    folder.mkdir(exist_ok=True)
    shutil.copy(path, folder / path.name)

# Determinism across the two independent daemon runs .
with open(root / "results/determinism.csv", "w", newline="") as handle:
    writer = csv.writer(handle, lineterminator="\n")
    writer.writerow(["file", "sha256_one_slot", "sha256_two_slot", "identical"])
    for name in sorted(p.name for p in (tmp / "one-slot" / "bundle").iterdir()):
        a, b = sha(tmp / "one-slot" / "bundle" / name), sha(tmp / "two-slot" / "bundle" / name)
        writer.writerow([name, a, b, int(a == b)])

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
                             f"{m['cpuSeconds']:.3f}" if m else "not collected",
                             f"{m['averageCpuCores']:.3f}" if m else "not collected",
                             f"{m['peakMemoryBytes'] / 2**20:.1f}" if m and m["peakMemoryBytes"] else "not collected"])
        samples = get(f"execution-runs/{run_id}/activities/{a['activityId']}/metrics/?attempt=1")["items"]
        if not samples:
            series_rows.append([profile, name, "not collected", "not collected", "not collected"])
        for s in samples:
            series_rows.append([profile, name, f"{s['observedAt'] - t0:.3f}", f"{s['cpuSeconds']:.3f}", s["memoryBytes"] or "not collected"])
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
shutil.rmtree(tmp, ignore_errors=True)
