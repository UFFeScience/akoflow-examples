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
 return {'name':name,'runtime':'community-docker-local','cpuLimit':'1','memoryLimit':'536870912','command':{'entrypoint':'python','arguments':args,'executable':{'source':{'type':'build','origin':origin},'delivery':{'strategy':'build-and-transfer','targetFormat':'oci'}}},'dependsOn':deps,'metadata':{'expectedOutputs':files}}
shards=[f'poisson{n}' for n in (8,16,32,64)]+['eigen','elastic']
activities=[task('stage',['/app/benchmark.py','stage'],[],['outputs/manifest.json'])]
for name in shards:
    files=[f'outputs/{name}.json']
    if name in ('eigen','elastic'):
        files.append(f'outputs/{name}.npz')
    activities.append(task(name,['/app/benchmark.py',name],['stage'],files))
activities.append(task('report',['/app/benchmark.py','report'],shards,['outputs/results.json','outputs/validation.json','outputs/convergence.csv']))
activities.append(task('render',['/app/benchmark.py','render'],['eigen','elastic','report'],['outputs/poisson.png','outputs/eigen.png','outputs/elastic.png']))
body={'name':'community-skfem-pdes-v2','spec':{'namespace':'community-explorer','activities':activities}}
print(json.dumps(body, indent=2))
