#!/usr/bin/env python3
"""Audit per-prefix N=17 outputs from both 128-group search policies."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

EXPECTED = {4: 2, 14: 365_596, 16: 14_772_512, 17: 95_815_104}
POLICIES = ("lexical", "lookahead")


def read_groups(directory: Path, policy: str) -> dict[int, tuple[int, int, int, int, int, int]]:
    results: dict[int, tuple[int, int, int, int, int, int]] = {}
    files = sorted(directory.glob("*-group-*.csv"))
    if len(files) != 128:
        raise ValueError(f"{directory}: expected 128 group CSVs, found {len(files)}")
    for path in files:
        if not path.stem.startswith(f"{policy}-group-"):
            raise ValueError(f"{directory}: unexpected output file {path.name}")
        group = int(path.stem.rsplit("-", 1)[1])
        with path.open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        for row in rows:
            prefix_id = int(row["prefix_id"])
            value = (int(row["row0"]), int(row["row1"]), int(row["row2"]), group,
                     int(row["solutions"]), int(row["visited_nodes"]))
            if prefix_id in results:
                raise ValueError(f"{directory}: duplicate prefix ID {prefix_id}")
            results[prefix_id] = value
    return results


def check_control(directory: Path, n: int) -> dict:
    path = directory / f"count-n{n}.json"
    value = json.loads(path.read_text())
    if value.get("n") != n or value.get("solutions") != EXPECTED[n]:
        raise ValueError(f"N={n}: expected {EXPECTED[n]} solutions, found {value}")
    return value


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifests", type=Path, default=Path(__file__).resolve().parents[1] / "manifests")
    parser.add_argument("--lexical", type=Path, required=True)
    parser.add_argument("--lookahead", type=Path, required=True)
    parser.add_argument("--controls", type=Path, required=True)
    args = parser.parse_args()

    manifests: dict[str, dict[int, tuple[int, int, int, int]]] = {}
    for policy in POLICIES:
        with (args.manifests / f"{policy}-manifest.csv").open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        manifest = {int(row["prefix_id"]): tuple(int(row[key]) for key in ("row0", "row1", "row2", "group")) for row in rows}
        if len(rows) != 2_786 or len(manifest) != len(rows) or {v[3] for v in manifest.values()} != set(range(128)):
            raise ValueError(f"{policy}: malformed or incomplete manifest")
        for prefix_id, (row0, row1, row2, _) in manifest.items():
            rows_for_prefix = (row0, row1, row2)
            if len(set(rows_for_prefix)) != 3 or any(abs(a - b) == j - i for i, a in enumerate(rows_for_prefix) for j, b in enumerate(rows_for_prefix) if j > i):
                raise ValueError(f"{policy}: illegal prefix at ID {prefix_id}")
        manifests[policy] = manifest

    outputs = {"lexical": read_groups(args.lexical, "lexical"), "lookahead": read_groups(args.lookahead, "lookahead")}
    expected_ids = set(manifests["lexical"])
    if set(manifests["lookahead"]) != expected_ids:
        raise ValueError("policy manifests do not contain the same prefix IDs")
    for policy in POLICIES:
        if set(outputs[policy]) != expected_ids:
            raise ValueError(f"{policy}: missing or extra prefix outcomes")
        for prefix_id, (r0, r1, r2, group) in manifests[policy].items():
            actual = outputs[policy][prefix_id]
            if actual[:4] != (r0, r1, r2, group):
                raise ValueError(f"{policy}: prefix {prefix_id} does not match its manifest")

    mismatches = [k for k in expected_ids if
                  outputs["lexical"][k][:3] != outputs["lookahead"][k][:3] or
                  outputs["lexical"][k][4:] != outputs["lookahead"][k][4:]]
    if mismatches:
        differing = min(mismatches)
        raise ValueError(f"policies disagree for prefix {differing}")
    totals = {
        "prefixes": len(expected_ids),
        "solutions": sum(value[4] for value in outputs["lexical"].values()),
        "visitedNodes": sum(value[5] for value in outputs["lexical"].values()),
    }
    if totals["solutions"] != EXPECTED[17]:
        raise ValueError(f"N=17 total mismatch: {totals}")
    controls = [check_control(args.controls, n) for n in (4, 14, 16, 17)]
    if controls[-1]["solutions"] != totals["solutions"]:
        raise ValueError("sharded and unsharded N=17 totals differ")
    print(json.dumps({"status": "validated", "totals": totals, "controls": controls}, indent=2))


if __name__ == "__main__":
    main()
