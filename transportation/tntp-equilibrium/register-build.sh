#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); api=${AKOFLOW_API_URL:-http://127.0.0.1:8080/akoflow-api}; token=${AKOFLOW_API_TOKEN:?}; jq_bin=${JQ_BIN:-jq}; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT HUP INT TERM
python3 - "$root" "$tmp/context.tar.gz" <<'PY'
import gzip,io,pathlib,sys,tarfile
root=pathlib.Path(sys.argv[1]); target=pathlib.Path(sys.argv[2]); names=['Dockerfile','requirements.txt','workflow.py']
with target.open('wb') as raw, gzip.GzipFile(filename='',mode='wb',fileobj=raw,compresslevel=9,mtime=0) as gz:
 with tarfile.open(fileobj=gz,mode='w') as t:
  for n in names:
   p=root/n; b=p.read_bytes(); i=tarfile.TarInfo(n); i.size=len(b); i.mtime=0; i.uid=i.gid=0; i.uname=i.gname=''; t.addfile(i,io.BytesIO(b))
PY
curl --fail-with-body -sS -X POST -H "Authorization: Bearer $token" -F "context=@$tmp/context.tar.gz" -F 'recipePath=Dockerfile' -F 'platform=linux/amd64' "$api/artifacts/recipe/" > "$tmp/response.json"
build_id=$("$jq_bin" -er '.build.id' "$tmp/response.json"); sed "s/RECIPE_BUILD_ID/$build_id/g" "$root/workflow.yaml.in" > "$root/workflow.yaml"; mkdir -p "$root/evidence"; "$jq_bin" '{build:.build|{id,artifactVersionId,sourceType,recipePath,contextDigest,contextSize,recipeDigest,targetFormat,platform,cacheKey}}' "$tmp/response.json" > "$root/evidence/build-registration.json"; printf '%s\n' "$build_id"
