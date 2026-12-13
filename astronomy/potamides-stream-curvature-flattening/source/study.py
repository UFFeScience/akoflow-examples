"""Potamides stream-curvature study: halo-flattening sweep, circular-arc geometry and straight-track null (synthetic data only)."""
import csv, glob, json, os, shutil, sys, tarfile
import numpy as np
import jax
import jax.numpy as jnp
import potamides as ptd
from potamides import splinelib

jax.config.update("jax_enable_x64", True)
OUT = "outputs"
os.makedirs(OUT, exist_ok=True)
SEED = 20261213
TRUE_Q = 0.9
GRID = np.round(np.linspace(0.6, 1.2, 13), 4)
N_PTS = 150
NOISE = 0.05  # kpc, Gaussian noise on track knots
R_ARC = 10.0


def locate(name):
    p = os.path.join(OUT, name)
    if os.path.exists(p):
        return p
    hits = glob.glob(os.path.join("inputs", "**", name), recursive=True)
    if hits:
        return hits[0]
    raise SystemExit("Missing input " + name)


def wcsv(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)


def accel_unit(xy, q1):
    pos = np.column_stack([xy, np.zeros(len(xy))])
    a = np.asarray(ptd.compute_accelerations(jnp.asarray(pos), q1=q1))
    return a / np.linalg.norm(a, axis=1, keepdims=True)


def integrate_orbit(q1, n=N_PTS):
    """Leapfrog test particle. Direction: Potamides planar halo acceleration (unit vector, flattening q1);
    magnitude: logarithmic-halo profile vc^2 r/(rs^2+r^2) with vc=0.2557 kpc/Myr, rs=16 kpc (synthetic force field)."""
    vc, rs = 0.2557, 16.0
    def acc(p):
        u = np.asarray(ptd.compute_accelerations(jnp.asarray(np.array([[p[0], p[1], 0.0]])), q1=q1))[0]
        r = np.hypot(*p)
        return u * vc ** 2 * r / (rs ** 2 + r ** 2)
    x = np.array([12.0, 0.0]); v = np.array([0.0, 0.14]); dt = 1.0; sub = 3
    pts = [x.copy()]
    a = acc(x)
    for i in range((n - 1) * sub):
        v = v + 0.5 * dt * a; x = x + dt * v; a = acc(x); v = v + 0.5 * dt * a
        if (i + 1) % sub == 0:
            pts.append(x.copy())
    return np.array(pts)


def make_track(xy, smooth=False):
    if smooth:
        from scipy.interpolate import splprep, splev
        tck, _ = splprep([xy[:, 0], xy[:, 1]], s=len(xy) * (2 * NOISE) ** 2, k=3)
        u = np.linspace(0, 1, 100)
        xy = np.column_stack(splev(u, tck))
    gamma = jnp.linspace(0.0, 1.0, len(xy))
    return ptd.Track(gamma, jnp.asarray(xy)), gamma


def cum_arc(track, gamma):
    p = np.asarray(track.positions(gamma))
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])


def generate():
    rng = np.random.default_rng(SEED)
    clean = integrate_orbit(TRUE_Q)
    noisy = clean + rng.normal(0.0, NOISE, clean.shape)
    wcsv("track_clean.csv", ["x_kpc", "y_kpc"], clean.tolist())
    wcsv("track_noisy.csv", ["x_kpc", "y_kpc"], noisy.tolist())
    json.dump({"seed": SEED, "true_q1": TRUE_Q, "n_points": N_PTS, "noise_kpc": NOISE, "grid": GRID.tolist(),
               "arc_radius_kpc": R_ARC, "data": "synthetic orbit in Potamides logarithmic halo"},
              open(os.path.join(OUT, "config.json"), "w"), indent=1)
    print("track radius range", np.linalg.norm(clean, axis=1).min(), np.linalg.norm(clean, axis=1).max())


