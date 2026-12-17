"""Steinhardt order parameters with pyscal3: ideal FCC/BCC, thermal-noise sweep and random null. Synthetic data."""
import csv
import json
import os
import resource
import sys
import tarfile
import time
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SPEC = {
    "synthetic": True, "seed": 42, "replicates": 20,
    "crystals": {"fcc": {"a0_angstrom": 4.05, "repetitions": 4, "atoms": 256}, "bcc": {"a0_angstrom": 2.87, "repetitions": 5, "atoms": 250}},
    "sigma_over_a0": [0.0, 0.02, 0.04, 0.06, 0.08], "noise": "Gaussian on each Cartesian coordinate, standard deviation sigma",
    "null": {"atoms": 256, "density": "equal to ideal FCC", "minimum_distance_over_fcc_nn": 0.7},
    "orders": [4, 6],
    "neighbor_rules": {"adaptive": "cutoff='adaptive', package defaults, primary", "sann": "cutoff='sann'", "voronoi": "method='voronoi', face-area weights (voroexp=1)"},
}
RULES = list(SPEC["neighbor_rules"])
KW = {"adaptive": {"method": "cutoff", "cutoff": "adaptive"}, "sann": {"method": "cutoff", "cutoff": "sann"}, "voronoi": {"method": "voronoi"}}
COL = {"fcc": "#4477aa", "bcc": "#ee6677", "null": "#777777", "gas": "#ccbb44"}


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def spec():
    return json.loads(locate("structure_inputs.json").read_text())


def structures():
    with np.load(locate("synthetic_structures.npz")) as z:
        return {k: z[k] for k in z.files}


def write_csv(name, rows):
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(name):
    with open(locate(name)) as handle:
        return list(csv.DictReader(handle))


def write_json(name, value):
    (OUT / name).write_text(json.dumps(value, indent=1, allow_nan=False, default=lambda v: v.item()) + "\n")


