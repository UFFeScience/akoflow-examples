#!/usr/bin/env python3
"""Run a small, hash-pinned TSPLIB exact-tour audit."""
import csv
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time
import urllib.request

ROOT = Path('/app')
BASE_URL = 'https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/tsp'
INSTANCES = {
    'att48': {'sha256': 'e09da8f5f976a755d5ac95dbc6b5c7e9f5e633813c944a0fe3c9e7b04bee268a', 'dimension': 48, 'type': 'ATT', 'optimum': 10628},
    'berlin52': {'sha256': '5bd7da24ec487b0d0bab1d68c423310297865d0770b31e79e6c99ef7b264b832', 'dimension': 52, 'type': 'EUC_2D', 'optimum': 7542},
    'gr48': {'sha256': '86a9a93881d9f64e9fec2df1a047aac45a61a40b34916cb56f50c278a151d9de', 'dimension': 48, 'type': 'EXPLICIT', 'format': 'LOWER_DIAG_ROW', 'optimum': 5046},
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def checked_download(name, record):
    url = f'{BASE_URL}/{name}.tsp.gz'
    request = urllib.request.Request(url, headers={'User-Agent': 'Akoflow-Community-Explorer/1.0'})
    with urllib.request.urlopen(request, timeout=60) as response:
        compressed = response.read()
    actual = sha256(compressed)
    if actual != record['sha256']:
        raise ValueError(f'{name} archive SHA-256 mismatch: {actual}')
    text = gzip.decompress(compressed).decode('ascii')
    return parse_instance(name, text, record), actual


def parse_instance(name, text, record):
    headers = {}
    section = None
    coords = []
    weights = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        upper = line.upper()
        if upper in ('NODE_COORD_SECTION', 'EDGE_WEIGHT_SECTION', 'EOF'):
            section = upper
            if upper == 'EOF':
                break
            continue
        if section == 'NODE_COORD_SECTION':
            fields = line.split()
            if len(fields) != 3:
                raise ValueError(f'{name}: malformed coordinate row {line!r}')
            coords.append([int(fields[0]), float(fields[1]), float(fields[2])])
        elif section == 'EDGE_WEIGHT_SECTION':
            weights.extend(int(x) for x in line.split())
        else:
            if ':' in line:
                key, value = line.split(':', 1)
            else:
                fields = line.split(None, 1)
                if len(fields) != 2:
                    continue
                key, value = fields
            headers[key.strip().upper()] = value.strip()

    n = int(headers.get('DIMENSION', 0))
    kind = headers.get('EDGE_WEIGHT_TYPE', '').upper()
    if n != record['dimension'] or kind != record['type']:
        raise ValueError(f'{name}: unexpected dimension or edge-weight type: {n}/{kind}')
    matrix = [[0] * n for _ in range(n)]
    node_ids = list(range(1, n + 1))
    xy = None
    if kind in ('ATT', 'EUC_2D'):
        if len(coords) != n:
            raise ValueError(f'{name}: expected {n} coordinate rows, found {len(coords)}')
        coord_by_id = {row[0]: (row[1], row[2]) for row in coords}
        if sorted(coord_by_id) != node_ids:
            raise ValueError(f'{name}: coordinate node IDs are incomplete or duplicated')
        xy = [[coord_by_id[node][0], coord_by_id[node][1]] for node in node_ids]
        for i in range(n):
            for j in range(i + 1, n):
                dx = xy[i][0] - xy[j][0]
                dy = xy[i][1] - xy[j][1]
                if kind == 'EUC_2D':
                    distance = int(math.floor(math.sqrt(dx * dx + dy * dy) + 0.5))
                else:
                    rij = math.sqrt((dx * dx + dy * dy) / 10.0)
                    tij = int(rij)
                    distance = tij + 1 if tij < rij else tij
                matrix[i][j] = matrix[j][i] = distance
    elif kind == 'EXPLICIT':
        if headers.get('EDGE_WEIGHT_FORMAT', '').upper() != record['format']:
            raise ValueError(f'{name}: unexpected EDGE_WEIGHT_FORMAT')
        if len(weights) != n * (n + 1) // 2:
            raise ValueError(f'{name}: malformed lower-triangular matrix')
        k = 0
        for i in range(n):
            for j in range(i + 1):
                matrix[i][j] = matrix[j][i] = weights[k]
                k += 1
    else:
        raise ValueError(f'{name}: unsupported EDGE_WEIGHT_TYPE {kind}')

    if any(matrix[i][i] != 0 for i in range(n)) or any(matrix[i][j] != matrix[j][i] for i in range(n) for j in range(n)):
        raise ValueError(f'{name}: matrix is not symmetric with a zero diagonal')
    if any(matrix[i][j] <= 0 for i in range(n) for j in range(n) if i != j):
        raise ValueError(f'{name}: non-positive off-diagonal edge weight')
    canonical = json.dumps({'nodeIds': node_ids, 'matrix': matrix}, separators=(',', ':'), sort_keys=True).encode()
    return {'name': name, 'dimension': n, 'edgeWeightType': kind,
            'edgeWeightFormat': headers.get('EDGE_WEIGHT_FORMAT'), 'nodeIds': node_ids,
            'coordinates': xy, 'matrix': matrix, 'matrixSha256': sha256(canonical),
            'sourceComment': headers.get('COMMENT', '')}


def acquire(output):
    output.mkdir(parents=True, exist_ok=True)
    entries = {}
    for name, record in INSTANCES.items():
        parsed, archive_sha = checked_download(name, record)
        parsed['archiveSha256'] = archive_sha
        parsed['sourceUrl'] = f'{BASE_URL}/{name}.tsp.gz'
        parsed['publishedOptimumForValidation'] = record['optimum']
        entries[name] = parsed
        print(f'verified {name}: {record["dimension"]} nodes; SHA-256 {archive_sha}', flush=True)
    (output / 'prepared-instances.json').write_text(json.dumps({
        'schemaVersion': 1,
        'source': 'TSPLIB95 official Heidelberg instance archive',
        'redistribution': 'Original .tsp.gz files are fetched at run time and are not retained in source or build context.',
        'instances': entries,
    }, indent=2, sort_keys=True) + '\n')


def connected_components(n, edges):
    adjacency = [[] for _ in range(n)]
    for i, j in edges:
        adjacency[i].append(j)
        adjacency[j].append(i)
    components = []
    seen = set()
    for start in range(n):
        if start in seen:
            continue
        stack = [start]
        seen.add(start)
        component = []
        while stack:
            node = stack.pop()
            component.append(node)
            for nxt in adjacency[node]:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        components.append(sorted(component))
    return components


def build_constraints(np, coo_matrix, LinearConstraint, n, edges, cuts):
    rows, cols, values = [], [], []
    lower = [2.0] * n
    upper = [2.0] * n
    for col, (i, j) in enumerate(edges):
        rows.extend((i, j))
        cols.extend((col, col))
        values.extend((1.0, 1.0))
    for cut_index, subset in enumerate(cuts):
        row = n + cut_index
        members = set(subset)
        for col, (i, j) in enumerate(edges):
            if i in members and j in members:
                rows.append(row)
                cols.append(col)
                values.append(1.0)
        lower.append(-np.inf)
        upper.append(float(len(subset) - 1))
    matrix = coo_matrix((values, (rows, cols)), shape=(n + len(cuts), len(edges))).tocsc()
    return LinearConstraint(matrix, np.asarray(lower), np.asarray(upper))


def extract_route(n, chosen_edges):
    adjacency = [[] for _ in range(n)]
    for i, j in chosen_edges:
        adjacency[i].append(j)
        adjacency[j].append(i)
    if any(len(row) != 2 for row in adjacency):
        raise ValueError('solver result does not have degree two at every node')
    route = [0]
    previous = None
    current = 0
    while True:
        options = sorted(x for x in adjacency[current] if x != previous)
        nxt = options[0]
        if nxt == route[0]:
            break
        if nxt in route:
            raise ValueError('solver result contains a premature cycle')
        route.append(nxt)
        previous, current = current, nxt
    if len(route) != n:
        raise ValueError(f'tour contains {len(route)} of {n} nodes')
    return route


def solve(name, output):
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix
    import numpy as np

    output.mkdir(parents=True, exist_ok=True)
    prepared = json.loads((output / 'prepared-instances.json').read_text())
    instance = prepared['instances'][name]
    n = instance['dimension']
    cost = np.asarray(instance['matrix'], dtype=np.int64)
    edges = [(i, j) for i in range(n) for j in range(i + 1, n)]
    objective = np.asarray([cost[i, j] for i, j in edges], dtype=np.float64)
    cuts = []
    cut_keys = set()
    start = time.monotonic()
    result = None
    components = []
    max_rounds = 200
    time_limit_seconds = 180.0
    for round_index in range(1, max_rounds + 1):
        remaining = time_limit_seconds - (time.monotonic() - start)
        if remaining <= 0:
            break
        constraints = build_constraints(np, coo_matrix, LinearConstraint, n, edges, cuts)
        result = milp(objective, integrality=np.ones(len(edges), dtype=np.uint8),
                      bounds=Bounds(np.zeros(len(edges)), np.ones(len(edges))),
                      constraints=constraints,
                      options={'presolve': True, 'time_limit': remaining, 'mip_rel_gap': 0.0})
        if result.x is None:
            break
        chosen = [edge for edge, value in zip(edges, result.x) if value > 0.5]
        components = connected_components(n, chosen)
        if len(components) == 1 and len(chosen) == n:
            break
        added = 0
        for subset in components:
            if len(subset) == n:
                continue
            key = tuple(subset)
            if key not in cut_keys:
                cut_keys.add(key)
                cuts.append(subset)
                added += 1
        if added == 0:
            raise RuntimeError('subtour loop made no progress')
    elapsed = time.monotonic() - start
    if result is None or result.x is None:
        record = {'instance': name, 'solverStatus': 'no-incumbent', 'optimal': False,
                  'solverMessage': None if result is None else str(result.message),
                  'rounds': 0 if result is None else round_index, 'subtourCuts': len(cuts),
                  'elapsedSeconds': elapsed}
    else:
        selected = [edge for edge, value in zip(edges, result.x) if value > 0.5]
        components = connected_components(n, selected)
        route = extract_route(n, selected) if len(components) == 1 and len(selected) == n else None
        route_ids = None if route is None else [instance['nodeIds'][i] for i in route]
        if route is None:
            objective_value = None
            route_checks = {'singleHamiltonianCycle': False}
        else:
            edge_pairs = [(route[k], route[(k + 1) % n]) for k in range(n)]
            recomputed = sum(int(cost[i, j]) for i, j in edge_pairs)
            objective_value = int(round(recomputed))
            route_checks = {
                'singleHamiltonianCycle': len(set(route_ids)) == n and len(route_ids) == n,
                'allNodesOnce': len(set(route_ids)) == n,
                'returnEdgeIncluded': True,
                'recomputedObjective': objective_value,
                'objectiveMatchesSolver': abs(float(result.fun) - recomputed) < 1e-6,
            }
        dual = None if result.mip_dual_bound is None else float(result.mip_dual_bound)
        optimal = bool(result.status == 0 and route is not None and dual is not None
                       and abs(float(objective_value) - dual) <= 1e-6)
        record = {
            'instance': name, 'dimension': n, 'edgeWeightType': instance['edgeWeightType'],
            'matrixSha256': instance['matrixSha256'], 'archiveSha256': instance['archiveSha256'],
            'solver': 'SciPy milp / HiGHS', 'solverStatus': str(result.message),
            'solverStatusCode': int(result.status), 'optimal': optimal,
            'objective': objective_value, 'dualBound': dual,
            'absoluteOptimalityGap': None if dual is None or objective_value is None else abs(objective_value - dual),
            'publishedOptimum': int(instance['publishedOptimumForValidation']),
            'publishedOptimumMatched': objective_value == int(instance['publishedOptimumForValidation']),
            'routeNodeIds': route_ids, 'routeChecks': route_checks,
            'rounds': round_index, 'subtourCuts': len(cuts),
            'solverNodes': getattr(result, 'mip_node_count', None),
            'solverGap': getattr(result, 'mip_gap', None), 'elapsedSeconds': elapsed,
            'allSubtourComponents': components,
        }
    (output / f'{name}-solution.json').write_text(json.dumps(record, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'instance': name, 'optimal': record['optimal'], 'objective': record.get('objective'),
                      'publishedOptimumMatched': record.get('publishedOptimumMatched'),
                      'rounds': record['rounds'], 'subtourCuts': record['subtourCuts'],
                      'elapsedSeconds': round(elapsed, 3)}, sort_keys=True), flush=True)


