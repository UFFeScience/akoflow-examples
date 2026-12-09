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
shards=['variogram','ordinary','universal']
activities=[task('stage',['/app/spatial.py','stage'],[],['outputs/inputs.npz','outputs/inputs.png'])]
for n in shards:
 activities.append(task(n,['/app/spatial.py',n],['stage'],[f'outputs/{n}.json',f'outputs/{n}.{"png" if n=="variogram" else "csv"}']))
for batch in range(4):
 n=f'ensemble-{batch}'
 shards.append(n)
 activities.append(task(n,['/app/spatial.py','ensemble',str(batch)],['stage'],[f'outputs/{n}.npz']))
activities.append(task('report',['/app/spatial.py','report'],shards+['stage'],['outputs/results.json','outputs/validation.json','outputs/ensemble.png','outputs/summary-fields.npz']))
body={'name':'community-gstools-kriging-v1','spec':{'namespace':'community-explorer','activities':activities}}
print(json.dumps(body, indent=2))
