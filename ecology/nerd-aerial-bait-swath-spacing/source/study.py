"""NERD aerial-bait swath-spacing study. All inputs are synthetic parameters (no field data); fsolve seeded."""
import csv, hashlib, json, os, sys, time
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SEED = 42
SPEED = 30.0            # m/s (synthetic)
FLOW_K = 0.00025        # kg/s per mm^2 (synthetic flow-rate law)
APERTURES = (20.0, 30.0, 40.0)   # mm
SWATHS = (20.0, 30.0, 40.0)      # m
PROFILES = ("uniform", "triangular", "normal")
FRACTIONS = [round(0.5 + 0.05 * i, 2) for i in range(21)]  # spacing / swath width
NPASS = 21
MASS_TOL = 1e-6
CV_TARGET = 0.15


def flow_rate(aperture):
    return FLOW_K * float(aperture) ** 2


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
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


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fit(profile, aperture, width):
    import nerd
    from nerd import density_functions as df
    np.random.seed(SEED)
    return nerd.solver(aperture, SPEED, width, getattr(df, profile), flow_rate)


def dens(fn, x, width):
    if abs(x) > width / 2:
        return 0.0
    return float(np.squeeze(fn(x)))


def generate():
    cfg = {"seed": SEED, "synthetic": True, "speed_m_s": SPEED, "flow_k_kg_s_per_mm2": FLOW_K,
           "apertures_mm": APERTURES, "swath_widths_m": SWATHS, "profiles": PROFILES,
           "spacing_fractions": FRACTIONS, "passes": NPASS, "mass_tolerance": MASS_TOL, "cv_target": CV_TARGET}
    (OUT / "config.json").write_text(json.dumps(cfg, indent=2) + "\n")
    write_csv("flow-rates.csv", ["aperture_mm", "flow_kg_s", "linear_kg_per_m"],
              [[a, flow_rate(a), flow_rate(a) / SPEED] for a in APERTURES])
    print("config written")


def solve(profile):
    from scipy.integrate import quad
    t0 = time.perf_counter()
    rows, prof = [], []
    for a in APERTURES:
        for w in SWATHS:
            fn = fit(profile, a, w)
            xs = np.linspace(-w / 2, w / 2, 81)
            ds = [dens(fn, float(x), w) for x in xs]
            integral = quad(lambda x: dens(fn, x, w), -w / 2, w / 2, points=[0.0], limit=200)[0]
            target = flow_rate(a) / SPEED
            rel = abs(integral - target) / target
            rows.append([profile, a, w, integral, target, rel, int(rel <= MASS_TOL), max(ds), min(ds)])
            prof += [[profile, a, w, float(x), d] for x, d in zip(xs, ds)]
    write_csv(f"mass-{profile}.csv", ["profile", "aperture_mm", "swath_m", "integral_kg_per_m", "target_kg_per_m",
                                      "rel_error", "mass_conserved", "peak_kg_m2", "min_kg_m2"], rows)
    write_csv(f"profile-{profile}.csv", ["profile", "aperture_mm", "swath_m", "distance_m", "density_kg_m2"], prof)
    write_csv(f"timing-{profile}.csv", ["profile", "seconds"], [[profile, time.perf_counter() - t0]])
    print(profile, "fits", len(rows))


