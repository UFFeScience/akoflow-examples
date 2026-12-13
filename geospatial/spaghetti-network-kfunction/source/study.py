"""spaghetti network-distance / K-function study. All data are deterministic synthetic (seed 42)."""
import csv, hashlib, json, os, sys, tarfile, time
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SEED = 42
GRID = 10          # 10 x 10 nodes
L = 100.0          # edge length (m)
NPTS = 60
NSTEPS = 20
PERMS = 99
PATTERNS = {"tight": 25.0, "moderate": 90.0, "csr": None}


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for r, _d, files in os.walk("inputs"):
        if name in files:
            return Path(r) / name
    raise SystemExit("Missing input " + name)


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(header); w.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as h:
        return list(csv.DictReader(h))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def build_network():
    import geopandas as gpd
    from shapely.geometry import LineString
    import spaghetti
    rows = read_csv("lattice-edges.csv")
    gdf = gpd.GeoDataFrame({"id": range(len(rows))},
                           geometry=[LineString([(float(r["x1"]), float(r["y1"])), (float(r["x2"]), float(r["y2"]))]) for r in rows])
    return spaghetti.Network(in_data=gdf)


def pattern_gdf(name):
    import geopandas as gpd
    from shapely.geometry import Point
    rows = [r for r in read_csv("patterns.csv") if r["pattern"] == name]
    return gpd.GeoDataFrame({"id": range(len(rows))}, geometry=[Point(float(r["x"]), float(r["y"])) for r in rows])


def timed_s(t0):
    return f"{time.perf_counter() - t0:.3f}"


def generate():
    import spaghetti, libpysal, geopandas, shapely, scipy
    edges = []
    for i in range(GRID):
        for j in range(GRID):
            if i + 1 < GRID: edges.append([i * L, j * L, (i + 1) * L, j * L])
            if j + 1 < GRID: edges.append([i * L, j * L, i * L, (j + 1) * L])
    write_csv("lattice-edges.csv", ["x1", "y1", "x2", "y2"], edges)
    rng = np.random.default_rng(SEED)
    span = (GRID - 1) * L
    rows = []
    centers = rng.uniform(0.15 * span, 0.85 * span, size=(3, 2))
    for name, sd in PATTERNS.items():
        if sd is None:
            ei = rng.integers(0, len(edges), size=NPTS); tt = rng.uniform(0, 1, size=NPTS)
            e = np.array(edges, dtype=float)[ei]
            pts = np.stack([e[:, 0] + tt * (e[:, 2] - e[:, 0]), e[:, 1] + tt * (e[:, 3] - e[:, 1])], axis=1)
        else:
            c = centers[np.arange(NPTS) % 3]
            pts = np.clip(c + rng.normal(0, sd, size=(NPTS, 2)), 0, span)
        for k, (x, y) in enumerate(pts):
            rows.append([name, k, f"{x:.6f}", f"{y:.6f}"])
    write_csv("patterns.csv", ["pattern", "id", "x", "y"], rows)
    write_csv("datasets.csv", ["file", "description", "n", "seed", "data_origin", "sha256"], [
        ["lattice-edges.csv", f"{GRID}x{GRID} orthogonal lattice, edge {L:g} m", len(edges), SEED, "synthetic", sha(OUT / "lattice-edges.csv")],
        ["patterns.csv", "tight / moderate clusters and CSR, 60 points each", len(rows), SEED, "synthetic", sha(OUT / "patterns.csv")]])
    write_csv("versions.csv", ["package", "version"], [[m.__name__, m.__version__] for m in (spaghetti, libpysal, geopandas, shapely, scipy, np)])


def network_distances():
    import geopandas as gpd
    from shapely.geometry import Point
    t0 = time.perf_counter()
    ntw = build_network()
    nodes = [(i * L, j * L) for i in range(GRID) for j in range(GRID)]
    ntw.snapobservations(gpd.GeoDataFrame({"id": range(len(nodes))}, geometry=[Point(p) for p in nodes]), "nodes", attribute=False)
    d = ntw.allneighbordistances("nodes")
    d = np.where(np.eye(len(nodes), dtype=bool), 0.0, d)  # spaghetti leaves self-distance NaN (undefined); set to 0 explicitly
    xy = np.array(nodes)
    manh = np.abs(xy[:, None, :] - xy[None, :, :]).sum(axis=2)
    euc = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(axis=2))
    off = ~np.eye(len(nodes), dtype=bool)
    circ = d[off] / euc[off]
    write_csv("distance-metrics.csv", ["metric", "value"], [
        ["n_nodes", len(nodes)], ["max_abs_error_vs_manhattan_m", f"{np.abs(d - manh).max():.3e}"],
        ["max_asymmetry_m", f"{np.abs(d - d.T).max():.3e}"], ["max_abs_diagonal_m", f"{np.abs(np.diag(d)).max():.3e}"],
        ["min_circuity", f"{circ.min():.12f}"], ["mean_circuity", f"{circ.mean():.6f}"], ["max_circuity", f"{circ.max():.6f}"],
        ["pairs", int(off.sum())]])
    write_csv("circuity-pairs.csv", ["euclidean_m", "network_m"],
              [[f"{a:.4f}", f"{b:.4f}"] for a, b in zip(euc[off][::7], d[off][::7])])
    write_csv("timings-distances.csv", ["step", "seconds"], [["distance_matrix", timed_s(t0)]])


