"""Edge-sampling degree bias on 512 synthetic ring+hub graphs. All data are synthetic and deterministic (no random numbers)."""
import csv, hashlib, itertools, json, os, sys, tarfile, time
from fractions import Fraction
from pathlib import Path

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SIZES = list(range(32, 64)); HUBS = list(range(1, 17)); SHARDS = 4
HEAD = ["graph_id", "ring_size", "hubs", "vertices", "edges", "unique_edges", "self_loops", "degree_sum_ok",
        "mean_degree_vertex_sampling", "mean_degree_edge_sampling", "difference", "variance_over_mean", "identity_exact",
        "mean_vertex_float", "mean_edge_float", "difference_float", "seconds"]


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(header); w.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as h:
        return list(csv.DictReader(h))


def graph(n, h):
    """Ring of n vertices 0..n-1 plus h hubs n..n+h-1, each linked to every ring vertex (no hub-hub edges)."""
    edges = [(i, (i + 1) % n) for i in range(n)]
    edges += [(n + k, i) for k in range(h) for i in range(n)]
    return n + h, [tuple(sorted(e)) for e in edges]


def analyse(gid, v, edges, n=0, h=0):
    t = time.perf_counter()
    uniq = set(edges)
    loops = sum(1 for a, b in edges if a == b)
    deg = [0] * v
    for a, b in edges:
        deg[a] += 1; deg[b] += 1
    e = len(edges)
    mv = Fraction(sum(deg), v)                       # uniform vertex sampling
    me = Fraction(sum(d * d for d in deg), 2 * e)     # uniform edge, uniform endpoint
    var = Fraction(sum(d * d for d in deg), v) - mv * mv
    ident = (me - mv) == var / mv
    return [gid, n, h, v, e, len(uniq), loops, int(sum(deg) == 2 * e), f"{mv.numerator}/{mv.denominator}",
            f"{me.numerator}/{me.denominator}", f"{(me - mv).numerator}/{(me - mv).denominator}",
            f"{(var / mv).numerator}/{(var / mv).denominator}", int(ident), f"{float(mv):.12f}", f"{float(me):.12f}",
            f"{float(me - mv):.12f}", f"{time.perf_counter() - t:.6f}"]


def configs():
    return [(i, n, h) for i, (n, h) in enumerate(itertools.product(SIZES, HUBS))]


def generate():
    write_csv("manifest.csv", ["graph_id", "ring_size", "hubs", "shard"], [(i, n, h, i % SHARDS) for i, n, h in configs()])


def shard(k):
    rows = []
    for i, n, h in configs():
        if i % SHARDS == k:
            v, e = graph(n, h); rows.append(analyse(i, v, e, n, h))
    write_csv(f"shard-{k}.csv", HEAD, rows)


def control():
    rows = []
    for n in SIZES:   # 2-regular ring: every degree equal, difference must be exactly zero
        rows.append(analyse(f"ring-{n}", n, [tuple(sorted((i, (i + 1) % n))) for i in range(n)], n, 0))
    for n in (8, 16, 32):   # complete graphs: regular as well
        rows.append(analyse(f"complete-{n}", n, list(itertools.combinations(range(n), 2)), n, 0))
    write_csv("control-regular.csv", HEAD, rows)


def aggregate():
    rows = []
    for k in range(SHARDS):
        rows += read_csv(f"shard-{k}.csv")
    rows.sort(key=lambda r: (int(r["ring_size"]), int(r["hubs"])))
    write_csv("graph-metrics.csv", HEAD, [[r[c] for c in HEAD] for r in rows])
    ctrl = read_csv("control-regular.csv")
    write_csv("control-regular.csv", HEAD, [[r[c] for c in HEAD] for r in ctrl])
    matrix = [[r for r in rows if r["ring_size"] == str(n)] for n in SIZES]
    write_csv("difference-matrix.csv", ["ring_size"] + [f"hubs_{h}" for h in HUBS],
              [[n] + [r["difference_float"] for r in m] for n, m in zip(SIZES, matrix)])
    ex = next(r for r in rows if r["ring_size"] == "32" and r["hubs"] == "1")
    checks = {
        "cases": len(rows), "cases_expected": 512,
        "all_edges_unique": all(r["edges"] == r["unique_edges"] for r in rows),
        "no_self_loops": all(r["self_loops"] == "0" for r in rows),
        "degree_sum_is_twice_edges": all(r["degree_sum_ok"] == "1" for r in rows),
        "identity_exact_all": all(r["identity_exact"] == "1" for r in rows),
        "difference_positive_all": all(Fraction(r["difference"]) > 0 for r in rows),
        "control_graphs": len(ctrl), "control_difference_zero": all(Fraction(r["difference"]) == 0 for r in ctrl),
        "example_32_1_vertex": ex["mean_degree_vertex_sampling"], "example_32_1_edge": ex["mean_degree_edge_sampling"],
        "example_matches_issue": ex["mean_degree_vertex_sampling"] == "128/33" and ex["mean_degree_edge_sampling"] == "41/4",
        "csv_sha256": hashlib.sha256((OUT / "graph-metrics.csv").read_bytes()).hexdigest(),
    }
    checks["passed"] = all(v for k, v in checks.items() if isinstance(v, bool))
    (OUT / "validation-report.json").write_text(json.dumps(checks, indent=2, sort_keys=True) + "\n")
    print(json.dumps(checks, indent=2))
    if not checks["passed"]:
        raise SystemExit("validation failed")


