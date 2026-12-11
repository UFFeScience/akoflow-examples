"""Tiled right-looking Cholesky kernel graph. All data are deterministic synthetic (seed 42): A = G G^T / n + I."""
import hashlib, json, os, socket, sys, tarfile, time
from pathlib import Path
import numpy as np
from scipy.linalg import blas, lapack

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SEED = 42
NT = int(os.environ.get("NT", "6"))
B = int(os.environ.get("B", "128"))
N = NT * B
EPS = float(np.finfo(np.float64).eps)
TOL = N * EPS


def matrix():
    g = np.random.default_rng(SEED).standard_normal((N, N))
    return g @ g.T / N + np.eye(N)


def tile(a, i, j):
    return np.asfortranarray(a[i * B:(i + 1) * B, j * B:(j + 1) * B])


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def nodes():
    """Logical graph: list of (id, op, i, j, k, preds)."""
    out = []
    for k in range(NT):
        out.append((f"potrf-{k}", "POTRF", k, k, k, ([f"syrk-{k}-{k-1}"] if k else ["generate"])))
        for i in range(k + 1, NT):
            out.append((f"trsm-{i}-{k}", "TRSM", i, k, k, [f"potrf-{k}"] + ([f"gemm-{i}-{k}-{k-1}"] if k else [])))
        for i in range(k + 1, NT):
            out.append((f"syrk-{i}-{k}", "SYRK", i, i, k, [f"trsm-{i}-{k}"] + ([f"syrk-{i}-{k-1}"] if k else [])))
            for j in range(k + 1, i):
                out.append((f"gemm-{i}-{j}-{k}", "GEMM", i, j, k,
                            [f"trsm-{i}-{k}", f"trsm-{j}-{k}"] + ([f"gemm-{i}-{j}-{k-1}"] if k else [])))
    return out


def graph_summary():
    ns = nodes(); level = {}
    for nid, op, i, j, k, preds in ns:
        level[nid] = 1 + max([level[p] for p in preds if p in level] + [0])
    counts = {}
    for _n, op, *_ in ns:
        counts[op] = counts.get(op, 0) + 1
    width = {}
    for v in level.values():
        width[v] = width.get(v, 0) + 1
    first = sum(1 for _n, op, i, j, k, _p in ns if k == 0 and op in ("SYRK", "GEMM"))
    return ns, level, counts, width, first


def save(name, arr, version):
    tmp = OUT / (name + ".tmp.npz")
    np.savez(tmp, a=arr, v=np.array(version))
    os.replace(tmp, OUT / (name + ".npz"))  # atomic: a retry overwrites the same logical output, no partial tile


def load(name, version):
    z = np.load(locate(name + ".npz"))
    if int(z["v"]) != version:
        raise SystemExit(f"stale read {name}: version {int(z['v'])} != {version}")
    return z["a"]


def prepare():
    a = matrix()
    ns, level, counts, width, first = graph_summary()
    cfg = {"seed": SEED, "generator": "numpy.random.default_rng(seed).standard_normal; A=G G^T/n+I", "n": N, "tile": B,
           "tiles_per_side": NT, "precision": "float64", "numpy": np.__version__, "blas_threads": 1,
           "matrix_sha256": hashlib.sha256(a.tobytes()).hexdigest(),
           "kernel_counts": counts, "total_kernels": len(ns), "first_step_trailing_updates": first,
           "critical_path_nodes": max(level.values()), "ideal_width_by_level": [width[v] for v in sorted(width)],
           "tolerance_n_eps": TOL}
    (OUT / "manifest.json").write_text(json.dumps(cfg, indent=2, sort_keys=True) + "\n")
    (OUT / "graph.json").write_text(json.dumps([{"id": n, "op": o, "i": i, "j": j, "k": k, "preds": p, "level": level[n]}
                                                  for n, o, i, j, k, p in ns], indent=1) + "\n")


def kernel(op, i, j, k):
    t0 = time.time(); a = matrix(); rd = wr = 0
    def a_tile(ii, jj, v):
        nonlocal rd
        t = load(f"tile_{ii}_{jj}_v{v}", v) if v else tile(a, ii, jj)
        rd += t.nbytes; return np.asfortranarray(t)
    def lt(ii, kk):
        nonlocal rd
        t = load(f"L_{ii}_{kk}", 1); rd += t.nbytes; return np.asfortranarray(t)
    if op == "potrf":
        c, info = lapack.dpotrf(a_tile(k, k, k), lower=1); assert info == 0
        res, name, ver = np.tril(c), f"L_{k}_{k}", 1
    elif op == "trsm":  # L[i,k] = A[i,k] L[k,k]^-T
        res = blas.dtrsm(1.0, lt(k, k), a_tile(i, k, k), side=1, lower=1, trans_a=1); name, ver = f"L_{i}_{k}", 1
    elif op == "syrk":
        res = blas.dsyrk(-1.0, lt(i, k), 1.0, a_tile(i, i, k), lower=1); name, ver = f"tile_{i}_{i}_v{k+1}", k + 1
    else:
        res = blas.dgemm(-1.0, lt(i, k), lt(j, k), 1.0, a_tile(i, j, k), trans_b=1); name, ver = f"tile_{i}_{j}_v{k+1}", k + 1
    save(name, res, ver); wr = res.nbytes
    (OUT / f"trace-{op}-{i}-{j}-{k}.json").write_text(json.dumps({"op": op.upper(), "i": i, "j": j, "k": k, "output": name, "version": ver,
        "bytes_read": rd, "bytes_written": wr, "kernel_seconds": round(time.time() - t0, 4),
        "host": socket.gethostname(), "pid": os.getpid()}) + "\n")


