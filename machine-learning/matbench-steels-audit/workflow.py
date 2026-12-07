#!/usr/bin/env python3
"""Replay the five archived Matbench Steels folds using canonical task IDs."""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import struct
import sys
import time
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(sys.argv[2] if len(sys.argv) > 2 else ".")
COMMIT = "fab9b918191fc7b904f6b79042fd378387e3ba48"
URLS = {
    "dataset": "https://ml.materialsproject.org/projects/matbench_steels.json.gz",
    "folds": f"https://raw.githubusercontent.com/materialsproject/matbench/{COMMIT}/matbench/matbench_v0.1_validation.json",
    "predictions": f"https://raw.githubusercontent.com/materialsproject/matbench/{COMMIT}/benchmarks/matbench_v0.1_automatminer_expressv2020/results.json.gz",
}
SHA256 = {
    "dataset": "473bc4957b2ea5e6465aef84bc29bb48ac34db27d69ea4ec5f508745c6fae252",
    "folds": "94c17bc3dac32c67d33d69289927a5fec174497e74bbc47293e23d3d147e9a6d",
    "predictions": "5183c48af21875f9cba5e8b46e153ef74d22ae0a012bfadfe1203173da2f7f76",
}
REFERENCE = [109.3058236554, 80.4188148148, 83.5360134952, 98.7186155914, 115.4850951360]
COUNTS = [63, 63, 62, 62, 62]


def fetch(name: str) -> bytes:
    request = urllib.request.Request(URLS[name], headers={"User-Agent": "Akoflow-Community-Explorer/1.0"})
    with urllib.request.urlopen(request, timeout=90) as response:
        data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SHA256[name]:
        raise ValueError(f"{name} SHA-256 mismatch: {digest}")
    return data


def load_json(data: bytes, compressed: bool):
    return json.loads(gzip.decompress(data) if compressed else data)


def load_source_values():
    raw_dataset = fetch("dataset")
    raw_predictions = fetch("predictions")
    dataset = load_json(raw_dataset, True)
    prediction_archive = load_json(raw_predictions, True)
    if dataset.get("columns") != ["composition", "yield strength"] or len(dataset.get("data", [])) != 312:
        raise ValueError("unexpected steel table schema or row count")
    targets = {}
    for row_index, row in zip(dataset["index"], dataset["data"]):
        if len(row) != 2 or not math.isfinite(float(row[1])):
            raise ValueError(f"nonfinite or malformed target at row {row_index}")
        # The pinned Matbench loader exposes its 0-based dataframe positions
        # as the 1-based IDs mb-steels-001 through mb-steels-312.
        key = f"mb-steels-{int(row_index) + 1:03d}"
        if key in targets:
            raise ValueError(f"duplicate canonical row ID {key}")
        targets[key] = float(row[1])
    predictions = prediction_archive["tasks"]["matbench_steels"]["results"]
    return targets, predictions


def load_and_validate_inputs():
    targets, predictions = load_source_values()
    raw_folds = fetch("folds")
    fold_archive = load_json(raw_folds, False)
    folds = fold_archive["splits"]["matbench_steels"]
    all_test_ids = []
    compact_folds = {}
    compact_predictions = {}
    for i in range(5):
        key = f"fold_{i}"
        split = folds[key]
        train = split["train"]
        test = split["test"]
        if len(test) != COUNTS[i] or set(train) & set(test):
            raise ValueError(f"fold {i} count or train/test disjointness failure")
        pred = predictions[key]["data"]
        if set(pred) != set(test):
            raise ValueError(f"fold {i} prediction IDs differ from canonical test IDs")
        if not all(math.isfinite(float(value)) for value in pred.values()):
            raise ValueError(f"fold {i} contains a nonfinite prediction")
        if not set(train + test) <= targets.keys():
            raise ValueError(f"fold {i} includes IDs missing from the dataset")
        compact_folds[key] = {"train": train, "test": test}
        compact_predictions[key] = {item: float(pred[item]) for item in test}
        all_test_ids.extend(test)
    if len(all_test_ids) != 312 or len(set(all_test_ids)) != 312 or set(all_test_ids) != set(targets):
        raise ValueError("test folds do not partition all 312 canonical IDs exactly once")
    return targets, compact_folds, compact_predictions


def acquire() -> None:
    started = time.perf_counter()
    targets, folds, _ = load_and_validate_inputs()
    data_dir = ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "canonical-folds.json").write_text(json.dumps(folds, sort_keys=True, separators=(",", ":")) + "\n")
    print(json.dumps({"validatedRows": len(targets), "foldTestCounts": [len(folds[f"fold_{i}"]["test"]) for i in range(5)],
                      "canonicalPartition": True, "sourceHashes": SHA256,
                      "onlyPublicFoldAssignmentsWrittenToWorkspace": True,
                      "elapsedSeconds": time.perf_counter() - started}, sort_keys=True))


