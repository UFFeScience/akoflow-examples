from pathlib import Path
import base64
import gzip
import hashlib
import io
import json
import tarfile

src = Path(__file__).resolve().parents[1] / "source"

def origin(recipe, entries):
    buf = io.BytesIO()
    def metadata(item):
        item.uid = item.gid = item.mtime = 0
        item.uname = item.gname = ""
        item.mode = 0o644
        return item
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name in sorted([recipe, *entries]):
            tar.add(src / name, arcname=name, filter=metadata)
    archive = gzip.compress(buf.getvalue(), mtime=0)
    def digest(data):
        return "sha256:" + hashlib.sha256(data).hexdigest()
    return {"platform":"linux/amd64", "build":{
        "contextArchive":base64.b64encode(archive).decode(),"contextDigest":digest(archive),
        "recipePath":recipe,"recipeDigest":digest((src/recipe).read_bytes()),"arguments":{}}}

backend = origin("Dockerfile", ["study.py"])


def step(name, depends, outputs):
    return {"name": name, "runtime": "community-docker-balanced-local",
            "cpuLimit": "1", "memoryLimit": "629145600",
            "command": {"entrypoint": "python", "arguments": ["/app/study.py", name],
                        "executable": {"source": {"type": "build", "origin": backend},
                                       "delivery": {"strategy": "build-and-transfer", "targetFormat": "oci"}}},
            "dependsOn": depends,
            "metadata": {"expectedOutputs": ["outputs/" + f for f in outputs]}}


activities = [
    step("prepare", [], ["hydrography.csv", "design.json"]),
    step("baseline", ["prepare"], ["baseline.csv"]),
    step("sweep", ["prepare"], ["sweep.csv"]),
    step("null", ["prepare"], ["null.csv"]),
    step("report", ["baseline", "sweep", "null"], ["validation.json"]),
    step("render", ["prepare", "baseline", "sweep", "null"], ["hydrography.png", "profiles.png", "inventory.png"]),
]
body = {"name": "community-trace1159-v2",
        "spec": {"namespace": "community-explorer", "activities": activities}}
print(json.dumps(body, indent=2))
