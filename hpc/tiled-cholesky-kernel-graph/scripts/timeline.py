"""Draw measured one-slot / two-slot timelines colored by kernel operation (run inside the workflow image)."""
import csv, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
root = Path(sys.argv[1])
rows = list(csv.DictReader(open(root / "results/activity-timeline.csv")))
colors = {"generate": "#4477aa", "potrf": "#ee6677", "trsm": "#228833", "syrk": "#ccbb44", "gemm": "#aa3377", "gather": "#66ccee", "render": "#999999"}
fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
for ax, prof in zip(axes, ("one-slot", "two-slot")):
    r = [x for x in rows if x["profile"] == prof]
    for x in r:
        op = x["activity"].split("-")[0]
        ax.barh(int(x["slot"]), float(x["duration_s"]), left=float(x["start_s"]), color=colors[op], edgecolor="none", height=0.6)
    end = max(float(x["finish_s"]) for x in r)
    ax.set_yticks(sorted({int(x["slot"]) for x in r})); ax.set_ylabel("slot")
    ax.set_title(f"{prof}: makespan {end:.0f} s, 59 activities (bars are ~1.7 s kernels; gaps are scheduling and container start)")
axes[1].set_xlabel("seconds since run start")
axes[0].legend(handles=[plt.Rectangle((0,0),1,1,color=c) for c in colors.values()], labels=list(colors), ncol=7, loc="upper right", fontsize=8)
fig.tight_layout(); fig.savefig(root / "assets/measured-slot-timeline.png", dpi=150)
