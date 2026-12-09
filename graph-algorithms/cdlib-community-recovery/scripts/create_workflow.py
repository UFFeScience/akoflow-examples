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
shards = {"crisp":["crisp.json","partitions.json"], "overlapping":["overlapping.json"], "comparison":["comparison.json","pairwise.csv"]}
activities = [task("stage", ["/app/benchmark.py", "stage"], [],
                   ["outputs/"+f+".json" for f in ("strong", "moderate", "weak", "overlap", "manifest")])]
for name, outputs in shards.items():
    activities.append(task(name, ["/app/benchmark.py", name], ["stage"], ["outputs/"+f for f in outputs]))
activities.append(task("validate", ["/app/benchmark.py", "validate"], list(shards), ["outputs/validation.json"]))
activities.append(task("render", ["/app/benchmark.py", "render"], ["validate"],
                       ["outputs/"+f for f in ("input-networks.png", "recovery-and-quality.png", "partition-similarity.png")]))
body = {"name": "community-cdlib-recovery-v1", "spec": {"namespace": "community-explorer", "activities": activities}}
print(json.dumps(body, indent=2))
