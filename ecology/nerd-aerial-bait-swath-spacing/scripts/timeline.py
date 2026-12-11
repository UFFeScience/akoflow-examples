"""Draw the workflow DAG and the measured one-slot timeline (run inside the workflow image)."""
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(sys.argv[1])
rows = [r for r in csv.DictReader(open(root / "results/activity-timeline.csv")) if r["profile"] == "one-slot"]
colors = {"generate": "#4477aa", "solve-uniform": "#ee6677", "solve-triangular": "#228833", "solve-normal": "#ccbb44",
          "spacing-sweep": "#aa3377", "null-control": "#66ccee", "aggregate": "#999933", "render": "#882255"}
pos = {"generate": (0, 2.5), "solve-uniform": (1, 4.5), "solve-triangular": (1, 3.5), "solve-normal": (1, 2.5),
       "spacing-sweep": (1, 1.5), "null-control": (1, 0.5), "aggregate": (2, 2.5), "render": (3, 2.5)}
edges = [("generate", n) for n in ("solve-uniform", "solve-triangular", "solve-normal", "spacing-sweep", "null-control")]
edges += [(n, "aggregate") for n in ("solve-uniform", "solve-triangular", "solve-normal", "spacing-sweep", "null-control")]
edges += [("aggregate", "render")]
fig, axes = plt.subplots(2, 1, figsize=(10, 7.6), gridspec_kw={"height_ratios": [1.6, 1]})
ax = axes[0]
for a, b in edges:
    ax.annotate("", xy=pos[b], xytext=pos[a], arrowprops=dict(arrowstyle="->", color="#777777", lw=1.0, shrinkA=30, shrinkB=30))
for name, (x, y) in pos.items():
    ax.text(x, y, name, ha="center", va="center", fontsize=8, color="white", bbox=dict(boxstyle="round,pad=0.5", fc=colors[name], ec="none"))
ax.set_xlim(-0.6, 3.6)
ax.set_ylim(-0.3, 5.2)
ax.axis("off")
ax.set_title("Workflow DAG (nominal): five independent branches after generate")
ax = axes[1]
for r in rows:
    ax.barh(0, float(r["duration_s"]), left=float(r["start_s"]), color=colors[r["activity"]], edgecolor="white", height=0.6)
    ax.text(float(r["start_s"]) + float(r["duration_s"]) / 2, 0, r["activity"].replace("-", "\n"), ha="center", va="center", fontsize=5.5, color="white")
ax.set_yticks([0], ["slot 0"])
ax.set_xlabel("seconds since first activity start")
ax.set_title(f"Measured timeline, 1 slot: makespan {max(float(r['finish_s']) for r in rows):.1f} s (gaps are container preparation)")
fig.tight_layout()
fig.savefig(root / "assets/dag-and-slot-timeline.png", dpi=150)
fig.savefig(root / "outputs/dag-and-slot-timeline.png", dpi=150)
