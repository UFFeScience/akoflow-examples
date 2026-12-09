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

backend = origin("Dockerfile", ["study.py", "shape_v.dat", "shape_f.dat", "GRAVDYN-LICENSE"])


def step(name, depends, outputs):
    return {"name": name, "runtime": "community-docker-balanced-local",
            "cpuLimit": "1", "memoryLimit": "838860800",
            "command": {"entrypoint": "python", "arguments": ["/app/study.py", name],
                        "executable": {"source": {"type": "build", "origin": backend},
                                       "delivery": {"strategy": "build-and-transfer", "targetFormat": "oci"}}},
            "dependsOn": depends,
            "metadata": {"expectedOutputs": ["outputs/" + f for f in outputs]}}


activities = [
    step("prepare", [], ["mesh.npz", "mesh.json", "shape_projection.png", "shape_verification.log"]),
    step("canonical", ["prepare"], ["field.csv"]),
    step("sweep", ["prepare"], ["sweep.csv"]),
    step("control", [], ["sphere.csv"]),
    step("report", ["prepare", "canonical", "sweep", "control"], ["validation.json"]),
    step("render", ["prepare", "canonical", "sweep", "control"], ["mesh.png", "radial.png", "layered-sphere.png"]),
]
body = {"name": "community-gravdyn1142-v3",
        "spec": {"namespace": "community-explorer", "activities": activities}}
print(json.dumps(body, indent=2))
