"""Figures for the DCISolver.jl study; reads only CSVs produced by the upstream activities."""
import csv, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "outputs"
os.makedirs(OUT, exist_ok=True)


def locate(name):
    for base in (OUT, "inputs"):
        for root, _d, files in os.walk(base):
            if name in files:
                return os.path.join(root, name)
    sys.exit("missing " + name)


def rows(name):
    with open(locate(name)) as fh:
        return list(csv.DictReader(fh))


def num(x):
    try:
        return float(x)
    except ValueError:
        return float("nan")


FLOOR = 1e-17
base, sweep, ctrl = rows("baseline_metrics.csv"), rows("sweep_metrics.csv"), rows("control_metrics.csv")

# 1. Baseline residuals per problem against the 1e-6 limit.
fig, ax = plt.subplots(figsize=(10, 4.8))
names = [r["problem"] for r in base]
w = 0.27
for k, (key, label) in enumerate([("primal_residual", "‖c(x)‖∞"), ("dual_residual", "‖∇L‖∞ (least-squares y)"), ("objective_error", "|f − f*|")]):
    ax.bar([i + (k - 1) * w for i in range(len(names))], [max(num(r[key]), FLOOR) for r in base], w, label=label)
ax.axhline(1e-6, color="k", ls="--", lw=1, label="limit 1e-6")
ax.set_yscale("log")
ax.set_xticks(range(len(names)))
ax.set_xticklabels(names, rotation=35, ha="right", fontsize=8)
ax.set_ylabel("value (floored at 1e-17)")
ax.set_title("Baseline at atol = rtol = ctol = 1e-6 (synthetic benchmarks)")
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(f"{OUT}/baseline_residuals.png", dpi=130)

# 2. Tolerance sweep.
fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
for ax, key, title in [(axes[0], "primal_residual", "‖c(x)‖∞"), (axes[1], "dual_residual", "‖∇L‖∞")]:
    for p in dict.fromkeys(r["problem"] for r in sweep):
        g = [r for r in sweep if r["problem"] == p]
        ax.plot([num(r["tolerance"]) for r in g], [max(num(r[key]), FLOOR) for r in g], "o-", ms=3, lw=1, label=p)
    t = [1e-3, 1e-9]
    ax.plot(t, [10 * x for x in t], "k--", lw=1.2, label="10 × atol")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.invert_xaxis()
    ax.set_xlabel("atol = rtol = ctol"); ax.set_title(title)
axes[0].set_ylabel("residual (floored at 1e-17)")
axes[1].legend(fontsize=6, ncol=2)
fig.suptitle("Tolerance sweep: residual against requested tolerance")
fig.tight_layout()
fig.savefig(f"{OUT}/tolerance_sweep.png", dpi=130)

# 3. Dimension sweep: iterations and evaluations at 1e-7.
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
for fam in ("quadratic_hyperplane", "linear_sphere"):
    g = [r for r in sweep if r["problem"].startswith(fam) and num(r["tolerance"]) == 1e-7]
    n = [num(r["variables"]) for r in g]
    axes[0].plot(n, [num(r["iterations"]) for r in g], "o-", label=fam)
    axes[1].plot(n, [num(r["evaluations"]) for r in g], "o-", label=fam)
axes[0].set_ylabel("iterations"); axes[1].set_ylabel("f, c, ∇f, J evaluations")
for ax in axes:
    ax.set_xlabel("variables n"); ax.legend(fontsize=8)
fig.suptitle("Dimension sweep at tolerance 1e-7")
fig.tight_layout()
fig.savefig(f"{OUT}/dimension_sweep.png", dpi=130)

# 4. Controls.
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
inf = [r for r in ctrl if r["problem"] == "infeasible_circles"]
lab = [r["start_point"] + "\n" + r["status"].split(":")[0] for r in inf]
axes[0].bar(range(len(inf)), [num(r["primal_residual"]) for r in inf], color=["tab:red" if r["status"].startswith("exception") else "tab:blue" for r in inf])
axes[0].axhline(0.5, color="k", ls="--", lw=1, label="required ≥ 0.5")
axes[0].set_xticks(range(len(inf))); axes[0].set_xticklabels(lab, fontsize=7)
axes[0].set_ylabel("reported ‖c(x)‖∞ (at start point if exception)")
axes[0].set_title("Infeasible pair x1²+x2² = 1 and = 4"); axes[0].legend(fontsize=8)
unc = [r for r in ctrl if r["problem"].startswith("unconstrained")]
axes[1].bar([r["problem"].split("_")[-1] for r in unc], [max(num(r["solution_error"]), FLOOR) for r in unc])
axes[1].axhline(1e-8, color="k", ls="--", lw=1, label="limit 1e-8")
axes[1].set_yscale("log"); axes[1].set_xlabel("n (m = 0)"); axes[1].set_ylabel("‖x − x*‖∞")
axes[1].set_title("Unconstrained quadratic"); axes[1].legend(fontsize=8)
fig.tight_layout()
fig.savefig(f"{OUT}/controls.png", dpi=130)
print("rendered 4 figures")

# The last activity re-emits every result in one bundle, because intermediate workspaces are released.
import gzip, io, tarfile
files = ["benchmarks.csv", "benchmarks.json", "baseline_metrics.csv", "sweep_metrics.csv", "control_metrics.csv", "summary_metrics.csv",
         "validation_report.json", "baseline_residuals.png", "tolerance_sweep.png", "dimension_sweep.png", "controls.png"]
raw = io.BytesIO()
with tarfile.open(fileobj=raw, mode="w") as tar:
    for f in files:
        data = open(locate(f), "rb").read()
        if not os.path.exists(os.path.join(OUT, f)):
            open(os.path.join(OUT, f), "wb").write(data)
        info = tarfile.TarInfo(f)
        info.size, info.mtime, info.uid, info.gid = len(data), 0, 0, 0
        tar.addfile(info, io.BytesIO(data))
with open(os.path.join(OUT, "results-bundle.tar.gz"), "wb") as handle:
    with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0) as gz:
        gz.write(raw.getvalue())
print("bundle written")
