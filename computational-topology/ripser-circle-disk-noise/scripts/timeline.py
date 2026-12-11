"""Draw the workflow DAG and the measured one-slot / two-slot timelines with scaling metrics (run inside the workflow image)."""
import csv, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
root = Path(sys.argv[1])
rows = list(csv.DictReader(open(root / "results/activity-timeline.csv")))
cols = {"prepare": "#4477aa", "reduce": "#aa3377", "report": "#999999"}
def color(name):
    if name in cols:
        return cols[name]
    return ({"circle": "#3b6ea8", "disk": "#b5442e"}.get(name.split("-")[1], "#999999") if name.startswith("ph-") else {"controls": "#ccbb44"}.get(name, "#999999"))
fig, axes = plt.subplots(3, 1, figsize=(10, 8.6), gridspec_kw={"height_ratios": [1.0, 1.4, 1.4]})
ax = axes[0]
for x, label, c in ((0, "prepare", "#4477aa"), (1, "128 x ph\n(2 shapes x 4 noise x 16)", "#3b6ea8"), (2, "reduce", "#aa3377"), (3, "report", "#999999")):
    ax.text(x, 0, label, ha="center", va="center", fontsize=9, color="white", bbox=dict(boxstyle="round,pad=0.5", fc=c, ec="none"))
for a in range(3):
    ax.annotate("", xy=(a + 0.62, 0), xytext=(a + 0.38, 0), arrowprops=dict(arrowstyle="->", color="#777777"))
ax.set_xlim(-0.6, 3.6); ax.set_ylim(-0.6, 0.6); ax.axis("off")
ax.set_title("Workflow DAG: prepare, 128 independent persistence activities, reduce, report")
for ax, profile, title in ((axes[1], "one-slot", "1 slot (reference)"), (axes[2], "two-slot", "2 slots")):
    sel = [r for r in rows if r["profile"] == profile]
    slots = sorted({r["slot"] for r in sel})
    for r in sel:
        y = slots.index(r["slot"])
        ax.barh(y, float(r["duration_s"]), left=float(r["start_s"]), color=color(r["activity"]), edgecolor="white", height=0.6, linewidth=0.3)
    ax.set_yticks(range(len(slots)), [f"slot {s}" for s in slots])
    ax.set_xlabel("seconds since first activity start")
    ax.set_title(f"Measured timeline, {title}: makespan {max(float(r['finish_s']) for r in sel):.1f} s")
    ax.set_xlim(0, max(float(r['finish_s']) for r in rows) * 1.03)
fig.tight_layout()
fig.savefig(root / "assets/dag-and-slot-timeline.png", dpi=150)
fig.savefig(root / "outputs/dag-and-slot-timeline.png", dpi=150)
