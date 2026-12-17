"""Sparse sensor placement with PySensors: SSPOR against random placement, sensor-budget sweep and white-noise null. Synthetic data."""
import csv
import json
import os
import resource
import sys
import tarfile
import time
import warnings
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SPEC = {
    "synthetic": True,
    "grid": [24, 24], "n_snapshots": 240, "n_train": 180, "split": "first 180 snapshots train, last 60 test",
    "seed": 42, "null_seed": 1042, "noise_sigma": 0.05,
    "sinusoidal_modes_kx_ky": [[1, 1], [2, 1], [1, 3], [3, 2]],
    "gaussian_modes_x_y_width": [[0.25, 0.30, 0.12], [0.75, 0.25, 0.10], [0.30, 0.75, 0.09], [0.70, 0.70, 0.14]],
    "mode_amplitudes": [1.0, 0.8, 0.65, 0.5, 0.9, 0.7, 0.55, 0.45],
    "temporal_coefficients": "sum of 3 sinusoids with random phase and 2 to 12 cycles over the record, scaled to unit variance",
    "n_basis_modes": 12, "svd_random_state": 42, "fit_seed": 42,
    "n_sensors": 12, "budgets": [4, 8, 12, 16, 24],
    "random_seeds": list(range(10)), "extra_random_sets": 1000, "extra_random_seed": 2042,
    "methods": {"known_noise": "predict(noise=0.05), primary", "package_default": "predict() with noise=None", "unregularized": "predict(method='unregularized')"},
}
METHODS = list(SPEC["methods"])
NICE = {"known_noise": "regularized, known noise (primary)", "package_default": "package default", "unregularized": "unregularized"}


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def load():
    s = json.loads(locate("field_inputs.json").read_text())
    with np.load(locate("synthetic_fields.npz")) as z:
        return s, z["field"].astype(float), z["null"].astype(float)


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


def prepare():
    t0 = time.time()
    s = SPEC
    rng = np.random.default_rng(s["seed"])
    ny, nx = s["grid"]
    y, x = np.meshgrid((np.arange(ny) + 0.5) / ny, (np.arange(nx) + 0.5) / nx, indexing="ij")
    modes = [np.sin(np.pi * kx * x) * np.sin(np.pi * ky * y) for kx, ky in s["sinusoidal_modes_kx_ky"]]
    modes += [np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * w ** 2)) for cx, cy, w in s["gaussian_modes_x_y_width"]]
    modes = np.array([m.ravel() / np.abs(m).max() for m in modes])
    t = np.arange(s["n_snapshots"]) / s["n_snapshots"]
    coef = []
    for amp in s["mode_amplitudes"]:
        c = sum(np.sin(2 * np.pi * f * t + p) for f, p in zip(rng.uniform(2, 12, 3), rng.uniform(0, 2 * np.pi, 3)))
        coef.append(amp * (c - c.mean()) / c.std())
    clean = np.array(coef).T @ modes
    field = clean + rng.normal(0, s["noise_sigma"], clean.shape)
    null = np.random.default_rng(s["null_seed"]).normal(0, field.std(), field.shape)
    np.savez(OUT / "synthetic_fields.npz", field=field.astype(np.float32), null=null.astype(np.float32))
    write_json("field_inputs.json", s)
    finish("generate", t0, field_std=float(field.std()), null_std=float(null.std()), modes_rank=int(np.linalg.matrix_rank(modes)),
           noise_share_of_field_norm=float(np.linalg.norm(field - clean) / np.linalg.norm(field)))


def fitted(train, s, n):
    from pysensors.basis import SVD
    from pysensors.optimizers import QR
    from pysensors.reconstruction import SSPOR
    return SSPOR(basis=SVD(n_basis_modes=s["n_basis_modes"], random_state=s["svd_random_state"]), optimizer=QR(), n_sensors=n).fit(train, seed=s["fit_seed"])


def rel(test, pred):
    return float(np.linalg.norm(test - pred) / np.linalg.norm(test))


def errors(model, test, s, methods=METHODS):
    """Held-out relative Frobenius error for each reconstruction method, using the model's current sensors."""
    readings = test[:, model.selected_sensors]
    kw = {"known_noise": {"noise": s["noise_sigma"]}, "package_default": {}, "unregularized": {"method": "unregularized"}}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # the default method warns that noise is None, which is intended here
        return {m: rel(test, model.predict(readings, **kw[m])) for m in methods}


