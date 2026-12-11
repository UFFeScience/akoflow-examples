"""Draw figures from the result tables and re-emit every result file in one archive (run in the workflow image)."""
import csv
import gzip
import io
import os
import tarfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def read(name):
    with open(locate(name), newline="") as handle:
        return list(csv.DictReader(handle))


summ = read("undersampled-summary.csv")
uni = read("uniform-scaling.csv")
deg = read("degenerate-null.csv")
names = list(dict.fromkeys(r["estimator"] for r in summ))
colors = dict(zip(names, ["#000000", "#4477aa", "#ee6677", "#228833", "#ccbb44", "#aa3377", "#66ccee"]))
htrue = float(summ[0]["true_h_bits"])

fig, ax = plt.subplots(1, 2, figsize=(11, 4.4))
for n in names:
    rows = sorted((r for r in summ if r["estimator"] == n), key=lambda r: float(r["n_over_k"]))
    ax[0].plot([float(r["n_over_k"]) for r in rows], [float(r["mean_h_bits"]) for r in rows], "o-", color=colors[n], label=n, ms=4)
    ax[1].plot([float(r["n_over_k"]) for r in rows], [float(r["abs_bias_bits"]) for r in rows], "o-", color=colors[n], label=n, ms=4)
ax[0].axhline(htrue, color="k", ls="--", lw=0.8)
ax[0].text(0.55, htrue + 0.03, f"true H = {htrue:.3f} bits", fontsize=8)
for a, t in zip(ax, ("Mean estimate (20 replicates)", "Absolute bias")):
    a.set_xscale("log")
    a.set_xlabel("N / K (samples per symbol)")
    a.set_title(t)
ax[0].set_ylabel("entropy (bits)")
ax[1].set_yscale("log")
ax[1].legend(fontsize=7)
fig.tight_layout()
fig.savefig(OUT / "undersampled-bias-curves.png", dpi=140)

fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
for n in names:
    rows = sorted((r for r in uni if r["estimator"] == n and r["status"] == "ok"), key=lambda r: int(r["k"]))
    ax[0].plot([int(r["k"]) for r in rows], [float(r["h_bits"]) for r in rows], "o-", color=colors[n], label=n, ms=4)
    ax[1].plot([int(r["k"]) for r in rows], [float(r["rel_error_percent"]) for r in rows], "o-", color=colors[n], ms=4)
ks = [4, 16, 64, 256]
ax[0].plot(ks, [__import__("math").log2(k) for k in ks], "k--", lw=0.8, label="log2 K")
ax[0].set_xscale("log", base=2)
ax[0].set_xlabel("alphabet size K (N = 20 K)")
ax[0].set_ylabel("estimated entropy (bits)")
ax[0].legend(fontsize=7)
ax[0].set_title("Uniform alphabets")
ax[1].axhline(1.5, color="k", ls="--", lw=0.8)
ax[1].set_xscale("log", base=2)
ax[1].set_xlabel("alphabet size K")
ax[1].set_ylabel("relative error (%)")
ax[1].set_title("Relative error against log2 K (dashed: 1.5% limit)")
fig.tight_layout()
fig.savefig(OUT / "uniform-scaling-curve.png", dpi=140)

fig, ax = plt.subplots(figsize=(8, 4))
cases = list(dict.fromkeys(r["case"] for r in deg))
w = 0.38
for j, case in enumerate(cases):
    vals = []
    for n in names:
        r = next(x for x in deg if x["case"] == case and x["estimator"] == n)
        vals.append(float(r["h_bits"]) if r["status"] == "ok" else float("nan"))
    ax.bar([i + (j - 0.5) * w for i in range(len(names))], vals, w, label=case)
    for i, (n, v) in enumerate(zip(names, vals)):
        if v != v:
            ax.text(i + (j - 0.5) * w, 0, "error", rotation=90, ha="center", va="bottom", fontsize=7, color="#cc0000")
ax.axhline(0, color="k", lw=0.8)
ax.set_xticks(range(len(names)), names, rotation=30, ha="right")
ax.set_ylabel("estimated entropy (bits); true value 0")
ax.set_title("Point-mass null: estimators on a degenerate distribution")
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(OUT / "degenerate-null-summary.png", dpi=140)

files = ["zipf_undersampled_counts.csv", "uniform_scaling_counts.csv", "degenerate_null_counts.csv", "generator.json", "undersampled-raw.csv",
         "undersampled-summary.csv", "uniform-scaling.csv", "degenerate-null.csv", "validation-report.json", "undersampled-bias-curves.png",
         "uniform-scaling-curve.png", "degenerate-null-summary.png"]
raw = io.BytesIO()
with tarfile.open(fileobj=raw, mode="w") as tar:
    for f in files:
        data = locate(f).read_bytes()
        (OUT / f).write_bytes(data)
        info = tarfile.TarInfo(f)
        info.size, info.mtime, info.uid, info.gid = len(data), 0, 0, 0
        tar.addfile(info, io.BytesIO(data))
with open(OUT / "results-bundle.tar.gz", "wb") as handle:
    with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0) as gz:
        gz.write(raw.getvalue())
