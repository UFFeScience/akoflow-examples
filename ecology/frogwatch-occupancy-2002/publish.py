#!/usr/bin/env python3
import json, os, urllib.error, urllib.request
from pathlib import Path
root=Path(__file__).resolve().parent
api=os.environ.get('AKOFLOW_API_URL','http://127.0.0.1:8080/akoflow-api').rstrip('/')
token=os.environ['AKOFLOW_API_TOKEN']
project_id='44e9e6b5-454b-43b9-bf73-240be5e31aab'
slug='community-explorer-issue-62-frogwatch-occupancy'
run_id='community-frogwatch-occupancy-one-slot-v3'
receipt_path=root/'evidence/hub-publication.json'
raw='https://raw.githubusercontent.com/UFFeScience/akoflow-examples/main/ecology/frogwatch-occupancy-2002/'
def call(path,value=None):
    req=urllib.request.Request(f'{api}/{path.lstrip("/")}',data=None if value is None else json.dumps(value).encode(),headers={'Authorization':f'Bearer {token}','Content-Type':'application/json'},method='GET' if value is None else 'POST')
    try:
        with urllib.request.urlopen(req,timeout=120) as response:return json.load(response)
    except urllib.error.HTTPError as error:raise SystemExit(f'Hub API {error.code} {path}: {error.read().decode()}') from None
status=call('hub/status/')
identity=status.get('identity') or {}
if not status.get('connected') or identity.get('projectId')!=project_id or identity.get('destinationName')!='Community Explorer':
    raise SystemExit('Connected Hub account or destination does not match the Community Explorer project')
run=call(f'execution-runs/{run_id}/')
if run['run'].get('status')!='completed' or len(run.get('activities',[]))!=3 or any(a.get('status')!='completed' for a in run['activities']):
    raise SystemExit('The run must have all three activities completed before publication')
publications=call('hub/publications/')
publication=next((item for item in publications if item.get('slug')==slug),None)
readme=(root/'README.md').read_text().replace('](./assets/occupancy-models.png)',f']({raw}assets/occupancy-models.png)').replace('](./evidence/',f']({raw}evidence/')
if publication is None:
    publication=call('hub/publications/',{
        'title':'Frogwatch occupancy models under imperfect detection',
        'slug':slug,
        'description':'Reproduction of the two-species occupancy example and four model comparisons in MacKenzie et al. 2002, with archived Frogwatch data, likelihood cross-checks, fixed-seed site bootstrap, and a completed three-activity AkôFlow execution for Community Explorer issue #62.',
        'readme':readme,
        'visibility':'public',
        'authorship':'Darryl I. MacKenzie, James D. Nichols, Gideon B. Lachman, Sam Droege, J. Andrew Royle, and Catherine A. Langtimm (scientific source); UFFeScience contributors (workflow implementation)'
    })
preview=call('hub/publications/preview/',{
    'runId':run_id,
    'publicationId':publication['id'],
    'message':'Issue #62 completed reference execution: all three activities completed. Includes per-activity CPU and memory summaries, events, process logs, and generated JSON, CSV, and PNG file references.',
    'content':{'files':True,'events':True,'metrics':True,'logs':True,'machineLabel':'Community Explorer CPU'}
})
(root/'evidence/hub-preview.json').write_text(json.dumps(preview,indent=2,sort_keys=True)+'\n')
review=preview['review']; experiment=review.get('experiment',{})
if experiment.get('executionCount')!=1 or experiment.get('activityCount')!=3:
    raise SystemExit('Hub preview does not contain exactly one three-activity execution')
if not review.get('results') or any(row.get('summary',{}).get('status')!='completed' for row in review['results']):
    raise SystemExit('Hub preview includes an incomplete result')
receipt=call('hub/publications/confirm/',{'previewId':preview['id'],'acknowledgePublic':True})
receipt.update({'publicationId':publication['id'],'projectId':project_id,'persistentPublicationKey':slug,'runId':run_id,'hubOrigin':status['hubUrl'],'url':f"{status['hubUrl'].rstrip('/')}/o/akoflow/{slug}",'uri':f"akoflow://hub/publications/{publication['id']}/versions/{receipt['version']}"})
receipt_path.write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
print(json.dumps({'receipt':receipt,'previewSummary':{'executionCount':experiment.get('executionCount'),'activityCount':experiment.get('activityCount'),'resultCount':len(review['results']),'metrics':review.get('metrics')}},indent=2))
