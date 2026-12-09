"""Compare measured Kodak curve points with the archived CompressAI run."""
import argparse
import csv
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("curves", type=Path)
args = parser.parse_args()
archive = Path(__file__).resolve().parents[1] / "reference"

with args.curves.open() as stream:
    measured = list(csv.DictReader(stream))

summary = {}
for codec in ("jpeg", "webp"):
    rows = sorted(
        (row for row in measured if row["codec"] == codec),
        key=lambda row: int(row["quality"]),
    )
    reference = json.loads((archive / f"{codec}.json").read_text())["results"]
    if [int(row["quality"]) for row in rows] != list(range(5, 96, 5)):
        raise ValueError(f"Incomplete quality grid: {codec}")
    triples = list(zip(rows, reference["bpp"], reference["psnr-rgb"], strict=True))
    summary[codec] = {
        "points": len(triples),
        "max_abs_psnr_difference_db": max(
            abs(float(row["mean_psnr_db"]) - psnr) for row, _, psnr in triples
        ),
        "max_relative_bpp_difference": max(
            abs(float(row["mean_bpp"]) / bpp - 1) for row, bpp, _ in triples
        ),
    }
print(json.dumps(summary, indent=2))
