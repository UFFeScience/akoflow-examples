"""Prepare the South Australia region from the published gravity compilation."""
import json
from pathlib import Path

import boule as bl
import numpy as np
import pyproj
import xarray as xr

REGION = (14053825.0, 14353825.0, -3451038.0, -3151038.0)


def main():
    source = xr.load_dataset("/data/australia-ground-gravity.nc")
    lon, lat = source.longitude.values, source.latitude.values
    mainland = (lon >= 112) & (lon <= 154) & (lat >= -44) & (lat <= -8)
    source = source.isel(point=mainland)
    lon, lat = source.longitude.values, source.latitude.values
    height = source.height.values
    latitude_of_true_scale = float(lat.mean())
    projection = pyproj.Proj(proj="merc", lat_ts=latitude_of_true_scale)
    east, north = projection(lon, lat)
    west, east_bound, south, north_bound = REGION
    inside = (east >= west) & (east <= east_bound) & (north >= south) & (north <= north_bound)
    if int(inside.sum()) != 14934:
        raise ValueError(f"Expected 14,934 stations, found {inside.sum()}")
    disturbance = source.gravity.values[inside] - bl.WGS84.normal_gravity((lon[inside], lat[inside], height[inside]))
    if not np.all(np.isfinite(disturbance)):
        raise ValueError("Non-finite gravity disturbance")
    out = Path("outputs")
    out.mkdir(exist_ok=True)
    np.savez_compressed(out / "stations.npz", east=east[inside], north=north[inside],
                        height=height[inside], disturbance=disturbance)
    (out / "stations.json").write_text(json.dumps({
        "stations": int(inside.sum()), "region_m": REGION,
        "latitude_of_true_scale_deg": latitude_of_true_scale,
        "prediction_height_m": float(height[inside].max()),
        "disturbance_unit": "mGal",
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
