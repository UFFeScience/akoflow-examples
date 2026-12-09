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

backend=origin("Dockerfile",["study.mjs","report.py"])

def step(name,depends,outputs):
    use_py=name in ("report","render")
    return {"name":name,"runtime":"community-docker-balanced-local","cpuLimit":"1","memoryLimit":"524288000",
            "command":{"entrypoint":"python" if use_py else "node",
                       "arguments":["/app/report.py" if use_py else "/app/study.mjs",name],
                       "executable":{"source":{"type":"build","origin":backend},
                                     "delivery":{"strategy":"build-and-transfer","targetFormat":"oci"}}},
            "dependsOn":depends,"metadata":{"expectedOutputs":["outputs/"+f for f in outputs]}}

activities=[
    step("prepare",[],["benchmark.json"]),
    step("baseline",["prepare"],["baseline.json"]),
    step("edges",["prepare"],["edges.json"]),
    step("null",["prepare"],["null.json"]),
    step("report",["baseline","edges","null"],["validation.json"]),
    step("render",["baseline","edges","null","report"],["input.png","baseline.png","edges.png"]),
]
body={"name":"community-nongon1161-v3","spec":{"namespace":"community-explorer","activities":activities}}
print(json.dumps(body,indent=2))
