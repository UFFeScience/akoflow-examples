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
shards=['invariants','calibrate','tdr']
files=['true.s2p','measured.s2p','tdr-reference.s1p','manifest.json']+[f'{mode}-{std}.s2p' for mode in ('ideal','raw') for std in ('short','open','load','thru')]
activities=[task('stage',['/app/rfbench.py','stage'],[],['outputs/'+name for name in files])]
for n,files in [('invariants',['invariants.json','invariants.csv']),('calibrate',['calibration.json','calibration.csv','calibrated.s2p']),('tdr',['tdr.json','tdr.csv'])]:
 activities.append(task(n,['/app/rfbench.py',n],['stage'],['outputs/'+f for f in files]))
activities.append(task('report',['/app/rfbench.py','report'],shards,['outputs/validation.json','outputs/results.json']))
activities.append(task('gallery',['/app/rfbench.py','gallery'],['stage','calibrate','tdr','report'],['outputs/network.png','outputs/calibration.png','outputs/tdr.png']))
body={'name':'community-scikit-rf-bench-v2','spec':{'namespace':'community-explorer','activities':activities}}
print(json.dumps(body, indent=2))
