from itertools import product
from pathlib import Path
import csv
import json
import sys

import matplotlib.pyplot as plt
import numpy as np
from pymatgen.core import Lattice, Structure
from site_analysis.builders import TrajectoryBuilder
from site_analysis.polyhedral_site import PolyhedralSite

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
GRID = np.array(list(product(range(4), repeat=3)))
CENTRES = (GRID + 0.5) / 4
CORNERS = GRID / 4
IDS = {tuple(pos): i for i, pos in enumerate(GRID)}
LATTICE = Lattice.cubic(10)
STEPS = 200
IONS = 32
SEED = 202609606


def input_data(sigma=0.15, moving=True):
    rng = np.random.default_rng(SEED)
    truth = np.tile(rng.choice(64, IONS, replace=False), (STEPS, 1))
    if moving:
        for k, t in enumerate(range(20, 200, 5)):
            ion = k % IONS
            dest = GRID[truth[t-1, ion]].copy()
            dest[k % 3] = (dest[k % 3] + 1) % 4
            truth[t:, ion] = IDS[tuple(dest)]
    xyz = (CENTRES[truth] + sigma * rng.standard_normal((STEPS, IONS, 3)) / 10) % 1
    return truth, xyz


def structure(xyz):
    return Structure(LATTICE, ["O"] * len(CORNERS) + ["Li"] * IONS, np.vstack((CORNERS, xyz)))


def project(xyz, method, radius=1):
    builder = TrajectoryBuilder().with_structure(structure(xyz[0])).with_mobile_species("Li")
    if method == "sphere":
        builder.with_spherical_sites(centres=CENTRES.tolist(), radii=radius)
    elif method == "voronoi":
        builder.with_voronoi_sites(centres=CENTRES.tolist())
    else:
        builder.with_existing_sites([
            PolyhedralSite([IDS[tuple((pos + offset) % 4)] for offset in product(range(2), repeat=3)],
                           reference_center=centre)
            for pos, centre in zip(GRID, CENTRES)
        ])
    trajectory = builder.build()
    frame_ids = []
    site_to_label = {site.index: i for i, site in enumerate(trajectory.sites)}
    for frame in xyz:
        trajectory.analyse_structure(structure(frame))
        frame_ids.append([site_to_label.get(atom.in_site, -1) for atom in trajectory.atoms])
    return np.array(frame_ids)


def transitions(values):
    a, b = values[:-1], values[1:]
    ok = (a >= 0) & (b >= 0) & (a != b)
    matrix = np.zeros((64, 64), int)
    np.add.at(matrix, (a[ok], b[ok]), 1)
    return matrix


def dump(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2) + "\n")


def read(name):
    return json.loads((OUT / name).read_text())


def table(name, headers, data):
    with (OUT / name).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(data)


def stage():
    truth, xyz = input_data()
    dump("truth.json", {"seed": SEED, "ions": IONS, "frames": STEPS,
                       "sites": len(CENTRES), "hops": int(transitions(truth).sum())})
    fig, ax = plt.subplots(figsize=(7, 6))
    plane = GRID[:, 2] == 1
    c = CENTRES[plane] * 10
    ax.scatter(c[:,0], c[:,1], marker="+", s=100, color="#266a77", label="Site centres")
    ion = next(i for i in range(IONS) if np.any(truth[:,i] != truth[0,i]) and GRID[truth[0,i],2] == 1)
    samples = 10 * xyz[:,ion]
    im = ax.scatter(*samples[:,:2].T, c=np.arange(STEPS), cmap="plasma", s=12, label="Tracked Li")
    for q in np.arange(0, 11, 2.5):
        ax.axhline(q, lw=.5, color="0.7")
        ax.axvline(q, lw=.5, color="0.7")
    ax.set(xlim=(0,10), ylim=(0,10), aspect="equal", xlabel="x (Å)", ylabel="y (Å)",
           title="Synthetic periodic lattice and one Li trajectory")
    fig.colorbar(im, ax=ax, label="Frame")
    ax.legend(loc="upper right")
    fig.savefig(OUT / "input.png", dpi=130, bbox_inches="tight")


def baseline():
    truth, xyz = input_data()
    known = transitions(truth)
    records = []
    rows = []
    for method in ("truth", "sphere", "voronoi", "polyhedron"):
        projected = truth if method == "truth" else project(xyz, method)
        matrix = transitions(projected)
        for i, j in np.argwhere(matrix):
            rows.append((method, i, j, matrix[i,j]))
        records.append({"method": method, "hops": int(matrix.sum()), "counted_fraction": float((projected >= 0).mean()),
                        "assignment_accuracy": float((projected == truth).mean()),
                        "transition_matrix_l1_error": int(np.abs(matrix - known).sum())})
    dump("baseline.json", records)
    table("transitions.csv", ("method","from_site","to_site","count"), rows)


def sweep():
    rows = []
    for sigma in (.05, .15, .25):
        truth, xyz = input_data(sigma)
        for radius in (.6, 1., 1.4):
            pred = project(xyz, "sphere", radius)
            rows.append((sigma,radius,(pred < 0).mean(), (pred == truth).mean(), transitions(pred).sum()))
    table("sweep.csv", ("sigma","radius","unassigned_fraction","assignment_accuracy","hops"), rows)


def null():
    truth, xyz = input_data(moving=False)
    pred = project(xyz, "voronoi")
    dump("null.json", {"hops": int(transitions(pred).sum()), "truth_hops": int(transitions(truth).sum()),
                       "assigned_fraction": float((pred >= 0).mean())})


def report():
    base = {row["method"]: row for row in read("baseline.json")}
    control = read("null.json")
    with (OUT / "sweep.csv").open() as f:
        grid = np.array([float(row["unassigned_fraction"]) for row in csv.DictReader(f)]).reshape((3,3))
    reference = base["truth"]["hops"]
    checks = {
        "voronoi_and_polyhedral_exact_hops": all(base[m]["hops"] == reference for m in ("voronoi","polyhedron")),
        "spherical_hops_within_two_percent": abs(base["sphere"]["hops"] - reference) <= .02 * reference,
        "voronoi_complete_occupancy": abs(base["voronoi"]["counted_fraction"] - 1) <= 1e-9,
        "sweep_monotone_with_radius_and_at_small_radius_with_noise":
            bool((np.diff(grid, axis=1) <= 0).all() and (np.diff(grid[:,0]) >= 0).all()),
        "zero_hop_null": control["hops"] == 0 and control["assigned_fraction"] == 1,
    }
    dump("validation.json", {"checks": checks, "baseline": base, "null": control, "unassigned_fraction": grid.tolist()})
    fig, (left, right) = plt.subplots(1, 2, figsize=(9, 4), layout="constrained")
    left.bar(list(base), [r["hops"] for r in base.values()], color=["#46576e","#388a93","#388a93","#388a93"])
    left.tick_params(axis="x", rotation=30)
    left.set(ylabel="Count", title="Recovered hops")
    im = right.imshow(100 * grid, cmap="magma")
    right.set(xticks=np.arange(3), xticklabels=["0.6","1.0","1.4"], yticks=np.arange(3),
              yticklabels=["0.05","0.15","0.25"], xlabel="Spherical cutoff (Å)", ylabel="Vibration σ (Å)",
              title="Unassigned frames (%)")
    fig.colorbar(im, ax=right)
    fig.savefig(OUT / "results.png", dpi=130)


if __name__ == "__main__":
    {"stage": stage, "baseline": baseline, "sweep": sweep, "null": null, "report": report}[sys.argv[1]]()
