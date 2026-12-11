#!/usr/bin/env python3
"""Longest H1 interval of noisy circles and disks under subsampling with Ripser v1.2.1 (commit eacd8ce2): 128 independent persistence activities."""
import csv, hashlib, json, math, os, subprocess, sys, tarfile, time, resource
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
RIPSER = "/opt/ripser"
N_PARENT, N_SUB, N_SETS, PER = 4096, 512, 128, 8
SIGMAS = [0.0, 0.025, 0.05, 0.10]
SHAPES = ["circle", "disk"]
BATCHES = N_SETS // PER        # 16
MASTER_SEED = 90
BUNDLE = ("scene-config.json", "subsample-manifest.csv", "diagram-keys.csv", "lifetimes.csv", "paired-summary.csv", "control-results.json",
          "validation-report.json", "batch-timings.csv", "parent-clouds.npz")


def locate(name):
    d = OUT / name
    if d.is_file():
        return d
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(header); w.writerows(rows)


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def parents():
    """Matched parent clouds: same angles, same uniform radius draws, same Gaussian perturbation draws for all noise levels."""
    ss = np.random.SeedSequence(MASTER_SEED)
    s_ang, s_rad, s_noise, s_sets = ss.spawn(4)
    th = np.random.default_rng(s_ang).uniform(0.0, 2.0 * np.pi, N_PARENT)
    u = np.random.default_rng(s_rad).uniform(0.0, 1.0, N_PARENT)
    z = np.random.default_rng(s_noise).standard_normal((N_PARENT, 2))
    rng = np.random.default_rng(s_sets)
    sets = np.array([rng.choice(N_PARENT, N_SUB, replace=False) for _ in range(N_SETS)])
    base = {"circle": np.c_[np.cos(th), np.sin(th)], "disk": np.c_[np.sqrt(u) * np.cos(th), np.sqrt(u) * np.sin(th)]}
    return base, z, sets


def cloud(base, z, shape, sigma):
    return base[shape] + sigma * z


def pdist_lower(P):
    d = np.sqrt(((P[:, None, :] - P[None, :, :]) ** 2).sum(-1))
    return d


