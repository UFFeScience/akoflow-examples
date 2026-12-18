"""Draw the workflow DAG and the measured one-slot timeline (run inside the workflow image)."""
import csv, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(sys.argv[1])
rows = list(csv.DictReader(open(root / "results/activity-timeline.csv")))
acts = ["prepare-datasets", "branch-kernel-rrr-vs-pcr", "branch-nystroem-scaling", "branch-linear-ridge-baseline", "branch-lorenz63-forecast-and-null", "aggregate-and-validate", "generate-gallery"]
colors = dict(zip(acts, ["#4477aa", "#222222", "#ee6677", "#228833", "#aa3377", "#8d99ae", "#ccbb44"]))
pos = {"prepare-datasets": (0, 1.5), "branch-kernel-rrr-vs-pcr": (1.6, 3.0), "branch-nystroem-scaling": (1.6, 2.0), "branch-linear-ridge-baseline": (1.6, 1.0), "branch-lorenz63-forecast-and-null": (1.6, 0.0),
       "aggregate-and-validate": (3.2, 1.5), "generate-gallery": (4.6, 1.5)}
edges = [("prepare-datasets", b) for b in acts[1:5]] + [(b, "aggregate-and-validate") for b in acts[1:5]] + [("aggregate-and-validate", "generate-gallery")]
fig, axes = plt.subplots(2, 1, figsize=(10, 7), gridspec_kw={"height_ratios": [1.6, 1]})
ax = axes[0]
for a, c in edges:
    ax.annotate("", xy=pos[c], xytext=pos[a], arrowprops=dict(arrowstyle="->", color="#777", lw=1, shrinkA=22, shrinkB=22))
for n, (x, y) in pos.items():
    ax.text(x, y, n, ha="center", va="center", fontsize=8, color="white", bbox=dict(boxstyle="round,pad=0.4", fc=colors[n], ec="none"))
ax.set_xlim(-0.8, 5.4); ax.set_ylim(-0.6, 3.6); ax.axis("off")
ax.set_title("Workflow DAG (4 independent branches: features, interpolation, Kernel PCA, tests + determinism)")
ax = axes[1]
for r in rows:
    s, f = float(r["start_s"]), float(r["finish_s"])
    ax.barh(0, f - s, left=s, color=colors[r["activity"]], edgecolor="white")
    ax.text((s + f) / 2, 0.45, r["activity"], rotation=35, fontsize=7, ha="left", va="bottom")
ax.set_yticks([0]); ax.set_yticklabels(["slot 0"]); ax.set_ylim(-0.5, 2.2)
ax.set_xlabel("seconds since run start (measured, 1-slot reference run)"); ax.grid(axis="x", alpha=.3)
ax.set_title("Measured 1-slot timeline (2-slot run not measured)")
fig.tight_layout(); fig.savefig(root / "assets/dag-and-slot-timeline.png", dpi=150)