def gather():
    a = matrix(); L = np.zeros((N, N))
    for k in range(NT):
        L[k * B:(k + 1) * B, k * B:(k + 1) * B] = load(f"L_{k}_{k}", 1)
        for i in range(k + 1, NT):
            L[i * B:(i + 1) * B, k * B:(k + 1) * B] = load(f"L_{i}_{k}", 1)
    nrm = np.linalg.norm(a)
    resid = float(np.linalg.norm(a - L @ L.T) / nrm)
    ref = np.linalg.cholesky(a)
    diff = float(np.max(np.abs(L - ref)))
    ns, level, counts, width, first = graph_summary()
    rep = {"residual_fro_rel": resid, "tolerance_n_eps": TOL, "residual_pass": resid < TOL,
           "positive_diagonal": bool(np.all(np.diag(L) > 0)),
           "max_abs_diff_vs_lapack_potrf": diff, "lapack_match_pass": diff < 1e-10,
           "kernel_counts": counts, "total_kernels": len(ns),
           "expected_counts_pass": counts == {"POTRF": NT, "TRSM": NT*(NT-1)//2, "SYRK": NT*(NT-1)//2, "GEMM": NT*(NT-1)*(NT-2)//6},
           "first_step_trailing_updates": first, "first_step_updates_pass": first == NT*(NT-1)//2,
           "critical_path_nodes": max(level.values()), "critical_path_pass": max(level.values()) == 3*(NT-1)+1,
           "n": N, "tile": B, "L_sha256": hashlib.sha256(L.tobytes()).hexdigest()}
    (OUT / "validation-report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    np.save(OUT / "L-factor.npy", L)
    print(json.dumps(rep))


def render():
    import matplotlib.pyplot as plt
    ns, level, counts, width, first = graph_summary()
    colors = {"POTRF": "#cc3311", "TRSM": "#0077bb", "SYRK": "#009988", "GEMM": "#ee7733"}
    pos = {}; byl = {}
    for n, o, i, j, k, p in ns:
        byl.setdefault(level[n], []).append(n)
    crit = set(); cur = next(n for n, *_ in ns if level[n] == max(level.values()))
    idx = {n: (o, p) for n, o, i, j, k, p in ns}
    while True:
        crit.add(cur); ps = [p for p in idx[cur][1] if p in level]
        if not ps: break
        cur = max(ps, key=lambda p: level[p])
    for lv, ids in byl.items():
        for r, n in enumerate(ids):
            pos[n] = (lv, r - (len(ids) - 1) / 2)
    fig, ax = plt.subplots(figsize=(11, 5.2))
    for n, o, i, j, k, p in ns:
        for q in p:
            if q in pos:
                ax.plot([pos[q][0], pos[n][0]], [pos[q][1], pos[n][1]], color="#bbbbbb", lw=0.4, zorder=1)
    for n, o, *_ in ns:
        ax.scatter(*pos[n], s=46 if n in crit else 22, c=colors[o], edgecolors="black" if n in crit else "none", zorder=3)
    for o, c in colors.items():
        ax.scatter([], [], c=c, label=f"{o} ({counts[o]})")
    ax.legend(fontsize=8); ax.set_xlabel("dependency level (ASAP)"); ax.set_ylabel("independent nodes at level")
    ax.set_title(f"Tiled Cholesky kernel DAG, {NT}x{NT} tiles of {B}; black outline = critical chain ({len(crit)} nodes)")
    fig.tight_layout(); fig.savefig(OUT / "kernel-dag.png", dpi=150); plt.close(fig)
    lv = sorted(width)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(lv, [width[v] for v in lv], color="#0077bb")
    ax.set_xlabel("dependency level"); ax.set_ylabel("kernels ready at once (ideal)")
    ax.set_title("Ideal concurrency profile: narrow levels are the diagonal chain")
    fig.tight_layout(); fig.savefig(OUT / "ideal-concurrency-profile.png", dpi=150); plt.close(fig)
    L = np.load(locate("L-factor.npy"))
    rep = json.loads(locate("validation-report.json").read_text())
    fig, ax = plt.subplots(figsize=(5.6, 5))
    im = ax.imshow(np.log10(np.abs(L) + 1e-12), cmap="viridis")
    for t in range(1, NT):
        ax.axhline(t * B - .5, color="w", lw=.3); ax.axvline(t * B - .5, color="w", lw=.3)
    fig.colorbar(im, label="log10 |L|"); ax.set_title(f"Gathered L, residual {rep['residual_fro_rel']:.2e}")
    fig.tight_layout(); fig.savefig(OUT / "factor-heatmap.png", dpi=150); plt.close(fig)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for name in ("manifest.json", "graph.json", "validation-report.json", "L-factor.npy", "kernel-dag.png",
                     "ideal-concurrency-profile.png", "factor-heatmap.png"):
            src = locate(name) if not (OUT / name).is_file() else OUT / name
            tf.add(src, arcname=name)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "kernel":
        kernel(sys.argv[2], *map(int, sys.argv[3:6]))
    else:
        {"generate": prepare, "gather": gather, "render": render}[cmd]()
