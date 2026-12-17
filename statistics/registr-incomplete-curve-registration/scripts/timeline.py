"""Draw the workflow DAG and the measured one-slot / two-slot timelines (run inside the workflow image)."""
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(sys.argv[1])
rows = list(csv.DictReader(open(root / "results/activity-timeline.csv")))
colors = {"simulate-functional-curves": "#4477aa", "register-complete-vs-incomplete": "#ee6677", "sweep-incompleteness-penalty": "#228833",
          "evaluate-aligned-null": "#ccbb44", "aggregate-and-validate": "#aa3377", "render-figures-and-gallery": "#66ccee"}
fig, axes = plt.subplots(2, 1, figsize=(10, 6.4), gridspec_kw={"height_ratios": [1.5, 1]})
ax = axes[0]
pos = {"simulate-functional-curves": (0, 1), "register-complete-vs-incomplete": (1, 2), "sweep-incompleteness-penalty": (1, 1), "evaluate-aligned-null": (1, 0),
       "aggregate-and-validate": (2, 1), "render-figures-and-gallery": (3, 1)}
edges = [("simulate-functional-curves", "register-complete-vs-incomplete"), ("simulate-functional-curves", "sweep-incompleteness-penalty"), ("simulate-functional-curves", "evaluate-aligned-null"),
         ("register-complete-vs-incomplete", "aggregate-and-validate"), ("sweep-incompleteness-penalty", "aggregate-and-validate"), ("evaluate-aligned-null", "aggregate-and-validate"),
         ("aggregate-and-validate", "render-figures-and-gallery")]
for a, b in edges:
    ax.annotate("", xy=pos[b], xytext=pos[a], arrowprops=dict(arrowstyle="->", color="#777777", lw=1.0,
                                                               shrinkA=26, shrinkB=26))
for name, (x, y) in pos.items():
    ax.text(x, y, name, ha="center", va="center", fontsize=9, color="white",
            bbox=dict(boxstyle="round,pad=0.5", fc=colors[name], ec="none"))
ax.set_xlim(-0.6, 3.6)
ax.set_ylim(-0.6, 2.6)
ax.axis("off")
ax.set_title("Workflow DAG: three independent branches after synthetic curve simulation")
for ax, profile, title in ((axes[1], "one-slot", "1 slot (reference; 2 slots not measured)"),):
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
    ax.set_xlim(0, max(float(r["finish_s"]) for r in sel) * 1.02)
fig.tight_layout()
fig.savefig(root / "assets/dag-and-slot-timeline.png", dpi=150)
fig.savefig(root / "outputs/dag-and-slot-timeline.png", dpi=150)