def sweep():
    noisy = np.genfromtxt(locate("track_noisy.csv"), delimiter=",", skip_header=1)
    track, gamma = make_track(noisy, smooth=True)
    kappa_hat = np.asarray(track.principle_unit_normal(gamma))
    rows = []
    for q in GRID:
        acc = accel_unit(np.asarray(track.positions(gamma))[:, :2], float(q))
        lnl = float(ptd.compute_ln_likelihood(jnp.asarray(kappa_hat), jnp.asarray(acc), where_straight=jnp.zeros(len(acc), bool)))
        ang = np.arccos(np.clip(np.sum(acc * kappa_hat, axis=1), -1, 1))
        rows.append([float(q), lnl, float(np.mean(np.abs(ang)))])
    wcsv("flattening_sweep.csv", ["q1", "ln_likelihood", "mean_abs_angle_rad"], rows)
    arr = np.array(rows)
    best = float(arr[np.argmin(arr[:, 2]), 0])  # score = -mean |angle| between curvature normal and acceleration
    best_lnl = float(arr[np.nanargmax(np.where(np.isfinite(arr[:, 1]), arr[:, 1], -np.inf)), 0])
    s = cum_arc(track, gamma)
    wcsv("track_geometry.csv", ["gamma", "x", "y", "kappa", "arc_length"],
         [[float(g), float(p[0]), float(p[1]), float(k), float(a)] for g, p, k, a in
          zip(np.asarray(gamma), np.asarray(track.positions(gamma)), np.asarray(track.kappa(gamma)), np.asarray(s))])
    json.dump({"best_q1": best, "best_q1_by_potamides_lnl": best_lnl, "lnl_range": float(np.nanmax(arr[:, 1]) - np.nanmin(arr[:, 1])), "angle_range": float(arr[:, 2].max() - arr[:, 2].min()), "true_q1": TRUE_Q}, open(os.path.join(OUT, "branch_a.json"), "w"))
    print("best q1", best)


def circular():
    th = np.linspace(0, np.pi, N_PTS)
    xy = R_ARC * np.column_stack([np.cos(th), np.sin(th)])
    track, gamma = make_track(xy)
    k = np.asarray(track.kappa(gamma)); s = cum_arc(track, gamma)
    inner = slice(5, -5)
    err = float(np.max(np.abs(k[inner] * R_ARC - 1.0)))
    json.dump({"radius_kpc": R_ARC, "median_kappa_times_R": float(np.median(k[inner] * R_ARC)), "max_rel_error": err,
               "arc_length_total": float(s[-1]), "expected_arc_length": float(np.pi * R_ARC),
               "arc_monotonic": bool(np.all(np.diff(s) > 0))}, open(os.path.join(OUT, "branch_b.json"), "w"), indent=1)
    wcsv("circular_geometry.csv", ["theta", "kappa", "arc_length"], [[float(a), float(b), float(c)] for a, b, c in zip(th, k, s)])


def nullcontrol():
    x = np.linspace(-10, 10, N_PTS)
    xy = np.column_stack([x, 0.0 * x + 3.0])
    track, gamma = make_track(xy)
    k = np.asarray(track.kappa(gamma))
    kmax = float(np.max(np.abs(k[5:-5])))
    kappa_hat = np.column_stack([np.zeros(N_PTS), np.ones(N_PTS)])
    # permutation null on the curved track: curvature normals shuffled along the track (fixed seed)
    noisy = np.genfromtxt(locate("track_noisy.csv"), delimiter=",", skip_header=1)
    ctrack, cg = make_track(noisy, smooth=True)
    kh = np.asarray(ctrack.principle_unit_normal(cg))
    kh = kh[np.random.default_rng(SEED + 1).permutation(len(kh))]
    rows = []
    for q in GRID:
        acc = accel_unit(np.asarray(ctrack.positions(cg))[:, :2], float(q))
        rows.append([float(q), float(np.mean(np.arccos(np.clip(np.sum(acc * kh, axis=1), -1, 1))))])
    wcsv("null_profile.csv", ["q1", "mean_abs_angle_rad_permuted_normals"], rows)
    angs = np.array([r[1] for r in rows])
    json.dump({"max_abs_kappa": kmax, "profile_range": float(angs.max() - angs.min())},
              open(os.path.join(OUT, "branch_c.json"), "w"), indent=1)


