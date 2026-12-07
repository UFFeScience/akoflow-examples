#!/usr/bin/env python3
import json,os,urllib.request,urllib.error
from pathlib import Path
root=Path(__file__).resolve().parent;evidence=root/'evidence';api=os.environ.get('AKOFLOW_API_URL','http://127.0.0.1:8080/akoflow-api').rstrip('/');token=os.environ['AKOFLOW_API_TOKEN'];run_id='community-nas-ep-class-s-v10-run';slug='community-explorer-issue-85-nas-ep-class-s';project_id='44e9e6b5-454b-43b9-bf73-240be5e31aab'
def call(path,value=None):
 req=urllib.request.Request(f'{api}/{path.lstrip("/")}',data=None if value is None else json.dumps(value).encode(),headers={'Authorization':f'Bearer {token}','Content-Type':'application/json'},method='GET' if value is None else 'POST')
 try:
  with urllib.request.urlopen(req,timeout=120) as r:return json.load(r)
 except urllib.error.HTTPError as e:raise SystemExit(f'Hub API {e.code} {path}: {e.read().decode()}')
status=call('hub/status/')
if not status.get('connected') or status['identity']['projectId']!=project_id:raise SystemExit('Hub destination mismatch or disconnected')
run=call(f'execution-runs/{run_id}/')
if run['run']['status']!='completed' or len(run['activities'])!=1 or run['activities'][0]['status']!='completed':raise SystemExit('Run must have exactly one completed activity')
workspace=run['workspaces'][0]
files={f['path'] for f in workspace.get('manifest',{}).get('final',[])}
if not {'npb-class-s.log','verification.json'}<=files:raise SystemExit(f'Expected outputs absent from observed workspace: {files}')
pub=next((p for p in call('hub/publications/') if p['slug']==slug),None)
readme=(root/'README.md').read_text()
if pub is None:pub=call('hub/publications/',{'title':'NAS EP Class S Gaussian kernel smoke verification','slug':slug,'description':'Optional NASA NPB 3.4.4 EP Class S smoke profile on the installed AkôFlow daemon; Class A scaling remains in progress.','readme':readme,'visibility':'public','authorship':'NASA NPB Group (benchmark source); UFFeScience contributors (workflow)'})
preview=call('hub/publications/preview/',{'runId':run_id,'publicationId':pub['id'],'message':'Issue #85 optional Class S smoke profile: one activity completed; official NPB 3.4.4 verifier passed. This does not claim Class A or scaling acceptance.','content':{'files':True,'events':True,'metrics':True,'logs':True,'machineLabel':'Community Explorer CPU'}})
(evidence/'hub-preview.json').write_text(json.dumps(preview,indent=2,sort_keys=True)+'\n')
review=preview.get('review',{})
if not review.get('results') or any(x.get('summary',{}).get('status')!='completed' for x in review['results']):raise SystemExit('Preview does not show the completed run')
receipt=call('hub/publications/confirm/',{'previewId':preview['id'],'acknowledgePublic':True});receipt.update({'publicationId':pub['id'],'projectId':project_id,'slug':slug,'runId':run_id,'hubOrigin':status['hubUrl'],'url':f"{status['hubUrl'].rstrip('/')}/o/akoflow/{slug}",'uri':f"akoflow://hub/publications/{pub['id']}/versions/{receipt['version']}",'activityMetricsIncluded':True})
receipt['resourceUsageIncludedSamples']=review.get('resourceUsage',{}).get('includedSamples',0)
(evidence/'hub-publication.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');print(json.dumps(receipt,indent=2))
