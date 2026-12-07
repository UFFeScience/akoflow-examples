#!/usr/bin/env python3
"""Create an AkôFlow import request with a portable build origin."""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def portable_origin() -> tuple[dict, str, str]:
    dockerfile = (ROOT / "source/Dockerfile").read_bytes()
    members = [
        ("Dockerfile", dockerfile),
        ("solver.c", (ROOT / "source/solver.c").read_bytes()),
        ("manifests/lexical-manifest.csv", (ROOT / "manifests/lexical-manifest.csv").read_bytes().replace(b"\n", b"\r\n")),
        ("manifests/lookahead-manifest.csv", (ROOT / "manifests/lookahead-manifest.csv").read_bytes().replace(b"\n", b"\r\n")),
    ]
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as archive:
        for name, content in members:
            item = tarfile.TarInfo(name)
            item.size = len(content)
            item.mtime = 0
            item.mode = 0o644
            archive.addfile(item, io.BytesIO(content))
    context_archive = gzip.compress(raw.getvalue(), mtime=0)
    context_digest = "sha256:" + hashlib.sha256(context_archive).hexdigest()
    recipe_digest = "sha256:" + hashlib.sha256(dockerfile).hexdigest()
    origin = {
        "platform": "linux/amd64",
        "build": {
            "contextArchive": base64.b64encode(context_archive).decode("ascii"),
            "contextDigest": context_digest,
            "recipePath": "Dockerfile",
            "recipeDigest": recipe_digest,
            "arguments": {},
        },
    }
    return origin, context_digest, recipe_digest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="community-nqueens-128-group-profiling-v3")
    parser.add_argument("--output", type=Path, default=ROOT / "generated/workflow-import.json")
    args = parser.parse_args()

    origin, context_digest, recipe_digest = portable_origin()
    activities = []
    for policy in ("lexical", "lookahead"):
        for group in range(128):
            name = f"{policy}-group-{group:03d}"
            activities.append({
                "name": name,
                "runtime": "community-apls-local",
                "cpuLimit": "1",
                "memoryLimit": "67108864",
                "command": {
                    "entrypoint": "/nqueens",
                    "arguments": ["--group", policy, str(group), "outputs"],
                    "executable": {
                        "source": {"type": "build", "origin": origin},
                        "delivery": {"strategy": "build-and-transfer", "targetFormat": "oci"},
                    },
                },
                "metadata": {
                    "expectedOutputs": [f"outputs/{name}.csv"],
                    "nqueensPolicy": policy,
                    "group": group,
                },
            })
    for n in (4, 14, 16, 17):
        name = f"count-n{n}"
        activities.append({
            "name": name,
            "runtime": "community-apls-local",
            "cpuLimit": "1",
            "memoryLimit": "67108864",
            "command": {
                "entrypoint": "/nqueens",
                "arguments": ["--count", str(n), "outputs"],
                "executable": {
                    "source": {"type": "build", "origin": origin},
                    "delivery": {"strategy": "build-and-transfer", "targetFormat": "oci"},
                },
            },
            "metadata": {"expectedOutputs": [f"outputs/{name}.json"], "control": True},
        })

    workflow = {"name": args.name, "spec": {"namespace": "community-explorer", "activities": activities}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(workflow, separators=(",", ":")) + "\n")
    print(json.dumps({"activities": len(activities), "contextDigest": context_digest, "recipeDigest": recipe_digest, "output": str(args.output)}))


if __name__ == "__main__":
    main()
