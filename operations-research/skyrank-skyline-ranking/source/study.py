"""SkyRank skyline-ranking study. All data are deterministic synthetic tables (seed 42)."""
import csv
import hashlib
import itertools
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 42
N = 1000
KINDS = ("correlated", "independent", "anticorrelated")
DIMS = (3, 4, 5)
TOPK = 10
NULL_ID = 1


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as handle:
        return list(csv.DictReader(handle))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def table_seed(kind, d):
    return SEED + 10 * d + KINDS.index(kind)


def generate_table(kind, n, d, seed):
    """Börzsönyi-style synthetic distributions in [0.01, 1]^d (smaller is better; no exact zeros)."""
    rng = np.random.default_rng(seed)
    if kind == "independent":
        return 0.01 + 0.99 * rng.random((n, d))
    if kind == "correlated":
        base = 0.1 + 0.8 * rng.random((n, 1))
        return np.clip(base + rng.normal(0.0, 0.03, (n, d)), 0.01, 1.0)
    share = rng.random((n, d))
    share = share / share.sum(axis=1, keepdims=True)
    level = np.clip(0.5 + rng.normal(0.0, 0.03, (n, 1)), 0.0, 1.0)
    return np.clip(share * level * d, 0.01, 1.0)


def skyline_ids(rel):
    ids = list(rel)
    pts = np.array([rel[i] for i in ids])
    keep = []
    for k, p in enumerate(pts):
        dominated = np.any(np.all(pts <= p, axis=1) & np.any(pts < p, axis=1))
        if not dominated:
            keep.append(ids[k])
    return keep


def load_relation(name):
    rel = {}
    for row in read_csv(name):
        rel[int(row["id"])] = tuple(float(row[c]) for c in row if c != "id")
    return rel


def algorithms():
    from Algorithms.CoskyAlgorithme import CoskyAlgorithme
    from Algorithms.DpIdpDh import DpIdpDh
    from Algorithms.RankSky import RankSky
    from Utils.Preference import Preference

    def pref(rel):
        return [Preference.MIN] * len(next(iter(rel.values())))

    def dpidp(rel):
        ids = list(rel)
        model = DpIdpDh(dict(rel))
        return {ids[k - 1]: float(v) for k, v in model.score.items()}

    def cosky(rel):
        model = CoskyAlgorithme(dict(rel), pref(rel))
        return {k: float(v[-1]) for k, v in model.s.items()}

    def ranksky(rel):
        model = RankSky(dict(rel), pref(rel))
        return {k: float(v[-1]) for k, v in model.score.items()}

    return {"dp-idp": dpidp, "cosky": cosky, "ranksky": ranksky}


def deepsky_topk(rel, k):
    from Algorithms.CoskyAlgorithme import CoskyAlgorithme
    from Algorithms.DeepSky import DeepSky
    from Utils.Preference import Preference

    d = len(next(iter(rel.values())))
    path = OUT / "deepsky-work.db"
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    cols = ", ".join(f"Col_{i} REAL" for i in range(d))
    con.execute(f"CREATE TABLE Pokemon (RowId INTEGER PRIMARY KEY, {cols})")
    for key, vals in rel.items():
        con.execute("INSERT INTO Pokemon VALUES (" + ",".join("?" * (d + 1)) + ")", (key, *vals))
    con.commit()
    con.close()
    model = DeepSky(str(path), k, CoskyAlgorithme, [Preference.MIN] * d)
    path.unlink()
    ranked = sorted(model.topK.items(), key=lambda kv: (-kv[1][-1], kv[0]))
    return [(key, float(vals[-1])) for key, vals in ranked]


def timed(fn, *args):
    t0 = time.perf_counter()
    value = fn(*args)
    return value, time.perf_counter() - t0


def ranked(scores):
    order = sorted(scores.items(), key=lambda kv: (-round(kv[1], 12), kv[0]))
    return [(key, pos + 1, round(score, 12)) for pos, (key, score) in enumerate(order)]