def ripser(D, dim=1):
    """Run the pinned Ripser binary on a full distance matrix (complete threshold); return {dim: [(birth, death)]} with finite and infinite deaths."""
    n = D.shape[0]
    text = "\n".join(",".join(repr(float(D[i, j])) for j in range(i)) for i in range(1, n)) + "\n"
    p = subprocess.run([RIPSER, "--format", "lower-distance", "--dim", str(dim)], input=text, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("ripser failed: " + p.stderr[-300:])
    res, cur = {}, None
    for line in p.stdout.splitlines():
        line = line.strip()
        if line.startswith("persistence intervals in dim"):
            cur = int(line.split()[-1].rstrip(":")); res[cur] = []
        elif line.startswith("[") and cur is not None:
            a, b = line.strip("[)").split(",")
            res[cur].append((float(a), math.inf if b.strip() == "" else float(b)))
    return res


def longest_h1(res):
    life = [d - b for b, d in res.get(1, []) if math.isfinite(d) and d > b]
    return (max(life) if life else 0.0), len(life)


def digest_h1(res):
    return hashlib.sha256(json.dumps(sorted(res.get(1, [])), default=str).encode()).hexdigest()[:16]


def prepare():
    base, z, sets = parents()
    np.savez_compressed(OUT / "parent-clouds.npz", circle=base["circle"], disk=base["disk"], noise=z, sets=sets)
    dump("scene-config.json", {"parents": N_PARENT, "subsample_size": N_SUB, "subsample_sets": N_SETS, "subsamples_per_activity": PER, "batches_per_cell": BATCHES,
                               "shapes": SHAPES, "noise_sigmas": SIGMAS, "master_seed": MASTER_SEED,
                               "streams": "SeedSequence(90).spawn(4): angles, disk radius draws, perturbation, index sets (PCG64)",
                               "circle": "unit circle at the matched angles", "disk": "radius sqrt(U) at the same angles",
                               "noise": "one Gaussian draw per parent point and coordinate, scaled by sigma, shared by shapes and levels",
                               "subsamples": "128 index sets of 512 without replacement, identical for both shapes and all levels",
                               "ripser": "v1.2.1 commit eacd8ce28682b53227ac62c3a807686d8b5d0e1c, lower-distance input, --dim 1, no threshold (complete), coefficients F2",
                               "zero_rule": "longest finite H1 lifetime is 0 when no positive-length H1 interval exists",
                               "parent_sha256": {"circle": sha(base["circle"]), "disk": sha(base["disk"]), "noise": sha(z), "sets": sha(sets)}})
    write_csv("subsample-manifest.csv", ["set_id", "batch", "first_index", "sha256_of_indices"], [[i, i // PER, int(sets[i][0]), sha(sets[i])[:16]] for i in range(N_SETS)])
    print("prepared")


def work(shape, sidx, batch):
    sigma = SIGMAS[int(sidx)]; batch = int(batch)
    base, z, sets = parents()
    P = cloud(base, z, shape, sigma)
    rows, t_all = [], time.time()
    for s in range(batch * PER, (batch + 1) * PER):
        Q = P[sets[s]]
        t0 = time.time(); res = ripser(pdist_lower(Q)); dt = time.time() - t0
        life, n1 = longest_h1(res)
        rows.append({"shape": shape, "sigma": sigma, "set_id": s, "longest_h1": life, "h1_positive_intervals": n1, "h0_finite": sum(1 for _b, d in res.get(0, []) if math.isfinite(d)),
                     "h1_digest": digest_h1(res), "seconds": round(dt, 3)})
    mem = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024
    dump(f"batch-{shape}-s{sidx}-b{batch:02d}.json", {"rows": rows, "seconds_total": round(time.time() - t_all, 3), "peak_child_mib": round(mem, 1),
                                                    "omp_threads": os.environ.get("OMP_NUM_THREADS", "unset")})
    print(shape, sigma, batch, round(time.time() - t_all, 1), "s")


def controls():
    res = {}
    sq = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
    r = ripser(pdist_lower(sq)); res["square"] = {"h0": r[0], "h1": r.get(1, [])}
    col = np.c_[np.linspace(0, 1, 6), np.zeros(6)]
    r2 = ripser(pdist_lower(col)); res["collinear"] = {"h0": r2[0], "h1": r2.get(1, [])}
    h0_fin = sorted(d for b, d in res["square"]["h0"] if math.isfinite(d))
    ok_sq = (len(h0_fin) == 3 and all(abs(d - 1.0) <= 1e-6 for d in h0_fin) and len(res["square"]["h1"]) == 1
             and abs(res["square"]["h1"][0][0] - 1.0) <= 1e-6 and abs(res["square"]["h1"][0][1] - math.sqrt(2)) <= 1e-6)
    ok_col = longest_h1(r2)[0] == 0.0
    # invariance on the representative subsets
    base, z, sets = parents()
    inv = []
    ang = 0.7; R = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
    for shape, sidx in (("circle", 2), ("disk", 2), ("circle", 0)):
        Q = cloud(base, z, shape, SIGMAS[sidx])[sets[0]]
        a = longest_h1(ripser(pdist_lower(Q)))[0]
        b = longest_h1(ripser(pdist_lower(Q @ R.T + np.array([3.5, -2.0]))))[0]
        inv.append({"shape": shape, "sigma": SIGMAS[sidx], "original": a, "rotated_translated": b, "abs_diff": abs(a - b)})
    # independent diameter-filtration implementation (GUDHI) on small subsets
    import gudhi
    ind = []
    for shape, sidx in (("circle", 1), ("circle", 3), ("disk", 1), ("disk", 3)):
        Q = cloud(base, z, shape, SIGMAS[sidx])[sets[1][:48]]
        D = pdist_lower(Q)
        a = longest_h1(ripser(D))[0]
        st = gudhi.RipsComplex(distance_matrix=D.tolist(), max_edge_length=float(D.max()) * 1.01).create_simplex_tree(max_dimension=2)
        st.compute_persistence(homology_coeff_field=2)
        h1 = [d - b for b, d in st.persistence_intervals_in_dimension(1) if math.isfinite(d) and d > b]
        b_ = max(h1) if h1 else 0.0
        ind.append({"shape": shape, "sigma": SIGMAS[sidx], "points": 48, "ripser": a, "gudhi": b_, "abs_diff": abs(a - b_)})
    dump("control-results.json", {"square": {"h0": res["square"]["h0"], "h1": res["square"]["h1"], "matches_expected_1e-6": ok_sq},
                                  "collinear": {"h1_positive": longest_h1(r2)[1], "matches_expected": ok_col},
                                  "invariance_rotation_0p7rad_translation": inv, "independent_gudhi_48_points": ind, "gudhi_version": gudhi.__version__})
    print(ok_sq, ok_col, [x["abs_diff"] for x in inv], [x["abs_diff"] for x in ind])


def reduce_():
    rows = []
    for shape in SHAPES:
        for si in range(len(SIGMAS)):
            for b in range(BATCHES):
                m = json.loads(locate(f"batch-{shape}-s{si}-b{b:02d}.json").read_text())
                rows += [(r, m["seconds_total"], m["peak_child_mib"], b) for r in m["rows"]]
    keys = [(r["shape"], r["sigma"], r["set_id"]) for r, *_ in rows]
    expected = {(sh, sg, i) for sh in SHAPES for sg in SIGMAS for i in range(N_SETS)}
    keys_ok = len(keys) == 1024 and set(keys) == expected and len(set(keys)) == 1024
    rows.sort(key=lambda x: (x[0]["shape"], x[0]["sigma"], x[0]["set_id"]))
    write_csv("diagram-keys.csv", ["shape", "sigma", "set_id", "h1_digest", "h1_positive_intervals", "h0_finite"],
              [[r["shape"], r["sigma"], r["set_id"], r["h1_digest"], r["h1_positive_intervals"], r["h0_finite"]] for r, *_ in rows])
    write_csv("lifetimes.csv", ["shape", "sigma", "set_id", "longest_h1_lifetime"], [[r["shape"], r["sigma"], r["set_id"], repr(r["longest_h1"])] for r, *_ in rows])
    L = {(sh, sg): np.array([r["longest_h1"] for r, *_ in rows if r["shape"] == sh and r["sigma"] == sg]) for sh in SHAPES for sg in SIGMAS}
    out = []
    for sg in SIGMAS:
        c, d = L[("circle", sg)], L[("disk", sg)]
        diff = c - d
        q = lambda a, p: float(np.quantile(a, p))
        out.append([sg, f"{np.median(c):.6f}", f"{q(c, .05):.6f}", f"{q(c, .95):.6f}", f"{np.median(d):.6f}", f"{q(d, .05):.6f}", f"{q(d, .95):.6f}",
                    f"{np.median(diff):.6f}", f"{q(diff, .05):.6f}", f"{q(diff, .95):.6f}", f"{float((c > d).mean()):.4f}"])
    write_csv("paired-summary.csv", ["sigma", "circle_median", "circle_q05", "circle_q95", "disk_median", "disk_q05", "disk_q95", "paired_diff_median",
                                      "paired_diff_q05", "paired_diff_q95", "fraction_circle_longer"], out)
    # rebundle check: recompute the first 8 sets of (circle, 0.05) in two chunks of 4 and one-by-one order reversed
    base, z, sets = parents()
    P = cloud(base, z, "circle", 0.05)
    again = [longest_h1(ripser(pdist_lower(P[sets[s]])))[0] for s in (3, 2, 1, 0, 7, 6, 5, 4)]
    ref = [L[("circle", 0.05)][s] for s in (3, 2, 1, 0, 7, 6, 5, 4)]
    rebundle = bool(np.array_equal(np.array(again), np.array(ref)))
    ctrl = json.loads(locate("control-results.json").read_text())
    timings = [[r["shape"], r["sigma"], b, total, mem] for (r, total, mem, b) in rows if r["set_id"] % PER == 0]
    write_csv("batch-timings.csv", ["shape", "sigma", "batch", "seconds_activity_compute", "peak_child_mib"], timings)
    checks = {"1_all_1024_diagram_keys_once": keys_ok, "2_square_exact_barcode_1e-6": ctrl["square"]["matches_expected_1e-6"],
              "3_collinear_no_positive_h1": ctrl["collinear"]["matches_expected"],
              "4_rotation_translation_invariance_1e-5": all(x["abs_diff"] <= 1e-5 for x in ctrl["invariance_rotation_0p7rad_translation"]),
              "5_independent_gudhi_agrees_1e-5_on_48_point_subsets": all(x["abs_diff"] <= 1e-5 for x in ctrl["independent_gudhi_48_points"]),
              "6_reordered_rebundled_recompute_identical": rebundle, "7_all_lifetimes_finite_nonnegative": bool(all(np.isfinite(v).all() and (v >= 0).all() for v in L.values()))}
    dump("validation-report.json", {"checks": checks, "gap_median_by_sigma": {str(sg): float(np.median(L[("circle", sg)] - L[("disk", sg)])) for sg in SIGMAS},
                                    "note": "Quantiles describe subsampling from two fixed parent clouds, not independent parent-cloud variability."})
    print(json.dumps(checks))


def report():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    summ = list(csv.DictReader(open(locate("paired-summary.csv"))))
    lt = list(csv.DictReader(open(locate("lifetimes.csv"))))
    base, z, sets = parents()
    fig, ax = plt.subplots(1, 3, figsize=(14, 4.2))
    for k, (shape, col) in enumerate((("circle", "#3b6ea8"), ("disk", "#b5442e"))):
        for sg in SIGMAS:
            v = [float(r["longest_h1_lifetime"]) for r in lt if r["shape"] == shape and float(r["sigma"]) == sg]
            ax[0].scatter([SIGMAS.index(sg) + (k - 0.5) * 0.3 + (np.random.default_rng(1).random(len(v)) - 0.5) * 0.12] * 1 if False else
                          SIGMAS.index(sg) + (k - 0.5) * 0.3 + (np.random.default_rng(1).random(len(v)) - 0.5) * 0.12, v, s=5, color=col, alpha=0.5, label=shape if sg == 0 else None)
    ax[0].set_xticks(range(4), [str(s) for s in SIGMAS]); ax[0].set_xlabel("noise sigma"); ax[0].set_ylabel("longest H1 lifetime"); ax[0].legend(); ax[0].set_title("128 subsamples of 512 points")
    x = [float(r["sigma"]) for r in summ]
    ax[1].plot(x, [float(r["circle_median"]) for r in summ], "o-", color="#3b6ea8", label="circle median"); ax[1].plot(x, [float(r["disk_median"]) for r in summ], "o-", color="#b5442e", label="disk median")
    ax[1].fill_between(x, [float(r["circle_q05"]) for r in summ], [float(r["circle_q95"]) for r in summ], color="#3b6ea8", alpha=0.2)
    ax[1].fill_between(x, [float(r["disk_q05"]) for r in summ], [float(r["disk_q95"]) for r in summ], color="#b5442e", alpha=0.2)
    ax[1].set_xlabel("noise sigma"); ax[1].set_title("Median and 5-95% range"); ax[1].legend()
    ax[2].errorbar(x, [float(r["paired_diff_median"]) for r in summ], yerr=[[float(r["paired_diff_median"]) - float(r["paired_diff_q05"]) for r in summ], [float(r["paired_diff_q95"]) - float(r["paired_diff_median"]) for r in summ]], fmt="o-", color="#2e8b57")
    ax[2].axhline(0, color="k", lw=0.8); ax[2].set_xlabel("noise sigma"); ax[2].set_ylabel("circle - disk (paired)"); ax[2].set_title("Paired gap, 5-95% range")
    fig.tight_layout(); fig.savefig(OUT / "h1-lifetime-vs-noise.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(1, 4, figsize=(14, 3.6))
    for a, (shape, si) in zip(ax, (("circle", 0), ("circle", 2), ("disk", 0), ("disk", 2))):
        Q = cloud(base, z, shape, SIGMAS[si])[sets[0]]
        a.scatter(Q[:, 0], Q[:, 1], s=3, color="#444444"); a.set_aspect("equal"); a.set_title(f"{shape}, sigma={SIGMAS[si]}")
    fig.tight_layout(); fig.savefig(OUT / "example-subsamples.png", dpi=150); plt.close(fig)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name); info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            with open(locate(name), "rb") as h:
                bundle.addfile(info, h)
    print("reported")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "work":
        work(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        {"prepare": prepare, "controls": controls, "reduce": reduce_, "report": report}[cmd]()
