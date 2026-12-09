from pathlib import Path
import tarfile,gzip,io,base64,hashlib,json
src = Path(__file__).resolve().parents[1] / "source"
def portable_metadata(item):
    item.uid = item.gid = item.mtime = 0
    item.uname = item.gname = ""
    item.mode = 0o644
    return item

buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w') as tar:
 for p in sorted(src.iterdir()):tar.add(p,arcname=p.name,filter=portable_metadata)
archive=gzip.compress(buf.getvalue(),mtime=0)
def digest(b):return 'sha256:'+hashlib.sha256(b).hexdigest()
origin={'platform':'linux/amd64','build':{'contextArchive':base64.b64encode(archive).decode(),'contextDigest':digest(archive),'recipePath':'Dockerfile','recipeDigest':digest((src/'Dockerfile').read_bytes()),'arguments':{}}}
def task(name,args,deps,files):
 return {'name':name,'runtime':'community-docker-balanced-local','cpuLimit':'1','memoryLimit':'402653184','command':{'entrypoint':'python','arguments':args,'executable':{'source':{'type':'build','origin':origin},'delivery':{'strategy':'build-and-transfer','targetFormat':'oci'}}},'dependsOn':deps,'metadata':{'expectedOutputs':files}}
shards = {"convergence":["convergence.json"], "compare":["comparison.json","loo-comparison.csv"], "predict":["prediction.json"]}
activities = [task("stage", ["/app/benchmark.py", "stage"], [],
                   ["outputs/"+f for f in ("observations.csv", "analytical.json", "linear.nc", "intercept.nc", "shifted.nc")])]
for name, outputs in shards.items():
    activities.append(task(name, ["/app/benchmark.py", name], ["stage"], ["outputs/"+f for f in outputs]))
activities.append(task("report", ["/app/benchmark.py", "report"], list(shards), ["outputs/validation.json"]))
activities.append(task("render", ["/app/benchmark.py", "render"], ["report"],
                       ["outputs/"+f for f in ("predictive.png", "convergence.png", "model-comparison.png")]))
body = {"name": "community-arviz-diagnostics-v1", "spec": {"namespace": "community-explorer", "activities": activities}}
print(json.dumps(body, indent=2))
