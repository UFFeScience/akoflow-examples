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
def step(n,deps,files):
    return task(n, ["/app/argon.py",n],deps,["outputs/"+f for f in files])
activities=[
    step("stage",[],["input.extxyz","spec.json","input.png"]),
    step("baseline",["stage"],["baseline.json","nvt.csv","nvt.extxyz"]),
    *[step(f"gcmc{t}",["stage"],[f"gcmc{t}.csv",f"trace{t}.csv"]) for t in (200,300,400)],
    step("null",["stage"],["null.json","null.csv"]),
    step("report",["baseline","gcmc200","gcmc300","gcmc400","null"],["validation.json","sweep.csv"]),
    step("render",["stage","baseline","null","report"],["energy.png","uptake.png","argon.gif"]),
]
body={"name":"community-mcpy-v1","spec":{"namespace":"community-explorer","activities":activities}}
print(json.dumps(body,indent=2))
