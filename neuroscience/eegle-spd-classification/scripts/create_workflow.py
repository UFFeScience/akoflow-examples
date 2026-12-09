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
        "contextArchive":base64.b64encode(archive).decode(), "contextDigest":digest(archive),
        "recipePath":recipe, "recipeDigest":digest((src/recipe).read_bytes()), "arguments":{}}}

numerical = origin("Dockerfile", ["study.jl"])
gallery = origin("Dockerfile.plot", ["plots.py"])

def step(name, depends, outputs, plot=False):
    args = ["/app/plots.py"] if plot else ["--startup-file=no","--pkgimages=no","/app/study.jl",name]
    return {"name":name, "runtime":"community-docker-balanced-local", "cpuLimit":"1",
            "memoryLimit":"805306368" if not plot else "402653184",
            "command":{"entrypoint":"python" if plot else "julia","arguments":args,"executable":{
                "source":{"type":"build","origin":gallery if plot else numerical},
                "delivery":{"strategy":"build-and-transfer","targetFormat":"oci"}}},
            "dependsOn":depends,"metadata":{"expectedOutputs":["outputs/"+f for f in outputs]}}

activities=[
    step("stage",[],["epochs.npz","spec.json"]),
    step("baseline",["stage"],["baseline.json","baseline-predictions.csv","means.npz"]),
    step("sweep",["stage"],["sweep.csv"]),
    step("null",["stage"],["null.json","null-predictions.csv"]),
    step("report",["baseline","sweep","null"],["validation.json"]),
    step("render",["stage","baseline","sweep","null","report"],["input.png","means.png","accuracy.png"],plot=True),
]
body={"name":"community-eegle-v3","spec":{"namespace":"community-explorer","activities":activities}}
print(json.dumps(body,indent=2))
