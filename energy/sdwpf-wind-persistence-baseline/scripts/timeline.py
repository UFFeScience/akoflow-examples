"""Draw the workflow DAG and the measured one-slot / two-slot timelines (run inside the workflow image)."""
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(sys.argv[1])
rows = list(csv.DictReader(open(root / "results/activity-timeline.csv")))
colors = {"stage": "#4477aa", "forecast-constant": "#ee6677", "forecast-daily": "#228833", "fixtures": "#ccbb44", "score": "#aa3377", "aggregate": "#66ccee", "render": "#999999"}
fig, axes = plt.subplots(3, 1, figsize=(10, 8.4), gridspec_kw={"height_ratios": [1.5, 1, 1.4]})
ax = axes[0]
pos = {"stage": (0, 1), "forecast-constant": (1, 2), "forecast-daily": (1, 1), "fixtures": (1, 0), "score": (2, 1.5), "aggregate": (3, 1), "render": (4, 1)}
edges = [(a, b) for b, ds in {'stage': [], 'forecast-constant': ['stage'], 'forecast-daily': ['stage'], 'fixtures': ['stage'], 'score': ['stage', 'forecast-constant', 'forecast-daily'], 'aggregate': ['stage', 'forecast-constant', 'forecast-daily', 'fixtures', 'score'], 'render': ['stage', 'forecast-constant', 'forecast-daily', 'fixtures', 'score', 'aggregate']}.items() for a in ds]
for a, b in edges:
    ax.annotate("", xy=pos[b], xytext=pos[a], arrowprops=dict(arrowstyle="->", color="#777777", lw=1.0,
                                                               shrinkA=26, shrinkB=26))
for name, (x, y) in pos.items():
    ax.text(x, y, name, ha="center", va="center", fontsize=9, color="white",
            bbox=dict(boxstyle="round,pad=0.5", fc=colors[name], ec="none"))
ax.set_xlim(-0.6, 4.6)
ax.set_ylim(-0.6, 2.6)
ax.axis("off")
ax.set_title("Workflow DAG: three independent branches after staging")
for ax, profile, title in ((axes[1], "one-slot", "1 slot (reference)"), (axes[2], "two-slot", "2 slots")):
    sel = [r for r in rows if r["profile"] == profile]
    slots = sorted({r["slot"] for r in sel})
    for r in sel:
        y = slots.index(r["slot"])
        ax.barh(y, float(r["duration_s"]), left=float(r["start_s"]), color=colors[r["activity"]], edgecolor="white", height=0.6)
        ax.text(float(r["start_s"]) + float(r["duration_s"]) / 2, y, r["activity"].replace("-", "\n"), ha="center",
                va="center", fontsize=6, color="white")
    ax.set_yticks(range(len(slots)), [f"slot {s}" for s in slots])
    ax.set_xlabel("seconds since first activity start")
    ax.set_title(f"Measured timeline, {title}: makespan {max(float(r['finish_s']) for r in sel):.1f} s")
    ax.set_xlim(0, max(float(r['finish_s']) for r in rows) * 1.05)
fig.tight_layout()
fig.savefig(root / "assets/dag-and-slot-timeline.png", dpi=150)
fig.savefig(root / "outputs/dag-and-slot-timeline.png", dpi=150)