def aggregate():
    a = json.load(open(locate("branch_a.json"))); b = json.load(open(locate("branch_b.json"))); c = json.load(open(locate("branch_c.json")))
    sw = np.genfromtxt(locate("flattening_sweep.csv"), delimiter=",", skip_header=1)
    fin = sw[np.isfinite(sw[:, 1]), 1]
    rng_a = a["angle_range"]
    circ_k = float(np.median(np.genfromtxt(locate("circular_geometry.csv"), delimiter=",", skip_header=1)[5:-5, 1]))
    crit = {
        "A_best_q1_within_0.1_of_true": abs(a["best_q1"] - a["true_q1"]) <= 0.1 + 1e-12,
        "B_curvature_within_2pct": b["max_rel_error"] <= 0.02,
        "B_arc_length_monotonic": b["arc_monotonic"],
        "C_straight_curvature_le_1e-3_of_circle": c["max_abs_kappa"] <= 1e-3 * circ_k,
        "C_permuted_null_range_le_5pct_of_A_range": (c["profile_range"] <= 0.05 * rng_a) if np.isfinite(rng_a) else False,
    }
    metrics = {"best_q1": a["best_q1"], "true_q1": a["true_q1"], "abs_error_q1": abs(a["best_q1"] - a["true_q1"]),
               "sweep_angle_score_range": rng_a, "sweep_ln_likelihood_range": a["lnl_range"], "best_q1_by_potamides_lnl": a["best_q1_by_potamides_lnl"], "null_permuted_angle_range": c["profile_range"], "finite_ln_likelihood_points": int(len(fin)), "grid_points": int(len(sw)),
               "arc_max_rel_error": b["max_rel_error"], "arc_length_total": b["arc_length_total"],
               "expected_arc_length": b["expected_arc_length"], "straight_max_abs_kappa": c["max_abs_kappa"],
               "circle_kappa": circ_k, "null_profile_range": c["profile_range"]}
    json.dump({"criteria": crit, "all_passed": all(crit.values()), "metrics": metrics}, open(os.path.join(OUT, "validation_report.json"), "w"), indent=1)
    wcsv("metrics_summary.csv", ["criterion", "pass"], [[k, v] for k, v in crit.items()])
    wcsv("metrics.csv", ["metric", "value"], [[k, v] for k, v in metrics.items()])
    print(crit)


def render():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    clean = np.genfromtxt(locate("track_clean.csv"), delimiter=",", skip_header=1)
    noisy = np.genfromtxt(locate("track_noisy.csv"), delimiter=",", skip_header=1)
    geo = np.genfromtxt(locate("track_geometry.csv"), delimiter=",", skip_header=1)
    sw = np.genfromtxt(locate("flattening_sweep.csv"), delimiter=",", skip_header=1)
    nul = np.genfromtxt(locate("null_profile.csv"), delimiter=",", skip_header=1)
    cfg = json.load(open(locate("config.json")))
    fig, a = plt.subplots(figsize=(5.6, 5.2))
    a.plot(clean[:, 0], clean[:, 1], "k-", lw=1, label="clean orbit"); a.plot(noisy[:, 0], noisy[:, 1], ".", ms=3, label="noisy track (synthetic)")
    a.plot(geo[:, 1], geo[:, 2], "r-", lw=.8, label="spline"); a.set_aspect("equal"); a.legend(); a.set_xlabel("x [kpc]"); a.set_ylabel("y [kpc]"); a.set_title("Synthetic stream track")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "track_and_spline.png"), dpi=130); plt.close(fig)
    fig, a = plt.subplots(figsize=(5.6, 4.4))
    a.plot(geo[:, 4], geo[:, 3]); a.set_xlabel("arc length [kpc]"); a.set_ylabel("curvature [1/kpc]"); a.set_title("Curvature vs arc length"); a.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "curvature_vs_arclength.png"), dpi=130); plt.close(fig)
    fig, a = plt.subplots(figsize=(5.6, 4.4))
    m = np.isfinite(sw[:, 1])
    a.plot(sw[m, 0], sw[m, 2], "o-", label="stream track (mean angle)"); a.axvline(cfg["true_q1"], color="k", ls="--", label="true q1")
    a2 = a.twinx(); a2.plot(nul[:, 0], nul[:, 1], "s:", color="gray", label="permuted null"); a2.set_ylabel("null mean angle [rad]")
    a.set_xlabel("halo flattening q1"); a.set_ylabel("mean |angle| [rad]"); a.legend(loc="lower center"); a.set_title("Curvature-acceleration score")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "flattening_score.png"), dpi=130); plt.close(fig)
    files = ["config.json", "track_clean.csv", "track_noisy.csv", "track_geometry.csv", "flattening_sweep.csv", "circular_geometry.csv", "null_profile.csv",
             "branch_a.json", "branch_b.json", "branch_c.json", "metrics.csv", "metrics_summary.csv", "validation_report.json",
             "track_and_spline.png", "curvature_vs_arclength.png", "flattening_score.png"]
    tmp = os.path.join(OUT, "bundle"); os.makedirs(tmp, exist_ok=True)
    for f in files:
        p = os.path.join(OUT, f) if os.path.exists(os.path.join(OUT, f)) else locate(f)
        shutil.copy(p, os.path.join(tmp, f))
    with tarfile.open(os.path.join(OUT, "results-bundle.tar.gz"), "w:gz") as t:
        for f in files:
            t.add(os.path.join(tmp, f), arcname=f)


if __name__ == "__main__":
    {"generate": generate, "sweep": sweep, "circular": circular, "null-control": nullcontrol, "aggregate": aggregate, "render": render}[sys.argv[1]]()
