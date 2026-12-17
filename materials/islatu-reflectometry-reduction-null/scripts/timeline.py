"""Draw the workflow DAG and the measured one-slot timeline (run inside the workflow image)."""
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(sys.argv[1])
rows = list(csv.DictReader(open(root / "results/activity-timeline.csv")))
colors = {"generate-scans": "#4477aa", "clean-reduction": "#ee6677", "footprint-noise-sweep": "#228833",
          "background-null": "#ccbb44", "aggregate": "#aa3377", "render": "#66ccee"}
fig, axes = plt.subplots(2, 1, figsize=(10, 6.2), gridspec_kw={"height_ratios": [1.5, 1]})
ax = axes[0]
pos = {"generate-scans": (0, 1), "clean-reduction": (1, 2), "footprint-noise-sweep": (1, 1), "background-null": (1, 0),
       "aggregate": (2, 1), "render": (3, 1)}
edges = [("generate-scans", "clean-reduction"), ("generate-scans", "footprint-noise-sweep"), ("generate-scans", "background-null"),
         ("clean-reduction", "aggregate"), ("footprint-noise-sweep", "aggregate"), ("background-null", "aggregate"),
         ("aggregate", "render"), ("clean-reduction", "render"), ("footprint-noise-sweep", "render"), ("background-null", "render")]
for a, b in edges:
    ax.annotate("", xy=pos[b], xytext=pos[a], arrowprops=dict(arrowstyle="->", color="#777777", lw=1.0,
                                                               shrinkA=26, shrinkB=26))
for name, (x, y) in pos.items():
    ax.text(x, y, name, ha="center", va="center", fontsize=9, color="white",
            bbox=dict(boxstyle="round,pad=0.5", fc=colors[name], ec="none"))
ax.set_xlim(-0.6, 3.6)
ax.set_ylim(-0.6, 2.6)
ax.axis("off")
ax.set_title("Workflow DAG: three independent branches after the synthetic scans")
for ax, profile, title in ((axes[1], "one-slot", "1 slot (reference)"),):
    sel = [r for r in rows if r["profile"] == profile]
    slots = sorted({r["slot"] for r in sel})
    for r in sel:
        y = slots.index(r["slot"])
        ax.barh(y, float(r["duration_s"]), left=float(r["start_s"]), color=colors[r["activity"]], edgecolor="white", height=0.6)
        if float(r["duration_s"]) < 30:
            continue  # short bars are identified by the colours of the DAG above
        ax.text(float(r["start_s"]) + float(r["duration_s"]) / 2, y, r["activity"].replace("-", "\n"), ha="center",
                va="center", fontsize=6, color="white")
    ax.set_yticks(range(len(slots)), [f"slot {s}" for s in slots])
    ax.set_xlabel("seconds since first activity start")
    ax.set_title(f"Measured timeline, {title}: makespan {max(float(r['finish_s']) for r in sel):.1f} s")
fig.tight_layout()
fig.savefig(root / "assets/dag-and-slot-timeline.png", dpi=150)
fig.savefig(root / "outputs/dag-and-slot-timeline.png", dpi=150)
