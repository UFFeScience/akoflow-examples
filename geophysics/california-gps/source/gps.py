"""Interpolate observed GPS velocities and contrast two validation designs."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pyproj import Proj
from sklearn.model_selection import KFold
import verde as vd

out = Path("outputs")
out.mkdir(exist_ok=True)
components = ("east", "north", "up")
dampings = (1e-12, 1e-10, 1e-8, 1e-6)


def save(name, payload):
    (out / name).write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")


def stage():
    data = pd.read_csv("/data/california-gps.csv.xz")
    if len(data) != 2458 or not np.isfinite(data.to_numpy()).all():
        raise ValueError("Expected 2,458 complete station records")
    for c in components:
        if (data[f"std_{c}"] <= 0).any():
            raise ValueError(f"Nonpositive measurement uncertainty: {c}")
    proj = Proj(proj="merc", lat_ts=float(data.latitude.mean()))
    data["east_m"], data["north_m"] = proj(data.longitude.to_numpy(), data.latitude.to_numpy())
    data.to_csv(out / "stations.csv", index=False)
    fig, ax = plt.subplots(figsize=(6, 6), layout="constrained")
    pic = ax.scatter(data.longitude, data.latitude, c=data.velocity_up*1000,
                     cmap="RdBu_r", vmin=-10, vmax=10, s=9)
    fig.colorbar(pic, ax=ax, label="Measured vertical velocity (mm/yr)")
    ax.set(xlabel="Longitude (°)", ylabel="Latitude (°)", title="California GPS station observations")
    fig.savefig(out / "stations.png", dpi=145)


def estimator(damping):
    return vd.Chain([
        ("block_mean", vd.BlockMean(spacing=9250, uncertainty=True)),
        ("spline", vd.Spline(damping=damping, engine="numpy")),
    ])


def station_arrays(data):
    return data.east_m.to_numpy(), data.north_m.to_numpy()


def compare(index):
    data = pd.read_csv(out / "stations.csv")
    coordinates = station_arrays(data)
    coords_matrix = np.column_stack(coordinates)
    splitters = dict(
        random=KFold(5, shuffle=True, random_state=10),
        balanced=vd.BlockKFold(spacing=55500, n_splits=5, shuffle=True, balance=True, random_state=10),
        unbalanced=vd.BlockKFold(spacing=55500, n_splits=5, shuffle=True, balance=False, random_state=10),
    )
    scores = {}
    for name, cv in splitters.items():
        scores[name] = {}
        folds = list(cv.split(coords_matrix))
        for c in components:
            values = data[f"velocity_{c}"].to_numpy()
            weight = 1 / data[f"std_{c}"].to_numpy()**2
            scores[name][c] = []
            for train, test in folds:
                model = estimator(dampings[index])
                model.fit(tuple(a[train] for a in coordinates), values[train], weights=weight[train])
                score = model.score(tuple(a[test] for a in coordinates), values[test])
                scores[name][c].append(float(score))
    save(f"scores-{index}.json", dict(damping=dampings[index], scores=scores))


def render():
    rows = [json.loads((out / f"scores-{i}.json").read_text()) for i in range(4)]
    best = {c: max(rows, key=lambda r: np.mean(r["scores"]["balanced"][c])) for c in components}
    data = pd.read_csv(out / "stations.csv")
    coords = station_arrays(data)
    gx = np.linspace(coords[0].min(), coords[0].max(), 120)
    gy = np.linspace(coords[1].min(), coords[1].max(), 135)
    xx, yy = np.meshgrid(gx, gy)
    from scipy.spatial import Delaunay
    interior = Delaunay(np.column_stack(coords)).find_simplex(np.column_stack((xx.ravel(), yy.ravel()))) >= 0
    fig, axes = plt.subplots(1, 3, figsize=(12, 6), layout="constrained")
    grids, summary = {}, {}
    for ax, c in zip(axes, components):
        row = best[c]
        model = estimator(row["damping"])
        values = data[f"velocity_{c}"].to_numpy()
        model.fit(coords, values, weights=1/data[f"std_{c}"].to_numpy()**2)
        predicted = model.predict((xx, yy))
        assert np.isfinite(predicted).all()
        grid = grids[c] = np.where(interior.reshape(xx.shape), predicted*1000, np.nan)
        limit = np.quantile(np.abs(values*1000), 0.98)
        artist = ax.pcolormesh(xx/1000, yy/1000, grid, cmap="RdBu_r", vmin=-limit, vmax=limit)
        fig.colorbar(artist, ax=ax, label="mm/yr", shrink=0.65)
        ax.set(title=c.title(), xlabel="Mercator easting (km)", aspect="equal")
        summary[c] = {"damping": row["damping"], **{
            name + "_mean_r2": float(np.mean(scores[c])) for name,scores in row["scores"].items()
        }}
    axes[0].set_ylabel("Mercator northing (km)")
    fig.savefig(out / "velocity-maps.png", dpi=145)
    np.savez_compressed(out / "velocity-grid.npz", east_m=gx, north_m=gy, **grids)
    save("summary.json", dict(stations=len(data), components=summary))


mode = sys.argv[1]
if mode == "stage":
    stage()
elif mode == "compare":
    compare(int(sys.argv[2]))
elif mode == "render":
    render()
else:
    raise ValueError(f"Unknown mode {mode}")