def kendall_tau_b(rank_a, rank_b):
    ids = sorted(rank_a)
    a = np.array([rank_a[i] for i in ids], dtype=float)
    b = np.array([rank_b[i] for i in ids], dtype=float)
    da = np.sign(a[:, None] - a[None, :])
    db = np.sign(b[:, None] - b[None, :])
    iu = np.triu_indices(len(ids), 1)
    x, y = da[iu], db[iu]
    conc = float(np.sum(x * y))
    n0 = len(x)
    ta = float(np.sum(x == 0))
    tb = float(np.sum(y == 0))
    denom = np.sqrt((n0 - ta) * (n0 - tb))
    return 1.0 if denom == 0 else conc / denom


def tabulate_table(name):
    rel = load_relation(name)
    return rel, skyline_ids(rel)


# ----------------------------------------------------------------- activities
def generate():
    rows = []
    for kind in KINDS:
        for d in DIMS:
            seed = table_seed(kind, d)
            data = generate_table(kind, N, d, seed)
            assert len(np.unique(data.round(12), axis=0)) == N, "duplicate rows"
            name = f"table-{kind}-d{d}.csv"
            write_csv(name, ["id", *[f"c{i + 1}" for i in range(d)]],
                      [[i + 1, *[f"{v:.12f}" for v in row]] for i, row in enumerate(data)])
            rows.append([name, kind, d, N, seed, "synthetic", sha256(OUT / name)])
    rng = np.random.default_rng(SEED + 999)
    data = 0.1 + 0.9 * rng.random((N, 4))
    data[0] = 0.05
    write_csv("table-dominator-d4.csv", ["id", "c1", "c2", "c3", "c4"],
              [[i + 1, *[f"{v:.12f}" for v in row]] for i, row in enumerate(data)])
    rows.append(["table-dominator-d4.csv", "single-dominator", 4, N, SEED + 999, "synthetic",
                 sha256(OUT / "table-dominator-d4.csv")])
    write_csv("datasets.csv", ["file", "distribution", "dimensions", "rows", "seed", "data_origin", "sha256"], rows)


def rank():
    rel, sky = tabulate_table("table-anticorrelated-d4.csv")
    sky_set = set(sky)
    algos = algorithms()
    rows, timings, rank_maps = [], [], {}
    for name, fn in algos.items():
        scores, seconds = timed(fn, rel)
        order = ranked(scores)
        rank_maps[name] = {key: pos for key, pos, _ in order}
        timings.append([name, f"{seconds:.6f}"])
        valid = len(order) == len(set(k for k, _, _ in order)) and set(k for k, _, _ in order) == sky_set
        rows.extend([name, key, pos, score, int(valid)] for key, pos, score in order)
    top, seconds = timed(deepsky_topk, rel, TOPK)
    timings.append(["deepsky", f"{seconds:.6f}"])
    deep_ids = [key for key, _ in top]
    rows.extend(["deepsky", key, pos + 1, round(score, 12), int(len(set(deep_ids)) == TOPK and set(deep_ids) <= sky_set)]
                for pos, (key, score) in enumerate(top))
    write_csv("rankings.csv", ["algorithm", "id", "rank", "score", "valid_permutation_of_skyline"], rows)
    write_csv("timings-rank.csv", ["algorithm", "seconds"], timings)
    top_sets = {n: {k for k, r in m.items() if r <= TOPK} for n, m in rank_maps.items()}
    top_sets["deepsky"] = set(deep_ids)
    agreement = []
    names = list(rank_maps)
    for a, b in itertools.combinations(names, 2):
        agreement.append([a, b, f"{kendall_tau_b(rank_maps[a], rank_maps[b]):.12f}",
                          len(top_sets[a] & top_sets[b])])
    for n in names:
        agreement.append(["deepsky", n, "", len(top_sets["deepsky"] & top_sets[n])])
    write_csv("agreement.csv", ["algorithm_a", "algorithm_b", "kendall_tau_b", "top10_overlap"], agreement)
    write_csv("rank-summary.csv", ["skyline_size", "rows"], [[len(sky), len(rel)]])