def kfun(name):
    ntw = build_network()
    ntw.snapobservations(pattern_gdf(name), name, attribute=False)
    np.random.seed(SEED)
    k = ntw.GlobalAutoK(ntw.pointpatterns[name], nsteps=NSTEPS, permutations=PERMS, distribution="uniform")
    return ntw, k


def k_rows(name, k):
    return [[name, f"{x:.4f}", f"{o:.6f}", f"{lo:.6f}", f"{hi:.6f}"]
            for x, o, lo, hi in zip(k.xaxis, k.observed, k.lowerenvelope, k.upperenvelope)]


def k_function_sweep():
    t0 = time.perf_counter(); rows = []
    for name in ("tight", "moderate"):
        _n, k = kfun(name); rows += k_rows(name, k)
    write_csv("k-function-clustered.csv", ["pattern", "distance_m", "observed", "lower_envelope", "upper_envelope"], rows)
    write_csv("timings-kfunction.csv", ["step", "seconds"], [["k_function_2_patterns", timed_s(t0)]])


def csr_null():
    t0 = time.perf_counter()
    ntw, k = kfun("csr")
    write_csv("k-function-csr.csv", ["pattern", "distance_m", "observed", "lower_envelope", "upper_envelope"], k_rows("csr", k))
    d = ntw.allneighbordistances("csr")
    d = np.where(np.eye(len(d), dtype=bool), 0.0, d)  # self-distance NaN set to 0 explicitly
    write_csv("csr-distance-checks.csv", ["metric", "value"], [
        ["max_asymmetry_m", f"{np.abs(d - d.T).max():.3e}"], ["max_abs_diagonal_m", f"{np.abs(np.diag(d)).max():.3e}"], ["n_points", len(d)]])
    write_csv("timings-csr.csv", ["step", "seconds"], [["csr_k_function", timed_s(t0)]])


def stats(rows):
    obs = np.array([float(r["observed"]) for r in rows]); lo = np.array([float(r["lower_envelope"]) for r in rows])
    hi = np.array([float(r["upper_envelope"]) for r in rows])
    return float((obs > hi).mean()), float((obs - hi).max()), float(((obs >= lo) & (obs <= hi)).mean())


def aggregate():
    dm = {r["metric"]: float(r["value"]) for r in read_csv("distance-metrics.csv")}
    ck = read_csv("k-function-clustered.csv"); cs = read_csv("k-function-csr.csv")
    cc = {r["metric"]: float(r["value"]) for r in read_csv("csr-distance-checks.csv")}
    sel = lambda n: [r for r in ck if r["pattern"] == n]
    tf, tp, _ = stats(sel("tight")); mf, mp, _ = stats(sel("moderate")); _, _, cin = stats(cs)
    allv = [float(v) for r in ck + cs for v in (r["observed"], r["lower_envelope"], r["upper_envelope"])]
    checks = [
        ("exact_manhattan_distance", dm["max_abs_error_vs_manhattan_m"] <= 1e-6 and dm["max_asymmetry_m"] <= 1e-9 and dm["max_abs_diagonal_m"] == 0,
         f"max error {dm['max_abs_error_vs_manhattan_m']:.2e} m, asymmetry {dm['max_asymmetry_m']:.2e} m, diagonal {dm['max_abs_diagonal_m']:.2e} m"),
        ("circuity_at_least_one", dm["min_circuity"] >= 1 - 1e-9, f"min circuity {dm['min_circuity']:.12f}, mean {dm['mean_circuity']:.4f}"),
        ("tight_exceeds_envelope_half_of_steps", tf >= 0.5, f"tight exceeds upper envelope at {tf * 100:.0f}% of {NSTEPS} steps"),
        ("tight_peak_excess_gt_moderate", tp > mp, f"peak excess tight {tp:.3f} vs moderate {mp:.3f} (moderate exceeds at {mf * 100:.0f}% of steps)"),
        ("csr_within_envelope_90pct", cin >= 0.9, f"CSR inside 95% envelope at {cin * 100:.0f}% of steps"),
        ("csr_distance_matrix_symmetric", cc["max_asymmetry_m"] <= 1e-9 and cc["max_abs_diagonal_m"] == 0, f"asymmetry {cc['max_asymmetry_m']:.2e} m"),
        ("finite_outputs", bool(np.isfinite(allv).all()), f"{len(allv)} K values finite"),
    ]
    write_csv("validation.csv", ["criterion", "passed", "detail"], [[n, int(bool(ok)), d] for n, ok, d in checks])
    rep = {"seed": SEED, "all_criteria_passed": all(bool(ok) for _, ok, _ in checks),
           "criteria": [{"name": n, "passed": bool(ok), "detail": d} for n, ok, d in checks]}
    (OUT / "validation-report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    write_csv("k-summary.csv", ["pattern", "fraction_steps_above_upper", "peak_excess_over_upper", "fraction_steps_inside_envelope"],
              [[n, *[f"{v:.4f}" for v in stats(r)]] for n, r in (("tight", sel("tight")), ("moderate", sel("moderate")), ("csr", cs))])
    print("criteria passed:", rep["all_criteria_passed"])


