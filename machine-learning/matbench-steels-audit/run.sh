#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
api=${AKOFLOW_API_URL:-http://127.0.0.1:8080/akoflow-api}
token=${AKOFLOW_API_TOKEN:?AKOFLOW_API_TOKEN is required}
jq_bin=${JQ_BIN:-jq}
run_id=${AKOFLOW_RUN_ID:-community-matbench-steels-one-slot-v5}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
request() { method=$1 endpoint=$2; shift 2; curl --fail-with-body -sS -X "$method" -H "Authorization: Bearer $token" "$@" "$api/$endpoint/"; }
create() { endpoint=$1 file=$2; request POST "$endpoint" -H 'Content-Type: application/yaml' --data-binary "@$root/$file" > "$tmp/create.json" 2>"$tmp/create.err" || true; }
create execution-scopes scope.yaml
create network-topologies topology.yaml
create workflow-definitions workflow.yaml
create schedule-plans/import plan-one-slot.yaml
request GET environments/community-apls-local > "$tmp/environment.json"
request GET execution-scopes/community-matbench-steels-scope > "$tmp/scope.json"
request GET network-topologies/community-matbench-steels-topology > "$tmp/topology.json"
request GET workflow-definitions/community-matbench-steels-v5 > "$tmp/workflow.json"
request GET schedule-plans/community-matbench-steels-one-slot-v5 > "$tmp/plan.json"
"$jq_bin" -n --arg run_id "$run_id" --slurpfile env "$tmp/environment.json" --slurpfile scope "$tmp/scope.json" --slurpfile topology "$tmp/topology.json" --slurpfile workflow "$tmp/workflow.json" --slurpfile plan "$tmp/plan.json" '{run:{id:$run_id,schedulePlanId:$plan[0].id,mode:"real",status:"created"},plan:$plan[0],workflow:$workflow[0].version,resources:$env[0].resources,executionScope:$scope[0],runtimes:$env[0].runtimes,runtimeBindings:$env[0].resourceRuntimeBindings,networkTopology:$topology[0],activityProfiles:($env[0].activityResourceProfiles//[])}' > "$tmp/execution.json"
request POST execution-preflights -H 'Content-Type: application/json' --data-binary "@$tmp/execution.json" > "$tmp/preflight.json"
mkdir -p "$root/evidence"; cp "$tmp/preflight.json" "$root/evidence/preflight-one-slot.json"
"$jq_bin" '{ready,blockingFindings,warnings}' "$tmp/preflight.json"
test "$("$jq_bin" -r '.ready' "$tmp/preflight.json")" = true
if [ "${AKOFLOW_SUBMIT:-0}" != 1 ]; then echo 'Preflight passed; set AKOFLOW_SUBMIT=1 to submit.'; exit 0; fi
request POST execution-runs -H 'Content-Type: application/json' -H "Idempotency-Key: $run_id" --data-binary "@$tmp/execution.json"