def sweep():
    algos = algorithms()
    metrics, timings = [], []
    for kind in KINDS:
        for d in DIMS:
            rel, sky = tabulate_table(f"table-{kind}-d{d}.csv")
            sizes = {}
            for name in ("cosky", "ranksky"):
                scores, seconds = timed(algos[name], rel)
                sizes[name] = len(scores)
                timings.append([kind, d, name, f"{seconds:.6f}"])
            match = int(sizes["cosky"] == len(sky) == sizes["ranksky"])
            metrics.append([kind, d, len(rel), len(sky), sizes["cosky"], sizes["ranksky"], match])
    write_csv("sweep-metrics.csv", ["distribution", "dimensions", "rows", "skyline_bruteforce",
                                    "skyline_cosky", "skyline_ranksky", "algorithms_agree"], metrics)
    write_csv("timings-sweep.csv", ["distribution", "dimensions", "algorithm", "seconds"], timings)


def null():
    rel, sky = tabulate_table("table-dominator-d4.csv")
    algos = algorithms()
    rows, timings = [], []
    for name, fn in algos.items():
        scores, seconds = timed(fn, rel)
        order = ranked(scores)
        rows.append([name, len(order), order[0][0], int(order[0][0] == NULL_ID)])
        timings.append([name, f"{seconds:.6f}"])
    top, seconds = timed(deepsky_topk, rel, TOPK)
    rows.append(["deepsky", len(top), top[0][0], int(top[0][0] == NULL_ID)])
    timings.append(["deepsky", f"{seconds:.6f}"])
    write_csv("null-control.csv", ["algorithm", "returned_rows", "rank1_id", "rank1_is_dominator"], rows)
    write_csv("null-skyline.csv", ["skyline_bruteforce", "dominator_id"], [[len(sky), NULL_ID]])
    write_csv("timings-null.csv", ["algorithm", "seconds"], timings)


def aggregate():
    sweep_rows = read_csv("sweep-metrics.csv")
    size = {(r["distribution"], int(r["dimensions"])): int(r["skyline_bruteforce"]) for r in sweep_rows}
    c4, i4, a4 = (size[(k, 4)] for k in KINDS)
    indep = [size[("independent", d)] for d in DIMS]
    ranks = read_csv("rankings.csv")
    agree = read_csv("agreement.csv")
    null_rows = read_csv("null-control.csv")
    null_sky = int(read_csv("null-skyline.csv")[0]["skyline_bruteforce"])
    full = {name: [r for r in ranks if r["algorithm"] == name] for name in ("dp-idp", "cosky", "ranksky")}
    taus = [float(r["kendall_tau_b"]) for r in agree if r["kendall_tau_b"] != ""]
    checks = [
        ("cardinality_order_d4", c4 < i4 < a4, f"correlated {c4} < independent {i4} < anticorrelated {a4}"),
        ("cardinality_monotone_in_d_independent", indep[0] < indep[1] < indep[2],
         "independent d=3,4,5 sizes " + "/".join(map(str, indep))),
        ("skyline_algorithms_agree_all_tables", all(r["algorithms_agree"] == "1" for r in sweep_rows),
         "brute-force, CoSky and RankSky skyline sizes equal on 9 tables"),
        ("ranking_is_skyline_permutation", all(all(r["valid_permutation_of_skyline"] == "1" for r in rows)
                                               and len({r["id"] for r in rows}) == len(rows) for rows in full.values())
         and all(r["valid_permutation_of_skyline"] == "1" for r in ranks if r["algorithm"] == "deepsky"),
         "dp-idp, cosky, ranksky return complete duplicate-free permutations; deepsky returns 10 distinct skyline ids"),
        ("kendall_tau_in_range", all(-1.0 <= t <= 1.0 for t in taus), "pairwise tau " + ", ".join(f"{t:.4f}" for t in taus)),
        ("null_single_skyline_point", null_sky == 1, f"skyline size {null_sky}"),
        ("null_rank1_is_dominator", all(r["rank1_is_dominator"] == "1" for r in null_rows),
         "all four methods rank point 1 first"),
    ]
    write_csv("validation.csv", ["criterion", "passed", "detail"], [[n, int(ok), d] for n, ok, d in checks])
    report = {
        "seed": SEED, "rows_per_table": N, "all_criteria_passed": all(ok for _, ok, _ in checks),
        "criteria": [{"name": n, "passed": bool(ok), "detail": d} for n, ok, d in checks],
        "sha256": {name: sha256(locate(name)) for name in
                   ("rankings.csv", "agreement.csv", "sweep-metrics.csv", "null-control.csv", "datasets.csv")},
    }
    (OUT / "validation-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    write_csv("skyline-summary.csv", ["distribution", "dimensions", "skyline_size"],
              [[k, d, size[(k, d)]] for k in KINDS for d in DIMS])
    print("criteria passed:", report["all_criteria_passed"])


