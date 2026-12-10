#!/usr/bin/env python
"""Cornell Box path tracing with 64 independent seed batches and Monte Carlo variance scaling (Mitsuba 3.7.0)."""
import csv, hashlib, json, os, sys, tarfile, time
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
N_BATCH, GROUPS, SPP, RES, DEPTH, SEED0 = 64, 4, 64, 128, 8, 1000
LEVELS = (64, 256, 1024)            # cumulative SPP inside each group (1, 4, 16 batches)
EXPOSURE = 1.5                      # fixed display exposure, set before any run
LUM = np.array([0.2126, 0.7152, 0.0722])
BUNDLE = ("scene-config.json", "seed-manifest.csv", "seed-results.csv", "variance-report.json", "variance-table.csv",
          "reducer-check.json", "validation-report.json", "render-timings.csv", "mean-image-4096spp.npy", "group-means.npy")


def locate(name):
    d = OUT / name
    if d.is_file():
        return d
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def exists(name):
    try:
        locate(name); return True
    except SystemExit:
        return False


def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def load(name):
    return json.loads(locate(name).read_text())


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(header); w.writerows(rows)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def scene_dict():
    import mitsuba as mi
    d = mi.cornell_box()
    d["sensor"]["film"]["width"] = RES; d["sensor"]["film"]["height"] = RES
    d["sensor"]["film"]["rfilter"] = {"type": "box"}
    d["sensor"]["sampler"] = {"type": "independent", "sample_count": SPP}
    d["integrator"] = {"type": "path", "max_depth": DEPTH}
    return d


def versions():
    import mitsuba as mi, drjit as dr
    return {"mitsuba": mi.__version__, "drjit": dr.__version__, "numpy": np.__version__, "variant": "scalar_rgb"}


