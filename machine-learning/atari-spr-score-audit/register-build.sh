#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
api=${AKOFLOW_API_URL:-http://127.0.0.1:8080/akoflow-api}
token=${AKOFLOW_API_TOKEN:?AKOFLOW_API_TOKEN is required}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT HUP INT TERM
python3 - "$root" "$tmp/context.tar.gz" <<'PY'
import gzip,io,pathlib,sys,tarfile
root=pathlib.Path(sys.argv[1]);target=pathlib.Path(sys.argv[2])
with target.open('wb') as raw, gzip.GzipFile(filename='',mode='wb',fileobj=raw,compresslevel=9,mtime=0) as gz:
 with tarfile.open(fileobj=gz,mode='w') as tar:
  for name in ['Dockerfile','workflow.py']:
   data=(root/name).read_bytes();info=tarfile.TarInfo(name);info.size=len(data);info.mtime=0;info.uid=info.gid=0;info.uname=info.gname='';tar.addfile(info,io.BytesIO(data))
PY
curl --fail-with-body -sS -X POST -H "Authorization: Bearer $token" -F "context=@$tmp/context.tar.gz" -F 'recipePath=Dockerfile' -F 'platform=linux/amd64' "$api/artifacts/recipe/" > "$tmp/response.json"
build_id=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["build"]["id"])' "$tmp/response.json")
sed "s/RECIPE_BUILD_ID/$build_id/g" "$root/workflow.yaml.in" > "$root/workflow.yaml"
mkdir -p "$root/evidence"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); json.dump({"build":{k:v for k,v in d["build"].items() if k in ("id","artifactVersionId","sourceType","recipePath","contextDigest","contextSize","recipeDigest","targetFormat","platform","cacheKey")}},open(sys.argv[2],"w"),indent=2)' "$tmp/response.json" "$root/evidence/build-registration.json"
printf '%s\n' "$build_id"