def score(fold_index: int) -> dict:
    key = f"fold_{fold_index}"
    targets, all_predictions = load_source_values()
    folds = json.loads((ROOT / "data/canonical-folds.json").read_text())[key]
    predictions = all_predictions[key]["data"]
    if set(predictions) != set(folds["test"]):
        raise ValueError(f"fold {fold_index} prediction IDs differ from canonical test IDs")
    if not set(folds["train"] + folds["test"]) <= targets.keys():
        raise ValueError(f"fold {fold_index} contains IDs missing from the dataset")
    test = folds["test"]
    train = folds["train"]
    if len(test) != COUNTS[fold_index] or len(predictions) != len(test):
        raise ValueError(f"fold {fold_index} coverage mismatch")
    errors = [abs(predictions[item] - targets[item]) for item in test]
    train_targets = sorted(targets[item] for item in train)
    middle = len(train_targets) // 2
    baseline = train_targets[middle] if len(train_targets) % 2 else (train_targets[middle - 1] + train_targets[middle]) / 2
    baseline_errors = [abs(baseline - targets[item]) for item in test]
    perturb_id = test[0]
    perturbed_targets = dict(targets)
    perturb_direction = 1.0 if predictions[perturb_id] >= targets[perturb_id] else -1.0
    perturbed_targets[perturb_id] += perturb_direction
    perturbed_train = sorted(perturbed_targets[item] for item in train)
    perturb_middle = len(perturbed_train) // 2
    perturbed_baseline = perturbed_train[perturb_middle] if len(perturbed_train) % 2 else (perturbed_train[perturb_middle - 1] + perturbed_train[perturb_middle]) / 2
    perturbed_errors = [abs(predictions[item] - perturbed_targets[item]) for item in test]
    perturb_mae = math.fsum(perturbed_errors) / len(perturbed_errors)
    result = {
        "fold": fold_index,
        "count": len(test),
        "absoluteErrorSumMPa": math.fsum(errors),
        "maeMPa": math.fsum(errors) / len(errors),
        "archivedMaeMPa": REFERENCE[fold_index],
        "absoluteDifferenceFromArchiveMPa": abs(math.fsum(errors) / len(errors) - REFERENCE[fold_index]),
        "trainingMedianBaselineMPa": baseline,
        "trainingMedianBaselineMaeMPa": math.fsum(baseline_errors) / len(baseline_errors),
        "perturbationControl": {
            "targetId": perturb_id,
            "deltaTargetMPa": perturb_direction,
            "maeChangeMPa": perturb_mae - (math.fsum(errors) / len(errors)),
            "trainingMedianUnchanged": perturbed_baseline == baseline,
        },
    }
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    (out / f"fold-{fold_index}.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))
    return result


def png_chart(path: Path, rows: list[dict]) -> None:
    # Small dependency-free PNG: grouped bars for recomputed and archived fold MAE.
    width, height = 900, 520
    bg = (255, 255, 255)
    pixels = bytearray(bg * (width * height))

    def put(x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            j = (y * width + x) * 3
            pixels[j:j + 3] = bytes(color)

    def line(x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
        dx, sx = abs(x1 - x0), 1 if x0 < x1 else -1
        dy, sy = -abs(y1 - y0), 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            put(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy; x0 += sx
            if e2 <= dx:
                err += dx; y0 += sy

    glyphs = {
        "A":"01110/10001/10001/11111/10001/10001/10001", "B":"11110/10001/10001/11110/10001/10001/11110",
        "C":"01111/10000/10000/10000/10000/10000/01111", "D":"11110/10001/10001/10001/10001/10001/11110",
        "E":"11111/10000/10000/11110/10000/10000/11111", "F":"11111/10000/10000/11110/10000/10000/10000",
        "G":"01111/10000/10000/10111/10001/10001/01111", "H":"10001/10001/10001/11111/10001/10001/10001",
        "I":"11111/00100/00100/00100/00100/00100/11111", "L":"10000/10000/10000/10000/10000/10000/11111",
        "M":"10001/11011/10101/10101/10001/10001/10001", "N":"10001/11001/10101/10011/10001/10001/10001",
        "O":"01110/10001/10001/10001/10001/10001/01110", "P":"11110/10001/10001/11110/10000/10000/10000",
        "R":"11110/10001/10001/11110/10100/10010/10001", "S":"01111/10000/10000/01110/00001/00001/11110",
        "T":"11111/00100/00100/00100/00100/00100/00100", "U":"10001/10001/10001/10001/10001/10001/01110",
        "V":"10001/10001/10001/10001/10001/01010/00100", "W":"10001/10001/10001/10101/10101/10101/01010",
        "Y":"10001/10001/01010/00100/00100/00100/00100",
        "0":"01110/10001/10011/10101/11001/10001/01110", "1":"00100/01100/00100/00100/00100/00100/01110",
        "2":"01110/10001/00001/00010/00100/01000/11111", "3":"11110/00001/00001/01110/00001/00001/11110",
        "4":"00010/00110/01010/10010/11111/00010/00010", "5":"11111/10000/10000/11110/00001/00001/11110",
        "6":"01110/10000/10000/11110/10001/10001/01110", "7":"11111/00001/00010/00100/01000/01000/01000",
        "8":"01110/10001/10001/01110/10001/10001/01110", "9":"01110/10001/10001/01111/00001/00001/01110",
        " ":"00000/00000/00000/00000/00000/00000/00000", "-":"00000/00000/00000/11111/00000/00000/00000",
        "(":"00010/00100/01000/01000/01000/00100/00010", ")":"01000/00100/00010/00010/00010/00100/01000",
    }

    def draw_text(value: str, x: int, y: int, color: tuple[int, int, int], scale: int = 2) -> None:
        cursor = x
        for char in value.upper():
            pattern = glyphs.get(char, glyphs[" "]).split("/")
            for gy, row in enumerate(pattern):
                for gx, bit in enumerate(row):
                    if bit == "1":
                        for sy in range(scale):
                            for sx in range(scale):
                                put(cursor + gx * scale + sx, y + gy * scale + sy, color)
            cursor += 6 * scale

    left, right, top, bottom = 90, 850, 45, 430
    ymax = max(max(r["maeMPa"], r["archivedMaeMPa"]) for r in rows) * 1.18
    axis = (55, 65, 81)
    grid = (226, 232, 240)
    for tick in range(0, 7):
        y = bottom - tick * (bottom - top) // 6
        line(left, y, right, y, grid)
        draw_text(str(round(tick * ymax / 6)), 35, y - 7, axis, 1)
    line(left, top, left, bottom, axis); line(left, bottom, right, bottom, axis)
    blue, pale = (29, 78, 216), (147, 197, 253)
    draw_text("MATBENCH STEELS MAE BY FOLD", 220, 14, axis, 2)
    draw_text("MAE (MPA)", left, 47, axis, 1)
    line(565, 51, 583, 51, pale); draw_text("ARCHIVE", 590, 47, axis, 1)
    line(690, 51, 708, 51, blue); draw_text("REPLAY", 715, 47, axis, 1)
    group_w = (right - left) // 5
    bar_w = 34
    for i, row in enumerate(rows):
        cx = left + group_w * i + group_w // 2
        for offset, value, color in [(-bar_w // 2 - 2, row["archivedMaeMPa"], pale), (2, row["maeMPa"], blue)]:
            x0 = cx + offset
            y1 = bottom - round(value / ymax * (bottom - top))
            for x in range(x0, x0 + bar_w):
                line(x, y1, x, bottom - 1, color)
        draw_text(str(i), cx - 3, bottom + 14, axis, 2)
    draw_text("FOLD", 435, 475, axis, 2)
    # PNG encoding, RGB, no interlace.
    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xffffffff)
    scanlines = b"".join(b"\x00" + pixels[y * width * 3:(y + 1) * width * 3] for y in range(height))
    payload = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(scanlines, 9)) + chunk(b"IEND", b"")
    path.write_bytes(payload)


def aggregate() -> None:
    rows = [json.loads((ROOT / "outputs" / f"fold-{i}.json").read_text()) for i in range(5)]
    values = [row["maeMPa"] for row in rows]
    counts = [row["count"] for row in rows]
    equal_weight_mean = math.fsum(values) / 5
    pooled = math.fsum(row["absoluteErrorSumMPa"] for row in rows) / sum(counts)
    # Perturbation control: a +1 MPa held-out target perturbation changes its
    # absolute error locally by a finite nonzero amount and cannot alter train data.
    perturbation = rows[0]["perturbationControl"]
    archive_diffs = [abs(values[i] - REFERENCE[i]) for i in range(5)]
    perturbation_passed = perturbation["trainingMedianUnchanged"] and perturbation["maeChangeMPa"] != 0
    passed = (all(diff <= 1e-6 for diff in archive_diffs)
              and abs(equal_weight_mean - 97.4928725386) <= 1e-6
              and perturbation_passed)
    result = {
        "folds": rows,
        "foldCount": len(rows),
        "recordCount": sum(counts),
        "equalWeightMeanMaeMPa": equal_weight_mean,
        "pooledRecordMaeMPa": pooled,
        "publishedEqualWeightMeanMaeMPa": 97.4928725386,
        "maxFoldAbsoluteDifferenceFromArchiveMPa": max(archive_diffs),
        "heldOutTargetPerturbationControl": {**perturbation,
                                              "passed": perturbation_passed},
        "passed": passed,
    }
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    (out / "summary.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    png_chart(out / "fold-mae.png", rows)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "acquire": acquire()
    elif action == "score": score(int(sys.argv[3]))
    elif action == "aggregate": aggregate()
    else: raise SystemExit(f"unknown action: {action}")
