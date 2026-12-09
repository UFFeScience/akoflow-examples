"""Compare saved potential magnitudes without rerunning the AkôFlow workflow."""
from pathlib import Path
import csv
import json

import matplotlib.pyplot as plt
import numpy as np

root = Path(__file__).resolve().parents[1]
with (root / "results/field.csv").open(newline="") as stream:
    rows = list(csv.DictReader(stream))
radii = sorted({float(row["radius_ratio"]) for row in rows})
curves = {}
for method in ("point", "mascon"):
    curves[method] = []
    for radius in radii:
        selected = [row for row in rows if float(row["radius_ratio"]) == radius]
        curves[method].append(np.array([
            abs(abs(float(row[f"{method}_u_km2_s2"])) / abs(float(row["werner_u_km2_s2"])) - 1)
            for row in selected]))
point = curves["point"]
with (root / "results/sphere.csv").open(newline="") as stream:
    sphere = list(csv.DictReader(stream))
sphere_abs_u_error = [abs(abs(1 - float(row["point_u_rel_error"])) - 1) for row in sphere]
# The saved point-mass potential is negative, so the original relative error
# in the sphere table was 1 + abs(U_point)/U_analytical.
checks = dict(mean_near=float(point[0].mean()), max_far=float(point[-1].max()),
              max_sphere_point_u=float(max(sphere_abs_u_error)),
              max_sphere_point_a=max(float(r["point_a_rel_error"]) for r in sphere))
(root / "results/potential-magnitude-audit.json").write_text(json.dumps(checks, indent=2) + "\n")
fig, ax = plt.subplots(figsize=(8,4.6),layout="constrained")
for name,color in (("point","#b65b2d"),("mascon","#157f83")):
    err = curves[name]
    ax.semilogy(radii,[100*x.mean() for x in err],"o-",color=color,label=name)
    ax.fill_between(radii,[max(1e-12,100*x.min()) for x in err],[100*x.max() for x in err],color=color,alpha=.16)
ax.set(title="Potential magnitude comparison with a common sign convention",
       xlabel="Radius / equivalent radius",ylabel="Relative discrepancy vs. Werner (%)")
ax.grid(alpha=.22)
ax.legend()
fig.savefig(root / "assets/potential-magnitudes.png",dpi=145)