def finish(stage, t0, **extra):
    info = {"stage": stage, "seconds": round(time.time() - t0, 3),
            "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), **extra}
    write_json(f"stage-{stage}.json", info)
    print(json.dumps(info))


def generate():
    from pyscal3.structures.creator import make_crystal
    t0 = time.time()
    s, data = SPEC, {}
    for p, (phase, c) in enumerate(s["crystals"].items()):
        atoms = make_crystal(phase, lattice_constant=c["a0_angstrom"], repetitions=c["repetitions"])
        assert len(atoms) == c["atoms"]
        data[f"{phase}_cell"] = np.array([c["a0_angstrom"] * c["repetitions"]] * 3)
        data[f"{phase}_ideal"] = atoms.positions
        data[f"{phase}_noisy"] = np.array([[atoms.positions + np.random.default_rng([s["seed"], r, p, i]).normal(0, 1, atoms.positions.shape) * x * c["a0_angstrom"]
                                            for i, x in enumerate(s["sigma_over_a0"])] for r in range(s["replicates"])])
    side = data["fcc_cell"][0]  # same atoms in the same volume as FCC
    dmin = s["null"]["minimum_distance_over_fcc_nn"] * s["crystals"]["fcc"]["a0_angstrom"] / np.sqrt(2)
    boxes, gases, tries = [], [], []
    for r in range(s["replicates"]):
        rng = np.random.default_rng([s["seed"], r, 9])
        pts, count = np.empty((0, 3)), 0
        while len(pts) < s["null"]["atoms"]:
            x = rng.uniform(0, side, 3)
            d = pts - x
            d -= side * np.round(d / side)
            count += 1
            if count > 5_000_000:
                raise SystemExit("Random insertion did not reach the target density")
            if not len(pts) or (d ** 2).sum(1).min() >= dmin ** 2:
                pts = np.vstack([pts, x])
        boxes.append(pts)
        tries.append(count)
        gases.append(np.random.default_rng([s["seed"], r, 10]).uniform(0, side, (s["null"]["atoms"], 3)))
    data.update(null_cell=data["fcc_cell"], null_boxes=np.array(boxes), gas_boxes=np.array(gases))
    np.savez_compressed(OUT / "synthetic_structures.npz", **data)
    write_json("structure_inputs.json", s)
    finish("generate", t0, null_min_distance_angstrom=float(dmin), insertion_attempts_min_max=[min(tries), max(tries)])


def analyze(pos, side, rule):
    """Neighbor count and (q4, q6, averaged q4, averaged q6) for every atom."""
    import pyscal3
    from ase import Atoms
    atoms = Atoms(numbers=[1] * len(pos), positions=pos, cell=side, pbc=True)
    atoms.wrap()
    pyscal3.find_neighbors(atoms, **KW[rule])
    q = pyscal3.steinhardt_parameter(atoms, [4, 6]) + pyscal3.steinhardt_parameter(atoms, [4, 6], averaged=True)
    return atoms, np.diff(atoms.info["pyscal_bond_offsets"]), np.array(q)


def independent(atoms):
    """Recompute the four parameters with SciPy from the neighbor list and bond vectors."""
    from scipy.special import sph_harm_y
    off, nb = atoms.info["pyscal_bond_offsets"], np.asarray(atoms.info["pyscal_bond_neighbors"])
    v, w = np.asarray(atoms.info["pyscal_bond_vector"]), np.asarray(atoms.info["pyscal_bond_weight"])
    theta, phi = np.arccos(v[:, 2] / np.linalg.norm(v, axis=1)), np.arctan2(v[:, 1], v[:, 0])
    own = np.repeat(np.arange(len(atoms)), np.diff(off))
    plain, avg = [], []
    for l in (4, 6):
        y = np.array([sph_harm_y(l, m, theta, phi) for m in range(-l, l + 1)]).T * w[:, None]
        qlm = np.zeros((len(atoms), 2 * l + 1), complex)
        np.add.at(qlm, own, y)
        qlm /= np.bincount(own, w)[:, None]
        mean = qlm.copy()
        np.add.at(mean, own, qlm[nb])
        mean /= (1 + np.diff(off))[:, None]
        plain.append(np.sqrt(4 * np.pi / (2 * l + 1) * (abs(qlm) ** 2).sum(1)))
        avg.append(np.sqrt(4 * np.pi / (2 * l + 1) * (abs(mean) ** 2).sum(1)))
    return np.array(plain + avg)


def stats(nn, q):
    row = {"atoms": len(nn), "neighbors_mean": nn.mean(), "neighbors_min": nn.min(), "neighbors_max": nn.max()}
    for k, v in zip(("q4", "q6", "avg_q4", "avg_q6"), q):
        row.update({f"{k}_mean": v.mean(), f"{k}_sd": v.std()})
    return {**row, "avg_q6_min": q[3].min(), "avg_q6_max": q[3].max()}


def ideal():
    t0 = time.time()
    s, z = spec(), structures()
    rows, gap = [], 0.0
    for phase in s["crystals"]:
        for rule in RULES:
            atoms, nn, q = analyze(z[f"{phase}_ideal"], z[f"{phase}_cell"], rule)
            gap = max(gap, float(abs(independent(atoms) - q).max()))
            rows.append({"phase": phase, "rule": rule, **stats(nn, q)})
    write_csv("branch_a_ideal_crystals.csv", rows)
    finish("ideal", t0, max_abs_difference_from_scipy=gap)


def lda(a, b):
    """Linear discriminant between point sets a and b; returns (w, c), with w.x > c meaning a."""
    ma, mb = a.mean(0), b.mean(0)
    cov = (np.cov(a.T) + np.cov(b.T)) / 2 + 1e-10 * np.eye(a.shape[1])
    w = np.linalg.solve(cov, ma - mb)
    return w, w @ (ma + mb) / 2


def score(model, a, b):
    w, c = model
    return float(((a @ w > c).mean() + (b @ w <= c).mean()) / 2)  # balanced accuracy


def sweep():
    import pyscal3
    from ase import Atoms
    t0 = time.time()
    s, z = spec(), structures()
    n, sig = s["replicates"], s["sigma_over_a0"]
    rows, sep, atoms_rows, cna, gap, q_all = [], [], [], [], 0.0, {}
    for rule in RULES:
        for phase in s["crystals"]:
            for i, x in enumerate(sig):
                for r in range(n):
                    atoms, nn, q = analyze(z[f"{phase}_noisy"][r, i], z[f"{phase}_cell"], rule)
                    q_all[rule, phase, i, r] = q.T
                    rows.append({"rule": rule, "phase": phase, "sigma_over_a0": x, "replicate": r, **stats(nn, q)})
                    if r == 0:
                        gap = max(gap, float(abs(independent(atoms) - q).max()))
                        if rule == RULES[0]:
                            atoms_rows += [{"phase": phase, "sigma_over_a0": x, "atom": k, "neighbors": int(nn[k]), **dict(zip(("q4", "q6", "avg_q4", "avg_q6"), v))} for k, v in enumerate(q.T)]
        for i, x in enumerate(sig):
            for r in range(n):
                t = (r + 1) % n  # fitted on replicate r, scored on replicate t
                row = {"rule": rule, "sigma_over_a0": x, "fit_replicate": r, "test_replicate": t}
                for name, cols in (("averaged", [2, 3]), ("plain", [0, 1])):
                    g = [q_all[rule, p, i, k][:, cols] for k in (r, t) for p in ("fcc", "bcc")]
                    row[f"accuracy_{name}"] = score(lda(g[0], g[1]), g[2], g[3])
                sep.append(row)
    for phase in s["crystals"]:
        for i, x in enumerate(sig):
            for r in range(n):
                atoms = Atoms(numbers=[1] * s["crystals"][phase]["atoms"], positions=z[f"{phase}_noisy"][r, i], cell=z[f"{phase}_cell"], pbc=True)
                atoms.wrap()
                cna.append({"phase": phase, "sigma_over_a0": x, "replicate": r, **{f"fraction_{k}": v / len(atoms) for k, v in pyscal3.common_neighbor_analysis(atoms).items()}})
    write_csv("branch_b_thermal_sweep.csv", rows)
    write_csv("branch_b_separation.csv", sep)
    write_csv("branch_b_cna.csv", cna)
    write_csv("branch_b_atoms_replicate0.csv", atoms_rows)
    finish("sweep", t0, max_abs_difference_from_scipy=gap)


def null():
    t0 = time.time()
    s, z = spec(), structures()
    rows, atoms_rows, gap = [], [], 0.0
    for kind, key in (("null", "null_boxes"), ("gas", "gas_boxes")):
        for rule in RULES:
            for r in range(s["replicates"]):
                atoms, nn, q = analyze(z[key][r], z["null_cell"], rule)
                rows.append({"kind": kind, "rule": rule, "replicate": r, **stats(nn, q)})
                if r == 0:
                    gap = max(gap, float(abs(independent(atoms) - q).max()))
                    if rule == RULES[0]:
                        atoms_rows += [{"kind": kind, "atom": k, "neighbors": int(nn[k]), **dict(zip(("q4", "q6", "avg_q4", "avg_q6"), v))} for k, v in enumerate(q.T)]
    write_csv("branch_c_random_null.csv", rows)
    write_csv("branch_c_atoms_replicate0.csv", atoms_rows)
    finish("null", t0, max_abs_difference_from_scipy=gap)


def aggregate():
    t0 = time.time()
    s = spec()
    a, b, sep, cna, c = (read_csv(n) for n in ("branch_a_ideal_crystals.csv", "branch_b_thermal_sweep.csv", "branch_b_separation.csv", "branch_b_cna.csv", "branch_c_random_null.csv"))
    sig, n = s["sigma_over_a0"], s["replicates"]
    summary, checks = [], {}
    for rule in RULES:
        ide = {r["phase"]: r for r in a if r["rule"] == rule}
        v = lambda p, k: float(ide[p][k])
        fcc = 0.185 <= v("fcc", "avg_q4_mean") <= 0.197 and 0.568 <= v("fcc", "avg_q6_mean") <= 0.581 and max(v("fcc", "avg_q4_sd"), v("fcc", "avg_q6_sd")) < 1e-4
        bcc = 0.030 <= v("bcc", "avg_q4_mean") <= 0.045 and 0.500 <= v("bcc", "avg_q6_mean") <= 0.520 and max(v("bcc", "avg_q4_sd"), v("bcc", "avg_q6_sd")) < 1e-4
        mean_ok, sd_ok = np.zeros((2, n), bool), np.zeros((2, n), bool)
        for p, phase in enumerate(("fcc", "bcc")):
            for r in range(n):
                g = [next(x for x in b if x["rule"] == rule and x["phase"] == phase and int(x["replicate"]) == r and float(x["sigma_over_a0"]) == y) for y in sig]
                m, d = np.array([float(x["avg_q6_mean"]) for x in g]), np.array([float(x["avg_q6_sd"]) for x in g])
                mean_ok[p, r], sd_ok[p, r] = (np.diff(m) <= 0.005).all(), (np.diff(d) > 0).all()
        nul = [float(x["avg_q6_mean"]) for x in c if x["rule"] == rule and x["kind"] == "null"]
        gas = [float(x["avg_q6_mean"]) for x in c if x["rule"] == rule and x["kind"] == "gas"]
        gap = min(v("fcc", "avg_q6_mean"), v("bcc", "avg_q6_mean")) - np.array(nul)
        acc = {y: [float(x["accuracy_averaged"]) for x in sep if x["rule"] == rule and float(x["sigma_over_a0"]) == y] for y in sig}
        pla = {y: [float(x["accuracy_plain"]) for x in sep if x["rule"] == rule and float(x["sigma_over_a0"]) == y] for y in sig}
        checks[rule] = {"criterion_1_fcc": fcc, "criterion_1_bcc": bcc, "criterion_2_mean_fcc": bool(mean_ok[0, 0]), "criterion_2_mean_bcc": bool(mean_ok[1, 0]),
                        "criterion_2_sd_fcc": bool(sd_ok[0, 0]), "criterion_2_sd_bcc": bool(sd_ok[1, 0]), "criterion_2_separation": acc[0.02][0] >= 0.99,
                        "criterion_3_null": bool(nul[0] < 0.20 and gap[0] >= 0.30),
                        "replicates_passing_of_20": {"mean_fcc": int(mean_ok[0].sum()), "mean_bcc": int(mean_ok[1].sum()), "sd_fcc": int(sd_ok[0].sum()), "sd_bcc": int(sd_ok[1].sum()),
                                                     "separation": int((np.array(acc[0.02]) >= 0.99).sum()), "null": int(((np.array(nul) < 0.2) & (gap >= 0.3)).sum())}}
        for y in sig:
            row = {"rule": rule, "sigma_over_a0": y}
            for phase in ("fcc", "bcc"):
                g = [x for x in b if x["rule"] == rule and x["phase"] == phase and float(x["sigma_over_a0"]) == y]
                for k in ("avg_q4_mean", "avg_q4_sd", "avg_q6_mean", "avg_q6_sd", "neighbors_mean"):
                    row[f"{phase}_{k}_replicate0"] = float(g[0][k])
                    row[f"{phase}_{k}_mean20"] = np.mean([float(x[k]) for x in g])
                row[f"{phase}_avg_q6_min_all"] = min(float(x["avg_q6_min"]) for x in g)
                h = [float(x[f"fraction_{phase}"]) for x in cna if x["phase"] == phase and float(x["sigma_over_a0"]) == y]
                row[f"{phase}_cna_correct_mean20"] = np.mean(h)
            row.update(accuracy_averaged_replicate0=acc[y][0], accuracy_averaged_mean20=np.mean(acc[y]), accuracy_averaged_min20=min(acc[y]), accuracy_plain_mean20=np.mean(pla[y]),
                       null_avg_q6_replicate0=nul[0], null_avg_q6_mean20=np.mean(nul), null_avg_q6_max20=max(nul), gas_avg_q6_mean20=np.mean(gas),
                       null_plain_q6_mean20=np.mean([float(x["q6_mean"]) for x in c if x["rule"] == rule and x["kind"] == "null"]),
                       null_avg_q6_max_atom=max(float(x["avg_q6_max"]) for x in c if x["rule"] == rule and x["kind"] == "null"))
            summary.append(row)
    write_csv("metrics_summary.csv", summary)
    finite = all(np.isfinite(float(v)) for rows in (a, b, sep, cna, c, summary) for r in rows for k, v in r.items() if k not in ("phase", "rule", "kind"))
    gaps = {k: json.loads(locate(f"stage-{k}.json").read_text())["max_abs_difference_from_scipy"] for k in ("ideal", "sweep", "null")}
    report = {"synthetic_data": True, "primary_rule": RULES[0], "criteria_primary": checks[RULES[0]], "criteria_all_rules": checks,
              "criterion_4_operational": {"finite_outputs": finite, "one_vs_two_slots": "not measured"}, "max_abs_difference_from_scipy": gaps}
    write_json("validation_report.json", report)
    print(json.dumps(report))
    finish("aggregate", t0)


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t0 = time.time()
    s, z = spec(), structures()
    sig = s["sigma_over_a0"]
    at, nl, m = read_csv("branch_b_atoms_replicate0.csv"), read_csv("branch_c_atoms_replicate0.csv"), read_csv("metrics_summary.csv")
    pick = lambda rows, k, **w: np.array([float(r[k]) for r in rows if all(r[a] == str(b) for a, b in w.items())])

    fig = plt.figure(figsize=(13, 4.8), constrained_layout=True)
    show = (("FCC, noise 0.04 a0", z["fcc_noisy"][0, 2], z["fcc_cell"][0], pick(at, "avg_q6", phase="fcc", sigma_over_a0=0.04)),
            ("BCC, noise 0.04 a0", z["bcc_noisy"][0, 2], z["bcc_cell"][0], pick(at, "avg_q6", phase="bcc", sigma_over_a0=0.04)),
            ("Random null", z["null_boxes"][0], z["null_cell"][0], pick(nl, "avg_q6", kind="null")))
    axes = []
    for k, (title, pos, side, val) in enumerate(show):
        ax = fig.add_subplot(1, 3, k + 1, projection="3d")
        im = ax.scatter(*(pos % side).T, c=val, cmap="viridis", vmin=0, vmax=0.6, s=45, edgecolor="black", linewidth=0.3, depthshade=False)
        ax.set(title=title, xlabel="x (Å)", ylabel="y (Å)", zlabel="z (Å)")
        ax.set_yticks([0, 8, 16])
        ax.set_box_aspect(None, zoom=1.12)
        ax.view_init(12, -70)
        axes.append(ax)
    fig.colorbar(im, ax=axes, label="averaged q6 of each atom", shrink=0.7)
    fig.savefig(OUT / "structures_3d.png", dpi=140)
    plt.close(fig)

    fig, axes = plt.subplots(1, 5, figsize=(16, 3.9), sharex=True, sharey=True, constrained_layout=True)
    for ax, x in zip(axes, sig):
        for kind, lab in (("null", "random null"),):
            ax.scatter(pick(nl, "avg_q4", kind=kind), pick(nl, "avg_q6", kind=kind), s=8, alpha=0.5, color=COL[kind], label=lab)
        for p in ("fcc", "bcc"):
            ax.scatter(pick(at, "avg_q4", phase=p, sigma_over_a0=x), pick(at, "avg_q6", phase=p, sigma_over_a0=x), s=12, alpha=0.6, color=COL[p], label=p.upper())
        ax.set(title=f"noise {x:.2f} a0", xlabel="averaged q4")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("averaged q6")
    axes[0].legend(fontsize=8, loc="center right")
    fig.savefig(OUT / "q4_q6_scatter.png", dpi=140)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4), constrained_layout=True)
    g = [r for r in m if r["rule"] == RULES[0]]
    f = lambda k, rows=g: np.array([float(r[k]) for r in rows])
    for p, mk in (("fcc", "o"), ("bcc", "s")):
        axes[0].errorbar(sig, f(f"{p}_avg_q6_mean_replicate0"), f(f"{p}_avg_q6_sd_replicate0"), marker=mk, capsize=3, color=COL[p], label=p.upper())
        axes[2].plot(sig, 100 * f(f"{p}_cna_correct_mean20"), mk + "--", color=COL[p], label=f"{p.upper()} identified by CNA")
    axes[0].axhline(float(g[0]["null_avg_q6_replicate0"]), color=COL["null"], ls=":", label="random null")
    axes[0].set(ylabel="averaged q6, mean and SD over atoms", title="Order parameter (adaptive rule)", ylim=(0, 0.65))
    for rule, col, mk in zip(RULES, ("#222222", "#228833", "#aa3377"), "o^v"):
        h = [r for r in m if r["rule"] == rule]
        axes[1].plot(sig, 100 * f("accuracy_averaged_mean20", h), mk + "-", color=col, label=f"{rule}, averaged")
        axes[1].plot(sig, 100 * f("accuracy_plain_mean20", h), mk + ":", color=col, alpha=0.6, label=f"{rule}, not averaged")
    axes[1].axhline(99, color="black", lw=0.7, ls="--")
    axes[1].set(ylabel="held-out accuracy (%)", title="FCC/BCC linear separation, mean of 20")
    axes[2].set(ylabel="atoms correctly identified (%)", title="Common Neighbor Analysis, mean of 20", ylim=(-3, 103))
    for ax in axes:
        ax.set(xlabel="noise per coordinate / a0", xticks=sig)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    fig.savefig(OUT / "thermal_noise_degradation.png", dpi=140)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.4), sharex=True, constrained_layout=True)
    bins = np.linspace(0, 0.8, 81)
    for ax, k, title in zip(axes, ("avg_q6", "q6"), ("Averaged over neighbors (used for the criteria)", "Not averaged")):
        for p in ("fcc", "bcc"):
            ax.hist(pick(at, k, phase=p, sigma_over_a0=0.08), bins, alpha=0.6, color=COL[p], label=f"{p.upper()}, noise 0.08 a0")
        ax.hist(pick(nl, k, kind="null"), bins, alpha=0.6, color=COL["null"], label="random null")
        ax.hist(pick(nl, k, kind="gas"), bins, histtype="step", color="#998800", lw=1.5, label="random gas, no minimum distance")
        ax.set(title=title, xlabel="averaged q6" if k == "avg_q6" else "q6", ylabel="atoms")
        ax.legend(fontsize=8)
    fig.savefig(OUT / "null_comparison_hist.png", dpi=140)
    plt.close(fig)

    names = ["structure_inputs.json", "synthetic_structures.npz", "branch_a_ideal_crystals.csv", "branch_b_thermal_sweep.csv", "branch_b_separation.csv", "branch_b_cna.csv",
             "branch_b_atoms_replicate0.csv", "branch_c_random_null.csv", "branch_c_atoms_replicate0.csv", "metrics_summary.csv", "validation_report.json"]
    names += [f"stage-{k}.json" for k in ("generate", "ideal", "sweep", "null", "aggregate")]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:
        for name in names:
            tar.add(locate(name), arcname=name)
    finish("render", t0)


if __name__ == "__main__":
    {"generate": generate, "ideal": ideal, "sweep": sweep, "random-null": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
