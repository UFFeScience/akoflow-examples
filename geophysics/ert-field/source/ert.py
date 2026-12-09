import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pygimli as pg
from pygimli.physics import ert

out = Path("outputs")
out.mkdir(exist_ok=True)


def save(name, summary):
    (out / f"{name}.json").write_text(json.dumps(summary, indent=2) + "\n")


def invert(mode):
    data = ert.load("/data/slagdump.ohm")
    flat = np.asarray(ert.createGeometricFactors(data, numerical=False, forceFlatEarth=True))
    if mode == "topography":
        numerical = np.asarray(ert.createGeometricFactors(data, numerical=True))
        ratio = flat / numerical
        fig, axis = plt.subplots()
        axis.plot(pg.x(data), pg.z(data), ".-")
        axis.set(xlabel="Distance (m)", ylabel="Elevation (m)", title="Slag dump electrode profile")
        fig.savefig(out / "surface.png", dpi=140, bbox_inches="tight")
        data["k"] = numerical
    else:
        ratio = np.ones_like(flat)
        data["k"] = flat
        for i, electrode in enumerate(data.sensorPositions()):
            data.setSensorPosition(i, pg.Pos(electrode.x(), 0, 0))
    data["rhoa"] = data["r"] * data["k"]
    data.estimateError(relativeError=0.03, absoluteUError=5e-5)
    manager = ert.ERTManager(data)
    model = np.asarray(manager.invert(data, lam=10, paraDX=0.3,
                                     paraMaxCellSize=10, paraDepth=20, quality=33.6))
    if not np.all(np.isfinite(model) & (model > 0)):
        raise ValueError(f"Invalid inversion model: {mode}")
    ax, _ = manager.showResult(cMin=5, cMax=30, cMap="Spectral_r", logScale=True)
    ax.set_title(f"{mode.title()} inversion, λ=10")
    ax.figure.savefig(out / f"{mode}.png", dpi=140, bbox_inches="tight")
    save(mode, dict(sensors=int(data.sensorCount()), readings=int(data.size()),
                    chi2=float(manager.inv.chi2()), min_ratio=float(ratio.min()), max_ratio=float(ratio.max())))


def reciprocal():
    data = ert.load("/data/reciprocal.ohm")
    forward, reverse = ert.reciprocalIndices(data, True)
    resistance = np.asarray(data["r"])
    normal, paired = resistance[forward], resistance[reverse]
    amplitude = abs(normal + paired) / 2
    difference = abs(normal - paired)
    valid = np.isfinite(amplitude + difference) & (amplitude > 0) & (difference > 0)
    amplitude, difference = amplitude[valid], difference[valid]
    if len(amplitude) == 0:
        raise ValueError("No finite nonzero reciprocal pairs")
    slope, offset = np.polyfit(np.log10(amplitude), np.log10(difference), 1)
    fig, ax = plt.subplots()
    ax.loglog(amplitude, difference, ".", markersize=2, alpha=0.3)
    grid = np.geomspace(amplitude.min(), amplitude.max(), 120)
    ax.loglog(grid, 10 ** offset * grid ** slope, label="Log-space fit")
    ax.set(xlabel="Mean absolute resistance (Ω)", ylabel="Forward–reverse difference (Ω)",
           title="D-Day coastal cliff reciprocal measurements")
    ax.legend()
    fig.savefig(out / "reciprocal.png", dpi=140, bbox_inches="tight")
    save("reciprocal", dict(readings=int(data.size()), pairs=len(forward),
                            pairs_fit=len(amplitude), exponent=float(slope), scale=float(10 ** offset)))


mode = sys.argv[1]
if mode == "aggregate":
    summary = {name: json.loads((out / f"{name}.json").read_text())
               for name in ("topography", "flat", "reciprocal")}
    assert summary["topography"]["readings"] == summary["flat"]["readings"] == 222
    assert summary["reciprocal"]["pairs"] == 6143
    save("summary", summary)
elif mode == "reciprocal":
    reciprocal()
else:
    invert(mode)