def render():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt, numpy as np
    rows = read_csv("graph-metrics.csv")
    M = np.array([[float(r["difference_float"]) for r in rows if r["ring_size"] == str(n)] for n in SIZES])
    R = np.array([[float(r["mean_degree_edge_sampling"].split("/")[0]) / float(r["mean_degree_edge_sampling"].split("/")[1]) /
                   (float(r["mean_degree_vertex_sampling"].split("/")[0]) / float(r["mean_degree_vertex_sampling"].split("/")[1]))
                   for r in rows if r["ring_size"] == str(n)] for n in SIZES])
    fig, ax = plt.subplots(figsize=(8, 6))
    im = ax.imshow(M, aspect="auto", origin="lower", extent=[0.5, 16.5, 31.5, 63.5], cmap="viridis")
    fig.colorbar(im, label="E[deg | edge sampling] - E[deg | vertex sampling]")
    ax.set_xlabel("hubs"); ax.set_ylabel("ring size"); ax.set_title("Degree bias for 512 synthetic ring+hub graphs")
    fig.tight_layout(); fig.savefig(OUT / "difference-heatmap.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 5))
    for i, n in enumerate(SIZES):
        if n in (32, 40, 48, 63):
            ax.plot(HUBS, R[i], marker="o", label=f"ring {n}")
    ax.set_xlabel("hubs"); ax.set_ylabel("edge-sampled / vertex-sampled mean degree"); ax.legend(); ax.grid(alpha=.3)
    ax.set_title("Apparent degree inflation from sampling edge endpoints")
    fig.tight_layout(); fig.savefig(OUT / "inflation-ratio.png", dpi=150); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    n, h = 32, 3
    ax = axes[0]
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
    xs, ys = np.cos(ang), np.sin(ang)
    for i in range(n):
        ax.plot([xs[i], xs[(i + 1) % n]], [ys[i], ys[(i + 1) % n]], color="#999", lw=1)
    hub_xy = [(-0.25 + 0.25 * k, 0.0) for k in range(h)]
    for hx, hy in hub_xy:
        for i in range(n):
            ax.plot([hx, xs[i]], [hy, ys[i]], color="#ee6677", lw=.2, alpha=.5)
    ax.scatter(xs, ys, s=12, color="#4477aa"); ax.scatter(*zip(*hub_xy), s=60, color="#cc3311", zorder=3)
    ax.set_aspect("equal"); ax.axis("off"); ax.set_title("Example (synthetic): ring of 32 with 3 hubs")
    ax = axes[1]
    degs = [2 + h] * n + [n] * h
    ax.hist(degs, bins=range(0, 36), color="#4477aa")
    ax.axvline(sum(degs) / len(degs), color="k", ls="--", label="vertex sampling mean")
    ax.axvline(sum(d * d for d in degs) / sum(degs), color="#cc3311", ls="--", label="edge sampling mean")
    ax.set_xlabel("degree"); ax.set_ylabel("vertices"); ax.legend(); ax.set_title("Degree distribution")
    fig.tight_layout(); fig.savefig(OUT / "example-graph-and-degrees.png", dpi=150); plt.close(fig)
    names = ["graph-metrics.csv", "control-regular.csv", "difference-matrix.csv", "validation-report.json", "manifest.csv"]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as b:
        for name in names:
            p = locate(name); info = b.gettarinfo(str(p), arcname=name); info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            with open(p, "rb") as f:
                b.addfile(info, f)


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "shard":
        shard(int(sys.argv[2]))
    else:
        {"generate": generate, "control": control, "aggregate": aggregate, "render": render}[c]()