def aggregate(output):
    records = [json.loads((output / f'{name}-solution.json').read_text()) for name in INSTANCES]
    passed = all(row.get('optimal') and row.get('publishedOptimumMatched')
                 and row.get('absoluteOptimalityGap') == 0 and row.get('routeChecks', {}).get('returnEdgeIncluded')
                 for row in records)
    summary = {'source': 'TSPLIB95; official instance files fetched at runtime by SHA-256',
               'solver': 'SciPy 1.18.1 milp using HiGHS', 'passed': bool(passed),
               'instanceCount': len(records), 'results': records}
    (output / 'summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
    with (output / 'tour-results.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['instance', 'dimension', 'edgeWeightType', 'objective',
            'publishedOptimum', 'dualBound', 'absoluteOptimalityGap', 'rounds', 'subtourCuts', 'elapsedSeconds',
            'solverNodes', 'solverGap', 'optimal', 'publishedOptimumMatched'])
        writer.writeheader()
        for row in records:
            writer.writerow({key: row.get(key) for key in writer.fieldnames})
    try:
        import matplotlib.pyplot as plt
        labels = [row['instance'] for row in records]
        values = [row.get('objective') or 0 for row in records]
        fig, ax = plt.subplots(figsize=(8.4, 4.8), layout='constrained')
        bars = ax.bar(labels, values, color=['#3973ac', '#4c956c', '#d07b36'])
        ax.set_title('TSPLIB exact-tour objectives')
        ax.set_ylabel('Published integer tour cost')
        ax.grid(axis='y', alpha=0.25)
        for bar, row in zip(bars, records):
            label = f"{row.get('objective')}" if row.get('objective') is not None else 'no tour'
            ax.annotate(label, (bar.get_x() + bar.get_width()/2, bar.get_height()),
                        xytext=(0, 5), textcoords='offset points', ha='center')
        fig.savefig(output / 'tsplib-optima.png', dpi=160)
        plt.close(fig)
    except Exception as error:
        raise RuntimeError(f'could not render the result figure: {error}') from error
    print(json.dumps({'passed': passed, 'results': [{'instance': r['instance'], 'objective': r.get('objective'),
          'optimal': r.get('optimal'), 'matched': r.get('publishedOptimumMatched')} for r in records]}, sort_keys=True), flush=True)


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit('usage: workflow.py acquire|solve|aggregate OUTPUT [INSTANCE]')
    command, output = sys.argv[1], Path(sys.argv[2]).resolve()
    if command == 'acquire': acquire(output)
    elif command == 'solve' and len(sys.argv) == 4: solve(sys.argv[3], output)
    elif command == 'aggregate': aggregate(output)
    else: raise SystemExit('invalid command')
