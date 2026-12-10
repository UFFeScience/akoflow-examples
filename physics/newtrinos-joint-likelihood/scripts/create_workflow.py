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

backend = origin("Dockerfile", ["study.jl"])


def step(name, depends, outputs):
    return {"name": name, "runtime": "community-docker-balanced-local",
            "cpuLimit": "1", "memoryLimit": "1006632960",
            "command": {"entrypoint": "julia", "arguments": ["--startup-file=no", "--pkgimages=no", "-O0", "/app/study.jl", name],
                        "executable": {"source": {"type": "build", "origin": backend},
                                       "delivery": {"strategy": "build-and-transfer", "targetFormat": "oci"}}},
            "dependsOn": depends,
            "metadata": {"expectedOutputs": ["outputs/" + f for f in outputs]}}


activities=[
    step("prepare",[],["scan-grid.csv"]),
    step("icecube",["prepare"],["icecube-scan.csv","icecube-null.csv"]),
    step("dayabay",["prepare"],["dayabay-scan.csv","dayabay-null.csv"]),
    step("combine",["icecube","dayabay"],["joint-scan.csv","best-grid-points.csv","validation.csv"]),
    step("render",["icecube","dayabay","combine"],["likelihood-surfaces.png","mass-splitting-slices.png"]),
]
body={"name":"community-neutrino1169-v3","spec":{"namespace":"community-explorer","activities":activities}}
print(json.dumps(body,indent=2))
