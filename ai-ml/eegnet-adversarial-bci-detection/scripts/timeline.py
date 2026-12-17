"""Draw the workflow DAG and the measured one-slot timeline (run inside the workflow image)."""
import csv, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(sys.argv[1])
rows = list(csv.DictReader(open(root / "results/activity-timeline.csv")))
acts = ["prepare-data", "train-eegnet", "branch-fgsm", "branch-pgd", "branch-deepfool", "branch-cw", "aggregate-and-report"]
colors = dict(zip(acts, ["#4477aa", "#aa3377", "#228833", "#ccbb44", "#66ccee", "#ee6677", "#999999"]))
pos = {"prepare-data": (0, 1.5), "train-eegnet": (1, 1.5), "branch-fgsm": (2.2, 3), "branch-pgd": (2.2, 2),
       "branch-deepfool": (2.2, 1), "branch-cw": (2.2, 0), "aggregate-and-report": (3.4, 1.5)}
fig, axes = plt.subplots(2, 1, figsize=(10, 7), gridspec_kw={"height_ratios": [1.6, 1]})
ax = axes[0]
edges = [("prepare-data", "train-eegnet")] + [(a, b) for b in acts[2:6] for a in ("train-eegnet",)] + [(b, "aggregate-and-report") for b in acts[2:6]]
for a, c in edges:
    ax.annotate("", xy=pos[c], xytext=pos[a], arrowprops=dict(arrowstyle="->", color="#777", lw=1, shrinkA=28, shrinkB=28))
for n, (x, y) in pos.items():
    ax.text(x, y, n, ha="center", va="center", fontsize=7, color="white", bbox=dict(boxstyle="round,pad=0.4", fc=colors[n], ec="none"))
ax.set_xlim(-0.7, 4.1); ax.set_ylim(-0.6, 3.6); ax.axis("off"); ax.set_title("Workflow DAG (4 independent attack + detection branches)")
ax = axes[1]
for r in rows:
    s, f = float(r["start_s"]), float(r["finish_s"])
    ax.barh(0, f - s, left=s, color=colors[r["activity"]], edgecolor="white")
    ax.text((s + f) / 2, 0.45, r["activity"], rotation=35, fontsize=7, ha="left", va="bottom")
ax.set_yticks([0]); ax.set_yticklabels(["slot 0"]); ax.set_ylim(-0.5, 2.2)
ax.set_xlabel("seconds since run start (measured, 1-slot reference run)"); ax.grid(axis="x", alpha=.3)
ax.set_title("Measured 1-slot timeline (2-slot run not measured)")
fig.tight_layout(); fig.savefig(root / "assets/dag-and-slot-timeline.png", dpi=150)
