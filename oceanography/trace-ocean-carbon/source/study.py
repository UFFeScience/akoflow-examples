"""Synthetic hydrographic profiles for a reproducible TRACE-Python experiment."""
from pathlib import Path
import argparse
import csv
import json

import numpy as np

OUT = Path("outputs")
DEPTHS = [10, 50, 100, 200, 300, 500, 750, 1000, 1500, 2000, 3000, 4000]
STATIONS = {
    "North Atlantic": (-53, 30, 24.0, 2.7, 36.5, 34.95, 420),
    "Southern Ocean": (12, -55, 5.8, 0.9, 34.0, 34.68, 625),
    "Equatorial Pacific": (-142, 0, 27.7, 1.6, 34.1, 34.68, 235),
}
SCENARIOS = {"historical_linear": 1, "SSP2-4.5": 4, "SSP3-7.0": 5}
YEARS = [1995, 2010, 2025]


def source(name):
    local = OUT / name
    if local.is_file():
        return local
    hits = list(Path("inputs").rglob(name))
    if len(hits) != 1:
        raise FileNotFoundError(f"Expected one {name}, found {hits}")
    return hits[0]


def write_csv(name, rows):
    with (OUT / name).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_csv(name):
    with source(name).open(newline="") as stream:
        return list(csv.DictReader(stream))


def write_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def prepare():
    rows = []
    for station, (lon, lat, surface_t, deep_t, surface_s, deep_s, scale) in STATIONS.items():
        for depth in DEPTHS:
            envelope = np.exp(-depth / scale)
            rows.append(dict(station=station, lon=lon, lat=lat, depth_m=depth,
                             salinity_pss78=deep_s + (surface_s - deep_s) * envelope,
                             potential_temperature_c=deep_t + (surface_t - deep_t) * envelope))
    write_csv("hydrography.csv", rows)
    write_json("design.json", {"input_type": "synthetic analytical hydrography",
                               "baseline_year": 2020, "years": YEARS, "scenarios": SCENARIOS,
                               "preindustrial_null_year": 1800,
                               "source_commit": "3e23778f6af6411e4e16d4c7e84c6a5bcf6ce581"})


def estimate(rows, year, trajectory, zero_forcing=False):
    from tracepy import trace

    coords = np.array([[float(r[k]) for k in ("lon", "lat", "depth_m")] for r in rows])
    predictors = np.array([[float(r[k]) for k in ("salinity_pss78", "potential_temperature_c")] for r in rows])
    result = trace(output_coordinates=coords, dates=np.full(len(rows), float(year)),
                   predictor_measurements=predictors, predictor_types=np.array([1, 2]),
                   atm_co2_trajectory=trajectory, canth_diseq=0.0 if zero_forcing else 1.0,
                   verbose_tf=False)
    return np.asarray(result.canth).ravel()


def run(mode):
    hydro = read_csv("hydrography.csv")
    if mode == "baseline":
        values = estimate(hydro, 2020, SCENARIOS["historical_linear"])
        write_csv("baseline.csv", [dict(**r, canth_umol_kg=float(c)) for r, c in zip(hydro, values, strict=True)])
    elif mode == "null":
        natural = estimate(hydro, 1800, SCENARIOS["historical_linear"])
        zero = estimate(hydro, 1800, SCENARIOS["historical_linear"], zero_forcing=True)
        write_csv("null.csv", [dict(**r, historical_1800=float(a), zero_forcing=float(b))
                               for r, a, b in zip(hydro, natural, zero, strict=True)])
    elif mode == "sweep":
        import gsw
        results = []
        for name, code in SCENARIOS.items():
            for year in YEARS:
                values = estimate(hydro, year, code)
                for station in STATIONS:
                    inds = [i for i, row in enumerate(hydro) if row["station"] == station]
                    rows = [hydro[i] for i in inds]
                    d = np.array([float(r["depth_m"]) for r in rows])
                    sal = np.array([float(r["salinity_pss78"]) for r in rows])
                    theta = np.array([float(r["potential_temperature_c"]) for r in rows])
                    press = gsw.p_from_z(-d, float(rows[0]["lat"]))
                    sa = gsw.SA_from_SP(sal, press, float(rows[0]["lon"]), float(rows[0]["lat"]))
                    rho = gsw.rho(sa, gsw.CT_from_pt(sa, theta), press)
                    c = values[inds]
                    inventory = np.trapezoid(c * rho, d) * 1e-6
                    results.append(dict(station=station, trajectory=name, year=year,
                                        inventory_mol_m2=float(inventory), surface_umol_kg=float(c[0])))
        write_csv("sweep.csv", results)


