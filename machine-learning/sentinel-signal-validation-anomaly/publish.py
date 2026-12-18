#!/usr/bin/env python3
"""Publish the completed reference run to the Community Explorer project (idempotent)."""
import json, os, urllib.error, urllib.request
from pathlib import Path

root = Path(__file__).resolve().parent
api = os.environ.get("AKOFLOW_API_URL", "http://127.0.0.1:8080/akoflow-api").rstrip("/")
token = os.environ["AKOFLOW_API_TOKEN"]
commit = os.environ["EXAMPLES_COMMIT"]
project_id = "44e9e6b5-454b-43b9-bf73-240be5e31aab"
slug = "community-explorer-issue-1408-sentinel-signal-validation-anomaly"
run_id = "community-sentinel-one-slot-r1"
activities = 7
receipt_path = root / "evidence/hub-publication.json"
raw = f"https://raw.githubusercontent.com/UFFeScience/akoflow-examples/{commit}/machine-learning/sentinel-signal-validation-anomaly/"


def call(path, value=None, method=None):
    request = urllib.request.Request(f'{api}/{path.lstrip("/")}', data=None if value is None else json.dumps(value).encode(),
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                                     method=method or ("GET" if value is None else "POST"))
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"Hub API {error.code} {path}: {error.read().decode()}") from None


def readme_for(uri, url):
    text = (root / "README.md").read_text()
    tree = raw.replace("raw.githubusercontent.com", "github.com").replace(f"/{commit}/", f"/tree/{commit}/")
    for folder in ("assets/", "results/", "inputs-synthetic/", "evidence/", "source/"):
        text = text.replace(f"]({folder})", f"]({tree}{folder})")  # directory links
        text = text.replace(f"]({folder}", f"]({raw}{folder}")  # file links
    for name in ("run.sh", "plan-one-slot.yaml", "plan-two-slot.yaml"):
        text = text.replace(f"]({name})", f"]({raw}{name})")
    return text.replace("HUB_URI", uri).replace("HUB_URL", url)


import sys
if receipt_path.exists() and json.loads(receipt_path.read_text()).get("runId") == run_id:
    if "--readme-only" in sys.argv:
        saved = json.loads(receipt_path.read_text())
        call(f"hub/publications/{saved['publicationId']}/", {"readme": readme_for(saved["uri"].rsplit("/", 2)[0] + "/versions/" + str(saved["version"]), saved["url"] + "?version=" + str(saved["version"])), "visibility": "public", "acknowledgePublic": True}, method="PATCH")
        print("Hub README updated")
        raise SystemExit(0)
    print(receipt_path.read_text())
    raise SystemExit(0)
status = call("hub/status/")
identity = status.get("identity") or {}
if not status.get("connected") or identity.get("projectId") != project_id or identity.get("destinationName") != "Community Explorer" or identity.get("owner") != "akoflow":
    raise SystemExit("Connected Hub account or destination does not match akoflow / Community Explorer")
run = call(f"execution-runs/{run_id}/")
if run["run"].get("status") != "completed" or len(run.get("activities", [])) != activities or any(a.get("status") != "completed" for a in run["activities"]):
    raise SystemExit("The run must have all activities completed before publication")


publications = call("hub/publications/")
publication = next((item for item in publications if item.get("slug") == slug), None)
url = f"{status['hubUrl'].rstrip('/')}/o/akoflow/{slug}"
if publication is None:
    publication = call("hub/publications/", {
        "title": "Sentinel: fail-fast signal validation and CPU anomaly detection for enterprise log telemetry (JOSS 2026)",
        "slug": slug,
        "description": "Runs Sentinel (Vergara Alvarez et al., JOSS 2026, Bancolombia; Apache-2.0) on CPU with synthetic enterprise-log data: a fail-fast signal-validation gate on signal-rich vs degraded data, rolling-window features, an IsolationForestDetector contamination sweep and a headless streaming chunk simulation plus the upstream tests, in four parallel branches. 8 of 11 checks pass; the benchmark F1 target is missed and predict_proba is found to be sign-inverted at v1.0.2. Community Explorer issue #1408.",
        "readme": "Publishing in progress.",
        "visibility": "public",
        "authorship": "José Manuel Vergara Álvarez, Nicolás Laverde Manotas, Juan Pablo Aguilar Calle, Jeisson Vicente Niño Castillo, Julián David Muñoz Pertuz, Daniel Monsalve Muñoz, Sebastián Osorio Agudelo (Bancolombia; Sentinel, scientific source, Apache-2.0); UFFeScience contributors (workflow implementation)",
    })
versions = call(f"hub/publications/{publication['id']}/versions/")
if versions:
    raise SystemExit(f"Publication already has versions: {json.dumps(versions)[:300]}")
uri = f"akoflow://hub/publications/{publication['id']}/versions/1"
call(f"hub/publications/{publication['id']}/", {"readme": readme_for(uri, url + "?version=1"), "visibility": "public", "acknowledgePublic": True}, method="PATCH")
preview = call("hub/publications/preview/", {
    "runId": run_id, "publicationId": publication["id"],
    "message": "Issue #1408 reference execution: all seven activities completed on one slot.",
    "content": {"files": True, "events": True, "metrics": True, "logs": True, "machineLabel": "Community Explorer CPU"},
})
(root / "evidence/hub-preview.json").write_text(json.dumps(preview, indent=2, sort_keys=True) + "\n")
review = preview["review"]
experiment = review.get("experiment", {})
if experiment.get("executionCount") != 1 or experiment.get("activityCount") != activities:
    raise SystemExit("Hub preview does not contain exactly one seven-activity execution")
if not review.get("results") or any(row.get("summary", {}).get("status") != "completed" for row in review["results"]):
    raise SystemExit("Hub preview includes an incomplete result")
receipt = call("hub/publications/confirm/", {"previewId": preview["id"], "acknowledgePublic": True})
receipt.update({"publicationId": publication["id"], "projectId": project_id, "persistentPublicationKey": slug, "runId": run_id,
                "hubOrigin": status["hubUrl"], "url": url, "uri": f"akoflow://hub/publications/{publication['id']}/versions/{receipt['version']}",
                "examplesCommit": commit})
receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
print(json.dumps({"receipt": receipt, "resultCount": len(review["results"])}, indent=2))
