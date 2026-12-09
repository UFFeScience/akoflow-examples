"""Refit the analytic sweep on the saved baseline's native frequency grid."""
import csv
from pathlib import Path
import sys
import matplotlib.pyplot as plt
import numpy as np
from spectroxide import solve

root=Path(sys.argv[1])
with (root/"baseline.csv").open(newline="") as f:
    x=np.array([float(r["x"]) for r in csv.DictReader(f)])
with (root/"sweep.csv").open(newline="") as f:
    data=list(csv.DictReader(f))
for row in data:
    result=solve(method="greens_function",z_h=float(row["z_h"]),delta_rho=1e-5,x=x)
    row["greens_mu"]=float(result.mu)
    row["greens_y"]=float(result.y)
with (root/"green-sweep-audit.csv").open("w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(data[0]))
    w.writeheader()
    w.writerows(data)
fig,axes=plt.subplots(1,2,figsize=(10,4.25),layout="constrained")
z=[float(r["z_h"]) for r in data]
for ax,s,title in zip(axes,("mu","y"),("Chemical potential μ","Compton y")):
    for method,style,legend in (("pde","o-","Rust PDE"),("greens","s--","Green on native grid")):
        ax.semilogx(z,[float(row[f"{method}_{s}"]) for row in data],style,label=legend)
    ax.set(title=title,xlabel="Injection redshift",ylabel="Amplitude")
    ax.grid(alpha=.2)
    ax.legend()
fig.savefig(root/"visibility-audit.png",dpi=145)
