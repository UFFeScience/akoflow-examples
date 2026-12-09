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

backend = origin("Dockerfile", ["study.R","model.cpp","LICENSE-AgePopDenom.md"])


def step(name, depends, outputs):
    return {"name": name, "runtime": "community-docker-balanced-local",
            "cpuLimit": "1", "memoryLimit": "671088640",
            "command": {"entrypoint": "Rscript", "arguments": ["/app/study.R", name],
                        "executable": {"source": {"type": "build", "origin": backend},
                                       "delivery": {"strategy": "build-and-transfer", "targetFormat": "oci"}}},
            "dependsOn": depends,
            "metadata": {"expectedOutputs": ["outputs/" + f for f in outputs]}}


activities=[
    step("prepare",[],["survey.rds","synthetic-grid.csv"]),
    step("baseline",["prepare"],["baseline.rds","age-proportions.csv"]),
    step("sparse",["prepare"],["sparse.rds"]),
    step("dense",["prepare"],["dense.rds"]),
    step("null",["prepare"],["null.rds"]),
    step("report",["baseline","sparse","dense","null"],["metrics.csv","density-sweep.csv","validation.csv"]),
    step("render",["prepare","baseline","sparse","dense","null"],["synthetic-inputs.png","age-proportion-maps.png","density-sweep-rmse.png","age-structure.png"]),
]
body={"name":"community-age1168-v2","spec":{"namespace":"community-explorer","activities":activities}}
print(json.dumps(body,indent=2))
