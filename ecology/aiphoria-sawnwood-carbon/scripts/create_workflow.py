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
 return {'name':name,'runtime':'community-docker-balanced-local','cpuLimit':'1','memoryLimit':'536870912','command':{'entrypoint':'python','arguments':args,'executable':{'source':{'type':'build','origin':origin},'delivery':{'strategy':'build-and-transfer','targetFormat':'oci'}}},'dependsOn':deps,'metadata':{'expectedOutputs':files}}
shards=["baseline","sweep","null"]
def step(name,deps,files):
    return task(name, ["/app/stocks.py", name], deps, ["outputs/"+f for f in files])
booklets=["original.xlsx","zero.xlsx"]+[f"wood-{m:g}-{s}.xlsx" for m in (.5,1,2) for s in (45,60,75)]
activities=[
    step("stage",[],booklets),
    step("baseline",["stage"],["baseline.csv","construction-cohorts.csv","furniture-cohorts.csv"]),
    step("sweep",["stage"],["sweep.csv"]),
    step("null",["stage"],["zero.csv"]),
    step("report",shards,["validation.json"]),
    step("render",["report"],["stocks.png","sensitivity.png","allocation.png"]),
]
body={"name":"community-aiphoria-sawnwood-v2","spec":{"namespace":"community-explorer","activities":activities}}
print(json.dumps(body,indent=2))
