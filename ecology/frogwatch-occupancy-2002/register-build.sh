#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
api=${AKOFLOW_API_URL:-http://127.0.0.1:8080/akoflow-api}
token=${AKOFLOW_API_TOKEN:?AKOFLOW_API_TOKEN is required}
jq_bin=${JQ_BIN:-jq}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM

python3 - "$root" "$tmp/context.tar.gz" <<'PY'
import gzip, io, pathlib, sys, tarfile
root=pathlib.Path(sys.argv[1]); target=pathlib.Path(sys.argv[2])
files=['Dockerfile','workflow.R','vendor/unmarked_1.5.2.tar.gz','data/manifest.json',
       'data/AmToad.txt','data/ATPonds.txt','data/ATTemp.txt',
       'data/SpPeep.txt','data/SPPonds.txt','data/SPTemp.txt']
with target.open('wb') as raw, gzip.GzipFile(filename='',mode='wb',fileobj=raw,compresslevel=9,mtime=0) as gz:
    with tarfile.open(fileobj=gz,mode='w') as archive:
        for name in files:
            path=root/name; data=path.read_bytes(); info=tarfile.TarInfo(name)
            info.size=len(data); info.mtime=0; info.uid=info.gid=0; info.uname=info.gname=''
            archive.addfile(info,io.BytesIO(data))
PY

if curl --fail -sS -H "Authorization: Bearer $token" \
  "$api/workflow-definitions/community-frogwatch-occupancy-2002-v3/" > "$tmp/existing-workflow.json" 2>/dev/null; then
  build_id=$("$jq_bin" -er '.version.activities[0].command.executable.source.artifactBuildRef' "$tmp/existing-workflow.json")
  curl --fail-with-body -sS -H "Authorization: Bearer $token" \
    "$api/artifact-builds/$build_id/" > "$tmp/response.json"
  sed "s/RECIPE_BUILD_ID/$build_id/g" "$root/workflow.yaml.in" > "$root/workflow.yaml"
  mkdir -p "$root/evidence"
  "$jq_bin" '{build:.|{id,artifactVersionId,sourceType,recipePath,contextDigest,recipeDigest,targetFormat,cacheKey}}' \
    "$tmp/response.json" > "$root/evidence/build-registration.json"
  printf 'reused=%s\ncontext=%s\n' "$build_id" "$("$jq_bin" -er '.contextDigest' "$tmp/response.json")"
  exit 0
fi

curl --fail-with-body -sS -X POST -H "Authorization: Bearer $token" \
  -F "context=@$tmp/context.tar.gz" -F 'recipePath=Dockerfile' -F 'platform=linux/amd64' \
  "$api/artifacts/recipe/" > "$tmp/response.json"
build_id=$("$jq_bin" -er '.build.id' "$tmp/response.json")
context_digest=$("$jq_bin" -er '.build.contextDigest' "$tmp/response.json")
sed "s/RECIPE_BUILD_ID/$build_id/g" "$root/workflow.yaml.in" > "$tmp/workflow.yaml"
mv "$tmp/workflow.yaml" "$root/workflow.yaml"
mkdir -p "$root/evidence"
"$jq_bin" '{build:.build|{id,artifactVersionId,sourceType,recipePath,contextDigest,contextSize,recipeDigest,targetFormat,platform,cacheKey}}' \
  "$tmp/response.json" > "$root/evidence/build-registration.json"
printf 'build=%s\ncontext=%s\n' "$build_id" "$context_digest"
