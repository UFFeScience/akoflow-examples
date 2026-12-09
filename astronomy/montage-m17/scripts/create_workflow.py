from pathlib import Path
import tarfile,gzip,io,base64,hashlib
import json
src = Path(__file__).resolve().parents[1] / "source"

def normalize_metadata(member):
    member.mtime = member.uid = member.gid = 0
    member.uname = member.gname = ""
    member.mode = 0o644
    return member


buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode='w') as tar:
 for p in sorted(src.iterdir()):tar.add(p,arcname=p.name,filter=normalize_metadata)
archive=gzip.compress(buf.getvalue(),mtime=0)
def digest(b):return 'sha256:'+hashlib.sha256(b).hexdigest()
origin={'platform':'linux/amd64','build':{'contextArchive':base64.b64encode(archive).decode(),'contextDigest':digest(archive),'recipePath':'Dockerfile','recipeDigest':digest((src/'Dockerfile').read_bytes()),'arguments':{}}}
activity={'name':'mosaic','runtime':'community-apls-local','cpuLimit':'1','memoryLimit':'536870912','command':{'entrypoint':'/bin/sh','arguments':['/m17/mosaic.sh'],'executable':{'source':{'type':'build','origin':origin},'delivery':{'strategy':'build-and-transfer','targetFormat':'oci'}}},'metadata':{'expectedOutputs':['outputs/m17-j.fits','outputs/m17-j_area.fits','outputs/m17-j.png']}}
from copy import deepcopy
activities=[]
for frame in ('ji1350080','ji1420186','ji1420198'):
 task=deepcopy(activity)
 task['name']='project-'+frame
 task['command']['arguments']+=['project',frame]
 task['metadata']['expectedOutputs']=[f'outputs/projected/{frame}{suffix}.fits' for suffix in ('','_area')]
 activities.append(task)
activity['command']['arguments'].append('coadd')
activity['dependsOn']=[task['name'] for task in activities]
activities.append(activity)
body={'name':'community-montage-m17-dag-v1','spec':{'namespace':'community-explorer','activities':activities}}
print(json.dumps(body, indent=2))