BUNDLE = ("datasets.csv", "versions.csv", "lattice-edges.csv", "patterns.csv", "distance-metrics.csv", "circuity-pairs.csv",
          "k-function-clustered.csv", "k-function-csr.csv", "csr-distance-checks.csv", "k-summary.csv", "validation.csv",
          "validation-report.json", "timings-distances.csv", "timings-kfunction.csv", "timings-csr.csv")


def render():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    edges = read_csv("lattice-edges.csv"); pats = read_csv("patterns.csv")
    colors = {"tight": "#ee6677", "moderate": "#ccbb44", "csr": "#4477aa"}
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.6))
    for ax, name in zip(axes, PATTERNS):
        for e in edges:
            ax.plot([float(e["x1"]), float(e["x2"])], [float(e["y1"]), float(e["y2"])], color="#bbbbbb", lw=0.8, zorder=1)
        p = [r for r in pats if r["pattern"] == name]
        ax.scatter([float(r["x"]) for r in p], [float(r["y"]) for r in p], s=16, color=colors[name], zorder=2)
        ax.set_title(f"{name} pattern (synthetic)"); ax.set_aspect("equal"); ax.axis("off")
    fig.suptitle("Synthetic 10x10 street lattice (100 m edges) and point patterns")
    fig.tight_layout(); fig.savefig(OUT / "network-and-patterns.png", dpi=150); plt.close(fig)
    rows = read_csv("k-function-clustered.csv") + read_csv("k-function-csr.csv")
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2), sharey=False)
    for ax, name in zip(axes, PATTERNS):
        r = [x for x in rows if x["pattern"] == name]; x = [float(a["distance_m"]) for a in r]
        ax.fill_between(x, [float(a["lower_envelope"]) for a in r], [float(a["upper_envelope"]) for a in r], color="#cccccc", label="95% CSR envelope (99 perm.)")
        ax.plot(x, [float(a["observed"]) for a in r], color=colors[name], marker="o", ms=3, label="observed K(r)")
        ax.set_title(name); ax.set_xlabel("network distance (m)"); ax.set_ylabel("K(r)"); ax.legend(fontsize=7)
    fig.suptitle("Global network K-function vs Monte Carlo CSR envelope")
    fig.tight_layout(); fig.savefig(OUT / "k-function-envelopes.png", dpi=150); plt.close(fig)
    pr = read_csv("circuity-pairs.csv"); eu = np.array([float(a["euclidean_m"]) for a in pr]); nw = np.array([float(a["network_m"]) for a in pr])
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    axes[0].scatter(eu, nw, s=4, alpha=0.4, color="#228833"); m = eu.max()
    axes[0].plot([0, m], [0, m], "k--", lw=1, label="network = Euclidean"); axes[0].plot([0, m * 2 ** .5], [0, m * 2 ** .5], color="#aaa", lw=0)
    axes[0].set_xlabel("Euclidean distance (m)"); axes[0].set_ylabel("network distance (m)"); axes[0].legend(); axes[0].set_title("Node pairs (subsample)")
    axes[1].hist(nw / eu, bins=30, color="#aa3377"); axes[1].set_xlabel("circuity = network / Euclidean"); axes[1].set_title("Circuity distribution (min 1, max sqrt 2)")
    fig.tight_layout(); fig.savefig(OUT / "circuity-distribution.png", dpi=150); plt.close(fig)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as t:
        for n in BUNDLE:
            t.add(locate(n), arcname=n)


if __name__ == "__main__":
    {"generate": generate, "distances": network_distances, "kfunction": k_function_sweep, "csr-null": csr_null,
     "aggregate": aggregate, "render": render}[sys.argv[1]]()