def report():
    b, s, n = [read_csv(k) for k in ("baseline.csv", "sweep.csv", "null.csv")]
    profiles = {station: np.array([float(r["canth_umol_kg"]) for r in b if r["station"] == station])
                for station in STATIONS}
    historical = [abs(float(r["historical_1800"])) for r in n]
    forced = [abs(float(r["zero_forcing"])) for r in n]
    checks = dict(all_finite=all(np.all(np.isfinite(c)) for c in profiles.values()) and
                  all(np.isfinite(float(r["inventory_mol_m2"])) for r in s) and all(np.isfinite(historical + forced)),
                  surface_range=all(5 <= c[0] <= 120 for c in profiles.values()),
                  monotone_attenuation=all(np.all(np.diff(c) <= 0) for c in profiles.values()),
                  historical_1800_near_zero=max(historical) <= 0.1,
                  zero_forcing_near_zero=max(forced) <= 1e-8,
                  inventory_growth=all(np.all(np.diff([float(r["inventory_mol_m2"]) for r in s
                                                       if r["station"] == station and r["trajectory"] == scenario]) > 0)
                                       for station in STATIONS for scenario in SCENARIOS))
    checks = {k: bool(v) for k, v in checks.items()}
    write_json("validation.json", {"checks": checks, "passed": sum(checks.values()), "total": len(checks),
                                   "historical_1800_max_abs_umol_kg": max(historical),
                                   "zero_forcing_max_abs_umol_kg": max(forced)})


def render():
    import matplotlib.pyplot as plt
    h, b, s, n = [read_csv(k) for k in ("hydrography.csv", "baseline.csv", "sweep.csv", "null.csv")]
    colors = ["#236a9e", "#0c8f70", "#ae5928"]

    def depth_plot(ax, rows, field):
        for station, color in zip(STATIONS, colors):
            selected = [r for r in rows if r["station"] == station]
            ax.plot([float(r[field]) for r in selected], [float(r["depth_m"]) for r in selected],
                    "o-", ms=3, label=station, color=color)
        ax.set_ylabel("Depth (m)")
        ax.invert_yaxis()
        ax.grid(alpha=.24)

    fig, axes = plt.subplots(1, 2, figsize=(10, 5), layout="constrained")
    for ax, field, label in zip(axes, ("potential_temperature_c", "salinity_pss78"),
                               ("Potential temperature (°C)", "Practical salinity")):
        depth_plot(ax, h, field)
        ax.set_xlabel(label)
    axes[0].legend()
    fig.suptitle("Synthetic hydrographic inputs")
    fig.savefig(OUT / "hydrography.png", dpi=145)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 5), layout="constrained")
    depth_plot(axes[0], b, "canth_umol_kg")
    depth_plot(axes[1], n, "historical_1800")
    axes[0].legend()
    axes[1].axvline(0, ls="--", color="#20252a", lw=1, label="Zero-forcing target")
    axes[1].legend()
    for ax, title in zip(axes, ("2020 baseline", "Historical 1800 control")):
        ax.set_title(title)
        ax.set_xlabel("Anthropogenic carbon (µmol/kg)")
    fig.savefig(OUT / "profiles.png", dpi=145)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(12, 4), layout="constrained", sharey=True)
    for ax, station in zip(axes, STATIONS):
        for name, color in zip(SCENARIOS, colors):
            selected = [r for r in s if r["station"] == station and r["trajectory"] == name]
            ax.plot(YEARS, [float(r["inventory_mol_m2"]) for r in selected],
                    "o-", color=color, label=name)
        ax.set_title(station)
        ax.set_xlabel("Sampling year")
        ax.set_xticks(YEARS)
        ax.grid(alpha=.24)
    axes[0].set_ylabel("10–4,000 m inventory (mol C/m²)")
    axes[-1].legend(fontsize=8)
    fig.suptitle("TRACE-Python carbon inventory by trajectory")
    fig.savefig(OUT / "inventory.png", dpi=145)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["prepare", "baseline", "sweep", "null", "report", "render"])
    mode = parser.parse_args().mode
    OUT.mkdir(exist_ok=True)
    if mode in {"baseline", "sweep", "null"}:
        run(mode)
    else:
        {"prepare": prepare, "report": report, "render": render}[mode]()