def overlap(profile, a, w, frac):
    fn = fit(profile, a, w)
    s = frac * w
    xs = -s / 2 + (np.arange(100) + 0.5) * s / 100  # cell midpoints over one spacing period (no double-counted edge)
    offs = (np.arange(NPASS) - NPASS // 2) * s
    tot = np.array([sum(dens(fn, float(x - o), w) for o in offs) for x in xs])
    return xs, tot


def sweep():
    cv_rows, curve = [], []
    for p in PROFILES:
        for w in SWATHS:
            a = 30.0
            for fr in FRACTIONS:
                xs, tot = overlap(p, a, w, fr)
                cv = float(tot.std() / tot.mean())
                cv_rows.append([p, a, w, fr, fr * w, float(tot.mean()), float(tot.std()), cv])
    write_csv("spacing-cv.csv", ["profile", "aperture_mm", "swath_m", "spacing_fraction", "spacing_m",
                                 "mean_kg_m2", "std_kg_m2", "cv"], cv_rows)
    print("sweep rows", len(cv_rows))


def null():
    """Null control: uniform profile with spacing == swath must give flat, exactly flow/(v*w) coverage."""
    rows = []
    for w in SWATHS:
        xs, tot = overlap("uniform", 30.0, w, 1.0)
        expected = flow_rate(30.0) / SPEED / w
        rows.append([w, float(tot.mean()), expected, float(abs(tot.mean() - expected) / expected), float(tot.std() / tot.mean())])
    write_csv("null-control.csv", ["swath_m", "mean_kg_m2", "expected_kg_m2", "rel_error", "cv"], rows)
    print("null rows", len(rows))


def aggregate():
    mass = [r for p in PROFILES for r in read_csv(f"mass-{p}.csv")]
    cv = read_csv("spacing-cv.csv")
    nul = read_csv("null-control.csv")
    best = {}
    for r in cv:
        k = (r["profile"], float(r["swath_m"]))
        if k not in best or float(r["cv"]) < float(best[k]["cv"]):
            best[k] = r
    best_rows = [[k[0], k[1], b["spacing_fraction"], b["spacing_m"], b["cv"]] for k, b in sorted(best.items())]
    write_csv("best-spacing.csv", ["profile", "swath_m", "spacing_fraction", "spacing_m", "cv"], best_rows)
    def at(p, w, fr):
        return next(float(r["cv"]) for r in cv if r["profile"] == p and float(r["swath_m"]) == w and abs(float(r["spacing_fraction"]) - fr) < 1e-9)
    checks = [
        ("mass_conservation_all_fits", all(r["mass_conserved"] == "1" for r in mass),
         f"{len(mass)} fits, max rel error {max(float(r['rel_error']) for r in mass):.2e}, tol {MASS_TOL:g}"),
        ("densities_non_negative", all(float(r["min_kg_m2"]) >= -1e-12 for r in mass), "min density over all fits >= 0"),
        ("null_uniform_flat_coverage", all(float(r["cv"]) < 1e-9 and float(r["rel_error"]) < 1e-9 for r in nul),
         "uniform profile, spacing = swath: CV < 1e-9 and mean = flow/(v*w)"),
        ("uniform_cv_zero_at_full_swath", all(at("uniform", w, 1.0) < 1e-9 for w in SWATHS), "uniform CV at spacing fraction 1.0"),
        ("triangular_best_below_target", all(float(best[("triangular", w)]["cv"]) <= CV_TARGET for w in SWATHS),
         f"best triangular CV <= {CV_TARGET} for every swath"),
        ("normal_best_below_target", all(float(best[("normal", w)]["cv"]) <= CV_TARGET for w in SWATHS),
         f"best normal CV <= {CV_TARGET} for every swath"),
        ("triangular_optimum_narrower_than_swath", all(float(best[("triangular", w)]["spacing_fraction"]) < 1.0 for w in SWATHS),
         "triangular best spacing fraction < 1"),
    ]
    write_csv("validation.csv", ["criterion", "passed", "detail"], [[n, int(ok), d] for n, ok, d in checks])
    rep = {"seed": SEED, "synthetic_inputs": True, "all_criteria_passed": all(ok for _, ok, _ in checks),
           "criteria": [{"name": n, "passed": bool(ok), "detail": d} for n, ok, d in checks],
           "sha256": {n: sha256(locate(n)) for n in ("spacing-cv.csv", "best-spacing.csv", "null-control.csv")}}
    (OUT / "validation-report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    print("criteria passed:", rep["all_criteria_passed"])


BUNDLE = ["config.json", "flow-rates.csv", "spacing-cv.csv", "null-control.csv", "best-spacing.csv", "validation.csv",
          "validation-report.json"] + [f"{k}-{p}.csv" for k in ("mass", "profile", "timing") for p in PROFILES]


def render():
    import shutil, tarfile
    import matplotlib.pyplot as plt
    prof = {p: read_csv(f"profile-{p}.csv") for p in PROFILES}
    cv = read_csv("spacing-cv.csv")
    fig, ax = plt.subplots(1, 3, figsize=(12, 3.6), sharey=False)
    for i, p in enumerate(PROFILES):
        for w in SWATHS:
            rows = [r for r in prof[p] if float(r["aperture_mm"]) == 30.0 and float(r["swath_m"]) == w]
            ax[i].plot([float(r["distance_m"]) for r in rows], [float(r["density_kg_m2"]) * 1000 for r in rows], label=f"{w:g} m")
        ax[i].set_title(f"{p} single-pass profile"); ax[i].set_xlabel("distance (m)"); ax[i].legend(title="swath", fontsize=7)
    ax[0].set_ylabel("density (g/m$^2$)"); fig.tight_layout(); fig.savefig(OUT / "bait-density-profiles.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 4))
    for p in PROFILES:
        rows = [r for r in cv if r["profile"] == p and float(r["swath_m"]) == 30.0]
        ax.plot([float(r["spacing_fraction"]) for r in rows], [float(r["cv"]) for r in rows], marker="o", ms=3, label=p)
    ax.axhline(CV_TARGET, color="gray", ls="--", lw=1); ax.set_yscale("symlog", linthresh=1e-3)
    ax.set_xlabel("spacing / swath width"); ax.set_ylabel("coverage CV"); ax.set_title("Overlap uniformity (swath 30 m)"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "spacing-cv-curves.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(1, 3, figsize=(12, 3.4))
    for i, p in enumerate(PROFILES):
        best = next(r for r in read_csv("best-spacing.csv") if r["profile"] == p and float(r["swath_m"]) == 30.0)
        xs, tot = overlap(p, 30.0, 30.0, float(best["spacing_fraction"]))
        ax[i].plot(xs, tot * 1000); ax[i].set_title(f"{p}: spacing {float(best['spacing_m']):.1f} m, CV {float(best['cv']):.3f}")
        ax[i].set_xlabel("position across swaths (m)")
    ax[0].set_ylabel("total density (g/m$^2$)"); fig.tight_layout(); fig.savefig(OUT / "optimal-overlap-coverage.png", dpi=150); plt.close(fig)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as t:
        for n in BUNDLE:
            t.add(locate(n), arcname=n)
    print("render done")


if __name__ == "__main__":
    {"generate": generate, "solve-uniform": lambda: solve("uniform"), "solve-triangular": lambda: solve("triangular"),
     "solve-normal": lambda: solve("normal"), "sweep": sweep, "null-control": null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
