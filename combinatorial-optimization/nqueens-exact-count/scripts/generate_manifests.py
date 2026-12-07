#!/usr/bin/env python3
"""Generate the fixed three-row N=17 frontier and two 128-group policies."""
from __future__ import annotations

import csv
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "manifests"
N = 17
FULL = (1 << N) - 1
GROUPS = 128


def frontier() -> list[tuple[int, int, int]]:
    prefixes: list[tuple[int, int, int]] = []

    def visit(columns: int, left: int, right: int, rows: tuple[int, ...]) -> None:
        if len(rows) == 3:
            prefixes.append(rows)
            return
        available = FULL & ~(columns | left | right)
        while available:
            bit = available & -available
            available ^= bit
            visit(columns | bit, ((left | bit) << 1) & FULL, (right | bit) >> 1, rows + (bit.bit_length() - 1,))

    visit(0, 0, 0, ())
    return prefixes


def lookahead_cost(prefix: tuple[int, int, int]) -> int:
    columns = sum(1 << col for col in prefix)
    left = right = 0
    for col in prefix:
        bit = 1 << col
        left = ((left | bit) << 1) & FULL
        right = (right | bit) >> 1
    emitted = 0

    def visit(columns: int, left: int, right: int, remaining: int) -> None:
        nonlocal emitted
        if remaining == 0:
            return
        available = FULL & ~(columns | left | right)
        while available:
            bit = available & -available
            available ^= bit
            emitted += 1
            visit(columns | bit, ((left | bit) << 1) & FULL, (right | bit) >> 1, remaining - 1)

    visit(columns, left, right, 2)
    return max(emitted, 1)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    frontier_started = time.perf_counter()
    prefixes = sorted(frontier())
    frontier_seconds = time.perf_counter() - frontier_started
    if len(prefixes) != len(set(prefixes)):
        raise SystemExit("frontier contains duplicate prefixes")

    lexical_started = time.perf_counter()
    lexical = [[] for _ in range(GROUPS)]
    for index, prefix in enumerate(prefixes):
        lexical[min(GROUPS - 1, index * GROUPS // len(prefixes))].append(prefix)
    lexical_grouping_seconds = time.perf_counter() - lexical_started

    lookahead_started = time.perf_counter()
    estimates = {prefix: lookahead_cost(prefix) for prefix in prefixes}
    lookahead_seconds = time.perf_counter() - lookahead_started
    balancing_started = time.perf_counter()
    balanced = [[] for _ in range(GROUPS)]
    loads = [0] * GROUPS
    for prefix in sorted(prefixes, key=lambda item: (-estimates[item], item)):
        group = min(range(GROUPS), key=lambda item: (loads[item], item))
        balanced[group].append(prefix)
        loads[group] += estimates[prefix]
    lookahead_grouping_seconds = time.perf_counter() - balancing_started

    prefix_ids = {prefix: index for index, prefix in enumerate(prefixes)}
    for policy, groups in (("lexical", lexical), ("lookahead", balanced)):
        path = OUTPUT / f"{policy}-manifest.csv"
        with path.open("w", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["prefix_id", "row0", "row1", "row2", "group", "lookahead_estimate"])
            for group, members in enumerate(groups):
                for prefix in sorted(members):
                    writer.writerow([prefix_ids[prefix], *prefix, group, estimates[prefix]])

    summary = {
        "n": N,
        "frontierDepth": 3,
        "frontierSize": len(prefixes),
        "uniquePrefixes": len(set(prefixes)),
        "lookaheadDepth": 2,
        "lookaheadEstimate": "legal placement nodes emitted in the next two rows",
        "groupsPerPolicy": GROUPS,
        "frontierGenerationSeconds": frontier_seconds,
        "lexicalGroupingSeconds": lexical_grouping_seconds,
        "lookaheadEstimationSeconds": lookahead_seconds,
        "lookaheadGroupingSeconds": lookahead_grouping_seconds,
        "lexicalGroupLoads": [sum(estimates[p] for p in group) for group in lexical],
        "lookaheadGroupLoads": loads,
    }
    (OUTPUT / "frontier-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"prefixes": len(prefixes), "groupsPerPolicy": GROUPS}))


if __name__ == "__main__":
    main()