BUNDLE = ("datasets.csv", "rankings.csv", "agreement.csv", "timings-rank.csv", "rank-summary.csv",
          "sweep-metrics.csv", "timings-sweep.csv", "null-control.csv", "null-skyline.csv", "timings-null.csv",
          "validation.csv", "validation-report.json", "skyline-summary.csv")


def render():
    import shutil

    import matplotlib.pyplot as plt

    import tarfile

    tables = [f"table-{k}-d{d}.csv" for k in KINDS for d in DIMS] + ["table-dominator-d4.csv"]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:  # complete, reproducible result set
        for name in sorted(BUNDLE + tuple(tables)):
            info = bundle.gettarinfo(str(locate(name)), arcname=name)
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with open(locate(name), "rb") as handle:
                bundle.addfile(info, handle)

    agree = read_csv("agreement.csv")
    names = ["dp-idp", "cosky", "ranksky"]
    mat = np.eye(3)
    for r in agree:
        if r["kendall_tau_b"] != "":
            i, j = names.index(r["algorithm_a"]), names.index(r["algorithm_b"])
            mat[i, j] = mat[j, i] = float(r["kendall_tau_b"])
    fig, ax = plt.subplots(figsize=(5.2, 4.4))
    im = ax.imshow(mat, vmin=-1, vmax=1, cmap="RdBu_r")
    ax.set_xticks(range(3), names)
    ax.set_yticks(range(3), names)
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{mat[i, j]:.3f}", ha="center", va="center", color="black")
    ax.set_title("Kendall tau-b, 4D anti-correlated skyline (synthetic)")
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    fig.savefig(OUT / "kendall-tau-heatmap.png", dpi=150)
    plt.close(fig)

    size = {(r["distribution"], int(r["dimensions"])): int(r["skyline_bruteforce"]) for r in read_csv("sweep-metrics.csv")}
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    for kind in KINDS:
        ax.plot(DIMS, [size[(kind, d)] for d in DIMS], marker="o", label=kind)
    ax.set_yscale("log")
    ax.set_xticks(DIMS)
    ax.set_xlabel("dimensions")
    ax.set_ylabel("skyline size (N = 1000)")
    ax.set_title("Skyline cardinality by distribution (synthetic)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "skyline-cardinality-sweep.png", dpi=150)
    plt.close(fig)

    t_rank = {r["algorithm"]: float(r["seconds"]) for r in read_csv("timings-rank.csv")}
    t_sweep = read_csv("timings-sweep.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.4))
    axes[0].bar(list(t_rank), list(t_rank.values()), color="#4477aa")
    axes[0].set_ylabel("seconds")
    axes[0].set_title("Ranking the 4D anti-correlated skyline")
    for kind, color in zip(KINDS, ("#228833", "#ccbb44", "#ee6677")):
        for algo, style in (("cosky", "-"), ("ranksky", "--")):
            ys = [float(r["seconds"]) for d in DIMS for r in t_sweep
                  if r["distribution"] == kind and r["algorithm"] == algo and int(r["dimensions"]) == d]
            axes[1].plot(DIMS, ys, style, marker="o", color=color, label=f"{kind} {algo}")
    axes[1].set_yscale("log")
    axes[1].set_xticks(DIMS)
    axes[1].set_xlabel("dimensions")
    axes[1].set_ylabel("seconds")
    axes[1].set_title("Runtime sweep")
    axes[1].legend(fontsize=6)
    fig.tight_layout()
    fig.savefig(OUT / "algorithm-runtime-comparison.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    {"generate": generate, "rank": rank, "sweep": sweep, "null-control": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
