"""Fit and map the South Australia gravity disturbance."""
import csv
import json
import sys
from pathlib import Path

import harmonica as hm
import matplotlib.pyplot as plt
import numpy as np
from sklearn.model_selection import KFold

OUT = Path("outputs")
DEPTHS = [1000, 3000, 7000]
DAMPINGS = [0.01, 0.1, 1, 10, 100, 1000, 10000]


def model(depth, damping):
    return hm.EquivalentSourcesGB(depth=depth, damping=damping, block_size=1800,
                                   window_size=60000, parallel=False, random_state=0)


def read_stations():
    with np.load(OUT / "stations.npz") as stations:
        return tuple(stations[k] for k in ("east", "north", "height")), stations["disturbance"]


def validate(shard):
    coordinates, observations = read_stations()
    folds = list(KFold(6, shuffle=True, random_state=0).split(observations))
    with (OUT / f"scores-{shard}.csv").open("w") as stream:
        writer = csv.writer(stream)
        writer.writerow(["damping", "depth_m", "mean_rms_mgal", "sd_rms_mgal"])
        for depth in DEPTHS:
            scores = []
            for train, validation in folds:
                estimator = model(depth, DAMPINGS[shard])
                estimator.fit(tuple(c[train] for c in coordinates), observations[train])
                predicted = estimator.predict(tuple(c[validation] for c in coordinates))
                scores.append(float(np.sqrt(np.mean((predicted - observations[validation]) ** 2))))
            writer.writerow([DAMPINGS[shard], depth, np.mean(scores), np.std(scores)])
            stream.flush()


def grid():
    coordinates, observed = read_stations()
    rows = []
    for shard in range(len(DAMPINGS)):
        with (OUT / f"scores-{shard}.csv").open() as stream:
            rows.extend(csv.DictReader(stream))
    if len(rows) != len(DAMPINGS) * len(DEPTHS):
        raise ValueError("Incomplete cross-validation surface")
    best = min(rows, key=lambda row: float(row["mean_rms_mgal"]))
    estimator = model(float(best["depth_m"]), float(best["damping"]))
    estimator.fit(coordinates, observed)
    residual = observed - estimator.predict(coordinates)
    east, north, altitude = coordinates
    height = float(altitude.max())
    x = np.arange(14053825, 14353825 + 1, 1800)
    y = np.arange(-3451038, -3151038 + 1, 1800)
    xx, yy = np.meshgrid(x, y)
    prediction = estimator.predict((xx, yy, np.full_like(xx, height, dtype=float)))
    if not np.isfinite(prediction).all():
        raise ValueError("Non-finite gridded predictions")
    np.savez_compressed(OUT / "gravity-grid.npz", east=x, north=y, height=height,
                        disturbance=prediction, station_residual=residual)
    (OUT / "summary.json").write_text(json.dumps({
        "stations": len(observed), "prediction_height_m": height,
        "mean_cv_rms_mgal": float(best["mean_rms_mgal"]),
        "station_rms_mgal": float(np.sqrt(np.mean(residual ** 2))),
        "damping": float(best["damping"]), "depth_m": float(best["depth_m"]),
        "boosting_window_m": 60000, "grid_spacing_m": 1800,
    }, indent=2) + "\n")
    a, b = np.percentile(observed, (2, 98))
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), layout="constrained")
    artist = axes[0].scatter(east/1000, north/1000, c=observed, s=2,
                             vmin=a, vmax=b, cmap="RdBu_r")
    axes[1].pcolormesh(xx/1000, yy/1000, prediction, vmin=a, vmax=b, cmap="RdBu_r")
    for ax, title in zip(axes, ["Observed stations", f"Predictions at {height:.0f} m"]):
        ax.set(title=title, xlabel="Easting (km)", ylabel="Northing (km)", aspect="equal")
    fig.colorbar(artist, ax=axes, label="Gravity disturbance (mGal)")
    fig.savefig(OUT / "gravity-map.png", dpi=145)


if sys.argv[1] == "fit":
    validate(int(sys.argv[2]))
elif sys.argv[1] == "grid":
    grid()
else:
    raise ValueError("Expected fit or grid")