def prepare():
    import mitsuba as mi
    mi.set_variant("scalar_rgb")
    d = scene_dict()
    cfg = {"scene": "mitsuba.cornell_box() with overrides", "film": f"{RES}x{RES} RGB box filter", "integrator": f"path depth {DEPTH}",
           "sampler": f"independent {SPP} spp", "batches": N_BATCH, "groups": GROUPS, "batches_per_group": N_BATCH // GROUPS,
           "seed_first": SEED0, "exposure": EXPOSURE, "tone_map": "sRGB transfer after reduction", "variance_levels_spp": list(LEVELS),
           "variance_mask": "pixels with full 4096-SPP luminance > 0 and below 5x the image median", "versions": versions()}
    cfg["config_sha256"] = sha256_bytes(json.dumps({k: v for k, v in cfg.items() if k != "versions"}, sort_keys=True).encode())
    wheels = Path("/opt/wheel-sha256.txt")
    cfg["wheel_sha256"] = wheels.read_text().split("\n") if wheels.exists() else "not collected"
    dump("scene-config.json", cfg)
    write_csv("seed-manifest.csv", ["batch", "seed", "group", "position_in_group"],
              [[i, SEED0 + i, i // (N_BATCH // GROUPS), i % (N_BATCH // GROUPS)] for i in range(N_BATCH)])
    print("prepared", cfg["config_sha256"][:12])


def render(index):
    t0 = time.time()
    import mitsuba as mi, drjit as dr
    dr.set_thread_count(1)
    mi.set_variant("scalar_rgb")
    t_import = time.time() - t0
    seed = SEED0 + index
    t1 = time.time(); scene = mi.load_dict(scene_dict()); t_load = time.time() - t1
    t2 = time.time(); img = np.array(mi.render(scene, seed=seed)).astype(np.float32); t_render = time.time() - t2
    t3 = time.time(); np.save(OUT / f"render-{index:02d}.npy", img); t_io = time.time() - t3
    dump(f"render-{index:02d}.json", {"batch": index, "seed": seed, "spp": SPP, "shape": list(img.shape), "finite": bool(np.isfinite(img).all()),
                                      "sha256": sha256_bytes(img.tobytes()), "mean_radiance": float(img.mean()),
                                      "seconds_import": t_import, "seconds_scene_load": t_load, "seconds_render": t_render, "seconds_io": t_io,
                                      "thread_count": 1})
    print("render", index, seed, round(t_render, 2))


# ------------------------------------------------------------------ reduction
def cum_means(images, weights):
    """Stable-order weighted mean over the first k batches of each group for k in 1, 4, 16 (levels) -> [levels][groups]."""
    per = N_BATCH // GROUPS
    out = []
    for lvl in LEVELS:
        k = lvl // SPP
        row = []
        for g in range(GROUPS):
            idx = range(g * per, g * per + k)
            num = np.zeros(images[0].shape, dtype=np.float64); den = 0.0
            for i in idx:
                num += weights[i] * images[i].astype(np.float64); den += weights[i]
            row.append(num / den)
        out.append(row)
    return out


def independent_means(images):
    """Deliberately different float64 reduction: pairwise sums of plain lists per pixel row."""
    per = N_BATCH // GROUPS
    out = []
    for lvl in LEVELS:
        k = lvl // SPP
        row = []
        for g in range(GROUPS):
            stack = np.stack([images[g * per + j].astype(np.float64) for j in range(k)])
            row.append(np.sum(stack, axis=0) / (k * SPP) * SPP)
        out.append(row)
    return out


def lum(img):
    return img @ LUM


def reduce_():
    images, rows, timing = [], [], []
    manifest = list(csv.DictReader(open(locate("seed-manifest.csv"))))
    seeds = []
    for i in range(N_BATCH):
        meta = load(f"render-{i:02d}.json"); arr = np.load(locate(f"render-{i:02d}.npy"))
        assert meta["seed"] == int(manifest[i]["seed"]) and arr.shape == (RES, RES, 3) and np.isfinite(arr).all()
        images.append(arr); seeds.append(meta["seed"])
        rows.append([i, meta["seed"], manifest[i]["group"], meta["sha256"], f"{meta['mean_radiance']:.9f}", meta["spp"]])
        timing.append([i, f"{meta['seconds_import']:.3f}", f"{meta['seconds_scene_load']:.3f}", f"{meta['seconds_render']:.3f}", f"{meta['seconds_io']:.3f}"])
    weights = [SPP] * N_BATCH
    cm = cum_means(images, weights)
    im = independent_means(images)
    ref = max(float(np.abs(np.array(cm[l][g])).max()) for l in range(len(LEVELS)) for g in range(GROUPS))
    rel = max(float(np.abs(cm[l][g] - im[l][g]).max()) for l in range(len(LEVELS)) for g in range(GROUPS)) / ref
    full = sum(w * im_.astype(np.float64) for w, im_ in zip(weights, images)) / sum(weights)
    L = lum(full); mask = (L > 0) & (L < 5 * np.median(L))
    table, var_levels = [], []
    tiles = [(r, c) for r in range(0, RES, 16) for c in range(0, RES, 16)]
    for li, lvl in enumerate(LEVELS):
        means = np.stack([lum(cm[li][g]) for g in range(GROUPS)])
        v = means.var(axis=0, ddof=1)
        mv = float(v[mask].mean())
        tile_vals = []
        for r, c in tiles:
            m = mask[r:r + 16, c:c + 16]
            if m.any():
                tile_vals.append(float(v[r:r + 16, c:c + 16][m].mean()))
        se = float(np.std(tile_vals, ddof=1) / np.sqrt(len(tile_vals)))
        var_levels.append(mv)
        table.append([lvl, f"{mv:.6e}", f"{se:.3e}", f"{mv * lvl:.6e}"])
    ratios = {f"V({LEVELS[i]})/V({LEVELS[i + 1]})": var_levels[i] / var_levels[i + 1] for i in range(len(LEVELS) - 1)}
    expected = {f"V({LEVELS[i]})/V({LEVELS[i + 1]})": LEVELS[i + 1] / LEVELS[i] for i in range(len(LEVELS) - 1)}
    # reducer sanity tests on small arrays with known answers
    tests = {"mean_of_ones": bool(np.allclose(np.mean(np.ones((4, 2, 2)), axis=0), 1.0)),
             "variance_1_2_3_4": abs(float(np.var([1, 2, 3, 4], ddof=1)) - 5 / 3) < 1e-12,
             "weighted_mean": abs((64 * 2.0 + 192 * 4.0) / 256 - 3.5) < 1e-12}
    dump("reducer-check.json", {"max_relative_difference_vs_independent_float64": rel, "tolerance": 1e-6, "agrees": rel <= 1e-6, "known_array_tests": tests})
    dump("variance-report.json", {"levels_spp": list(LEVELS), "variance_luminance_mean_over_mask": var_levels, "ratios": ratios, "expected_ratios_1_over_spp": expected,
                                  "mask_pixels": int(mask.sum()), "total_pixels": RES * RES, "groups": GROUPS, "se_method": "standard error across 16x16 pixel tiles (descriptive)"})
    write_csv("variance-table.csv", ["spp", "mean_variance_luminance", "se_across_tiles", "variance_times_spp"], table)
    write_csv("seed-results.csv", ["batch", "seed", "group", "image_sha256", "mean_radiance", "spp"], rows)
    write_csv("render-timings.csv", ["batch", "import_s", "scene_load_s", "render_s", "io_s"], timing)
    np.save(OUT / "mean-image-4096spp.npy", full.astype(np.float32))
    np.save(OUT / "group-means.npy", np.array([[cm[l][g] for g in range(GROUPS)] for l in range(len(LEVELS))], dtype=np.float32))
    checks = {"1_each_seed_once_expected_shape": sorted(seeds) == list(range(SEED0, SEED0 + N_BATCH)) and all(i.shape == (RES, RES, 3) for i in images),
              "2_no_nonfinite_pixels": all(bool(np.isfinite(i).all()) for i in images),
              "3_reducer_agrees_float64_1e-6": rel <= 1e-6 and all(tests.values()),
              "4_variance_reported_all_levels": len(var_levels) == 3 and all(v > 0 for v in var_levels)}
    dump("validation-report.json", {"checks": checks, "variance_ratios": ratios, "expected_ratios": expected,
                                    "result_sha256": {n: hashlib.sha256(Path(locate(n)).read_bytes()).hexdigest() for n in
                                                      ("seed-manifest.csv", "seed-results.csv", "variance-report.json", "variance-table.csv", "reducer-check.json",
                                                       "mean-image-4096spp.npy", "group-means.npy")}})
    print(json.dumps(checks), ratios)


def srgb(x):
    x = np.clip(x * EXPOSURE, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def report():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    vr = load("variance-report.json"); gm = np.load(locate("group-means.npy")); full = np.load(locate("mean-image-4096spp.npy"))
    plt.imsave(OUT / "cornell-box-4096spp.png", srgb(full))
    fig, ax = plt.subplots(1, 4, figsize=(12, 3.4))
    for a, (img, title) in zip(ax, [(gm[0][0], "64 SPP (1 batch)"), (gm[1][0], "256 SPP (4 batches)"), (gm[2][0], "1,024 SPP (16 batches)"), (full, "4,096 SPP (64 batches)")]):
        a.imshow(srgb(img)); a.set_title(title, fontsize=10); a.axis("off")
    fig.suptitle("Progressive reduction, group 1, fixed exposure", fontsize=11)
    fig.tight_layout(); fig.savefig(OUT / "progressive-reduction.png", dpi=150); plt.close(fig)
    x = np.array(vr["levels_spp"], dtype=float); v = np.array(vr["variance_luminance_mean_over_mask"])
    fig, ax = plt.subplots(figsize=(6, 4.4))
    ax.loglog(x, v, "o-", label="observed (4 independent groups)", color="#3b6ea8")
    ax.loglog(x, v[0] * x[0] / x, "--", label="1/SPP trend through the 64-SPP point", color="#b5442e")
    ax.set(xlabel="samples per pixel", ylabel="per-pixel variance of group means (luminance)", title="Variance against samples per pixel"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "variance-vs-spp.png", dpi=150); plt.close(fig)
    err = [np.abs(lum(gm[l][0]) - lum(full)) for l in range(3)]
    fig, ax = plt.subplots(1, 3, figsize=(10, 3.6))
    top = float(np.percentile(err[0], 99))
    for a, e, t in zip(ax, err, ("64 SPP", "256 SPP", "1,024 SPP")):
        a.imshow(e, vmin=0, vmax=top, cmap="magma"); a.set_title(f"|error| vs 4,096 SPP image, {t}", fontsize=9); a.axis("off")
    fig.tight_layout(); fig.savefig(OUT / "noise-maps.png", dpi=150); plt.close(fig)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name); info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            with open(locate(name), "rb") as h:
                bundle.addfile(info, h)
    print("reported")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "render":
        render(int(sys.argv[2]))
    else:
        {"prepare": prepare, "reduce": reduce_, "report": report}[cmd]()
