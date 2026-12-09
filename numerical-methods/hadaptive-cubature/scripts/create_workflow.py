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
 return {'name':name,'runtime':'community-docker-balanced-local','cpuLimit':'1','memoryLimit':'536870912','command':{'entrypoint':args[0],'arguments':args[1:],'executable':{'source':{'type':'build','origin':origin},'delivery':{'strategy':'build-and-transfer','targetFormat':'oci'}}},'dependsOn':deps,'metadata':{'expectedOutputs':files}}
branches=["baseline","sweep","polynomial"]
activities=[task(n,["julia","--project=/opt/experiment","--startup-file=no","/app/benchmark.jl",n],[],["outputs/"+n+".csv"]) for n in branches]
activities += [
    task("report",["python","/app/report.py","report"],branches,["outputs/validation.json"]),
    task("render",["python","/app/report.py","render"],["report","baseline","sweep"],["outputs/integrands.png","outputs/convergence.png","outputs/domains.png"]),
]
body={"name":"community-hadaptive-cubature-v1","spec":{"namespace":"community-explorer","activities":activities}}
print(json.dumps(body,indent=2))
