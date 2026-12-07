#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); api=${AKOFLOW_API_URL:-http://127.0.0.1:8080/akoflow-api}; token=${AKOFLOW_API_TOKEN:?AKOFLOW_API_TOKEN is required}; run_id=${AKOFLOW_RUN_ID:-community-nas-ep-class-s-v10-run-v1}; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT HUP INT TERM
request(){ method=$1 endpoint=$2; shift 2; curl --fail-with-body -sS -X "$method" -H "Authorization: Bearer $token" "$@" "$api/$endpoint/"; }
create(){ request POST "$1" -H 'Content-Type: application/yaml' --data-binary "@$root/$2" > "$tmp/create.json" 2>/dev/null || true; }
create execution-scopes scope.yaml; create network-topologies topology.yaml; create workflow-definitions workflow.yaml; create schedule-plans/import plan.yaml
request GET environments/community-apls-local > "$tmp/env.json"; request GET execution-scopes/community-nas-ep-scope > "$tmp/scope.json"; request GET network-topologies/community-nas-ep-topology > "$tmp/topology.json"; request GET workflow-definitions/community-nas-ep-class-s-v10 > "$tmp/workflow.json"; request GET schedule-plans/community-nas-ep-class-s-v10-plan > "$tmp/plan.json"
python3 - "$run_id" "$tmp" <<'PYJSON'
import json,pathlib,sys
run,tmp=sys.argv[1],pathlib.Path(sys.argv[2]);r=lambda n:json.loads((tmp/n).read_text());env,scope,top,flow,plan=map(r,['env.json','scope.json','topology.json','workflow.json','plan.json']);json.dump({'run':{'id':run,'schedulePlanId':plan['id'],'mode':'real','status':'created'},'plan':plan,'workflow':flow['version'],'resources':env['resources'],'executionScope':scope,'runtimes':env['runtimes'],'runtimeBindings':env.get('resourceRuntimeBindings'),'networkTopology':top,'activityProfiles':env.get('activityResourceProfiles',[])},open(tmp/'execution.json','w'))
PYJSON
request POST execution-preflights -H 'Content-Type: application/json' --data-binary "@$tmp/execution.json" > "$root/evidence/preflight.json"; python3 - "$root/evidence/preflight.json" <<'PYJSON'
import json,sys
d=json.load(open(sys.argv[1]));print(json.dumps({k:d.get(k) for k in ('ready','blockingFindings','warnings')},indent=2));assert d.get('ready') is True
PYJSON
if [ "${AKOFLOW_SUBMIT:-0}" != 1 ]; then echo 'Preflight passed; set AKOFLOW_SUBMIT=1 to submit.'; exit 0; fi
request POST execution-runs -H 'Content-Type: application/json' -H "Idempotency-Key: $run_id" --data-binary "@$tmp/execution.json"