def floor(model, test):
    b = model.basis_matrix_
    return rel(test, test @ b @ b.T)


def cond(model):
    return float(np.linalg.cond(model.basis_matrix_[model.selected_sensors]))


def random_model(train, s, n, sets):
    """Same fitted basis and predictor; only the sensor positions are replaced."""
    model = fitted(train, s, n)
    for sensors in sets:
        model.ranked_sensors_ = np.asarray(sensors)
        yield model


def baseline():
    t0 = time.time()
    s, field, _ = load()
    train, test = field[:s["n_train"]], field[s["n_train"]:]
    n, size = s["n_sensors"], field.shape[1]
    model, again = fitted(train, s, n), fitted(train, s, n)
    e, e2 = errors(model, test, s), errors(again, test, s)
    rows = [{"placement": "SSPOR", "seed": s["fit_seed"], **{f"err_{m}": e[m] for m in METHODS}, "condition_number": cond(model)}]
    sets = [np.random.default_rng(k).choice(size, n, replace=False) for k in s["random_seeds"]]
    for k, r in zip(s["random_seeds"], random_model(train, s, n, sets)):
        rows.append({"placement": "random", "seed": k, **{f"err_{m}": v for m, v in errors(r, test, s).items()}, "condition_number": cond(r)})
    write_csv("branch_a_sspor_vs_random.csv", rows)
    nx = s["grid"][1]
    write_csv("sensor_locations.csv", [{"placement": p, "order": i + 1, "index": int(v), "row": int(v) // nx, "column": int(v) % nx}
                                       for p, chosen in (("SSPOR", model.selected_sensors), ("random seed 0", sets[0])) for i, v in enumerate(chosen)])
    rng = np.random.default_rng(s["extra_random_seed"])
    many = [rng.choice(size, n, replace=False) for _ in range(s["extra_random_sets"])]
    write_csv("random_placement_distribution.csv", [{"set": i, **{f"err_{m}": v for m, v in errors(r, test, s).items()}, "condition_number": cond(r)}
                                                    for i, r in enumerate(random_model(train, s, n, many))])
    pred = model.predict(test[:, model.selected_sensors], noise=s["noise_sigma"])
    np.savez(OUT / "example_reconstruction.npz", truth=test[30].astype(np.float32), sspor=pred[30].astype(np.float32))
    finish("baseline", t0, floor_rank12_projection=floor(model, test), sensors=[int(v) for v in model.selected_sensors],
           repeat_sensors_identical=bool(np.array_equal(model.selected_sensors, again.selected_sensors)),
           repeat_abs_diff=max(abs(e[m] - e2[m]) for m in METHODS), singular_values=[float(v) for v in model.singular_values])


def sweep():
    t0 = time.time()
    s, field, _ = load()
    train, test = field[:s["n_train"]], field[s["n_train"]:]
    rows = []
    for n in s["budgets"]:
        model = fitted(train, s, n)
        rows.append({"placement": "SSPOR", "n_sensors": n, "seed": s["fit_seed"], **{f"err_{m}": v for m, v in errors(model, test, s).items()},
                     "condition_number": cond(model), "floor_rank12_projection": floor(model, test)})
        sets = [np.random.default_rng(k).choice(field.shape[1], n, replace=False) for k in s["random_seeds"]]
        for k, r in zip(s["random_seeds"], random_model(train, s, n, sets)):
            rows.append({"placement": "random", "n_sensors": n, "seed": k, **{f"err_{m}": v for m, v in errors(r, test, s).items()},
                         "condition_number": cond(r), "floor_rank12_projection": floor(r, test)})
    write_csv("branch_b_budget_sweep.csv", rows)
    finish("sweep", t0)


def null():
    t0 = time.time()
    s, _, noise = load()
    train, test = noise[:s["n_train"]], noise[s["n_train"]:]
    model = fitted(train, s, s["n_sensors"])
    write_csv("branch_c_white_noise_null.csv", [{"placement": "SSPOR", "n_sensors": s["n_sensors"], **{f"err_{m}": v for m, v in errors(model, test, s).items()},
                                                 "condition_number": cond(model), "floor_rank12_projection": floor(model, test)}])
    finish("null", t0)


def aggregate():
    t0 = time.time()
    s = json.loads(locate("field_inputs.json").read_text())
    a, b, c = (read_csv(n) for n in ("branch_a_sspor_vs_random.csv", "branch_b_budget_sweep.csv", "branch_c_white_noise_null.csv"))
    many = read_csv("random_placement_distribution.csv")
    stage = json.loads(locate("stage-baseline.json").read_text())
    summary, checks = [], {}
    for m in METHODS:
        key = f"err_{m}"
        ss = float(a[0][key])
        rnd = np.array([float(r[key]) for r in a[1:]])
        dist = np.array([float(r[key]) for r in many])
        sw = {n: float(next(r[key] for r in b if r["placement"] == "SSPOR" and int(r["n_sensors"]) == n)) for n in s["budgets"]}
        nul = float(c[0][key])
        gain = 1 - ss / rnd.mean()
        summary.append({"method": m, "err_sspor_12": ss, "err_random_mean_10": rnd.mean(), "err_random_min_10": rnd.min(), "err_random_max_10": rnd.max(),
                        "improvement": gain, "err_random_median_1000": np.median(dist), "share_of_1000_random_sets_better_than_sspor": (dist < ss).mean(),
                        **{f"err_sspor_{n}_sweep": v for n, v in sw.items()}, "err_null_12": nul, "null_minus_sspor": nul - ss})
        checks[m] = {"criterion_2_advantage": bool(ss <= 0.25 and gain >= 0.15), "criterion_3_sweep": bool(sw[24] < sw[8] < sw[4]),
                     "decreases_at_every_step": bool(all(y < x for x, y in zip(list(sw.values()), list(sw.values())[1:]))),
                     "criterion_4_null": bool(nul >= 0.85 and nul - ss >= 0.60)}
    write_csv("metrics_summary.csv", summary)
    p = summary[0]
    finite = all(np.isfinite(float(v)) for rows in (a, b, c, many, summary) for r in rows for k, v in r.items() if k not in ("placement", "method"))
    report = {"synthetic_data": True, "primary_method": METHODS[0],
              "criterion_1_deterministic": {"passed": stage["repeat_sensors_identical"] and stage["repeat_abs_diff"] == 0.0, "abs_diff": stage["repeat_abs_diff"]},
              "criterion_2_advantage_over_random": {"passed": checks[METHODS[0]]["criterion_2_advantage"], "err_sspor": p["err_sspor_12"], "err_random_mean": p["err_random_mean_10"], "improvement": p["improvement"]},
              "criterion_3_budget_sweep": {"passed": checks[METHODS[0]]["criterion_3_sweep"], "errors": {str(n): p[f"err_sspor_{n}_sweep"] for n in s["budgets"]}},
              "criterion_4_null_separation": {"passed": checks[METHODS[0]]["criterion_4_null"], "err_null": p["err_null_12"], "difference": p["null_minus_sspor"]},
              "criterion_5_operational": {"finite_outputs": finite, "one_vs_two_slots": "not measured"},
              "floor_rank12_projection": stage["floor_rank12_projection"], "sensitivity_all_methods": checks}
    write_json("validation_report.json", report)
    print(json.dumps(report, default=lambda v: v.item()))
    finish("aggregate", t0)


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t0 = time.time()
    s = json.loads(locate("field_inputs.json").read_text())
    ny, nx = s["grid"]
    loc, a, b, c = (read_csv(n) for n in ("sensor_locations.csv", "branch_a_sspor_vs_random.csv", "branch_b_budget_sweep.csv", "branch_c_white_noise_null.csv"))
    many = read_csv("random_placement_distribution.csv")
    with np.load(locate("example_reconstruction.npz")) as z:
        truth, pred = z["truth"].reshape(ny, nx).astype(float), z["sspor"].reshape(ny, nx).astype(float)
    top = np.abs(truth).max()
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4), constrained_layout=True)
    for ax, img, title in zip(axes, (truth, pred, pred - truth), ("Held-out snapshot and sensors", "SSPOR reconstruction from 12 sensors", "Reconstruction minus snapshot")):
        im = ax.imshow(img, cmap="RdBu_r", vmin=-top, vmax=top, origin="lower")
        ax.set(title=title, xlabel="column", ylabel="row")
    for name, mk, col in (("SSPOR", "o", "black"), ("random seed 0", "x", "#117733")):
        g = [r for r in loc if r["placement"] == name]
        axes[0].scatter([int(r["column"]) for r in g], [int(r["row"]) for r in g], marker=mk, s=55, color=col, label=name)
    axes[0].legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, fontsize=9)
    fig.colorbar(im, ax=axes, label="field value (arbitrary units)", shrink=0.85)
    fig.savefig(OUT / "sensor_locations_2d.png", dpi=140)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10.5, 5), constrained_layout=True)
    n = s["budgets"]
    for m, col, mk in zip(METHODS, ("#4477aa", "#ee6677", "#228833"), "os^"):
        ax.plot(n, [float(r[f"err_{m}"]) for r in b if r["placement"] == "SSPOR"], mk + "-", color=col, label="SSPOR, " + NICE[m])
    q = np.array([[float(r["err_known_noise"]) for r in b if r["placement"] == "random" and int(r["n_sensors"]) == k] for k in n])
    ax.plot(n, q.mean(1), "d--", color="grey", label="random, mean of 10 (primary method)")
    ax.fill_between(n, q.min(1), q.max(1), color="grey", alpha=0.2, label="random, range of 10")
    ax.axhline(float(b[0]["floor_rank12_projection"]), color="black", ls=":", label="best possible with 12 modes")
    ax.set(yscale="log", xlabel="number of sensors", ylabel="held-out relative error", xticks=n, title="Reconstruction error against sensor budget")
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8, loc="center left", bbox_to_anchor=(1.01, 0.5))
    fig.savefig(OUT / "reconstruction_error_sweep.png", dpi=140)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), constrained_layout=True)
    ss, rnd = float(a[0]["err_known_noise"]), [float(r["err_known_noise"]) for r in a[1:]]
    nul = float(c[0]["err_known_noise"])
    vals = [ss, np.mean(rnd), nul]
    axes[0].bar(range(3), vals, color=["#4477aa", "#bbbbbb", "#ccbb44"])
    axes[0].scatter([1] * len(rnd), rnd, color="black", s=14, zorder=3, label="10 random sets")
    for i, v in enumerate(vals):
        axes[0].text(i + 0.08, v, f"{v:.3f}", ha="left", va="bottom")
    axes[0].axhline(0.25, color="#4477aa", ls="--", lw=1, label="SSPOR limit, 0.25")
    axes[0].axhline(0.85, color="#998800", ls="--", lw=1, label="null limit, 0.85")
    axes[0].set_xticks(range(3), ["SSPOR", "random mean", "SSPOR on\nwhite noise"])
    axes[0].set(ylabel="held-out relative error", title="12 sensors, primary method", ylim=(0, max(vals + rnd) * 1.12))
    axes[0].legend(fontsize=8, loc="upper left")
    d = np.array([float(r["err_known_noise"]) for r in many])
    axes[1].hist(d, bins=np.geomspace(min(d.min(), ss) * 0.95, d.max() * 1.02, 45), color="#bbbbbb", edgecolor="white")
    axes[1].axvline(ss, color="#4477aa", lw=2, label=f"SSPOR, {ss:.3f}")
    axes[1].set(xscale="log", xlabel="held-out relative error", ylabel="random sets", title=f"{len(d)} random sensor sets")
    axes[1].legend()
    fig.savefig(OUT / "sspor_vs_random_vs_null.png", dpi=140)
    plt.close(fig)

    names = ["field_inputs.json", "synthetic_fields.npz", "branch_a_sspor_vs_random.csv", "sensor_locations.csv", "random_placement_distribution.csv", "example_reconstruction.npz",
             "branch_b_budget_sweep.csv", "branch_c_white_noise_null.csv", "metrics_summary.csv", "validation_report.json"]
    names += [f"stage-{k}.json" for k in ("generate", "baseline", "sweep", "null", "aggregate")]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:
        for name in names:
            tar.add(locate(name), arcname=name)
    finish("render", t0)


if __name__ == "__main__":
    {"generate": prepare, "baseline": baseline, "sweep": sweep, "white-noise-null": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
