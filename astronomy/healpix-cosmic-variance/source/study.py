#!/usr/bin/env python
"""Cosmic-variance audit of the HEALPix angular power spectrum with 64 independent batches of Gaussian skies (healpy 1.18.1)."""
import csv, hashlib, json, os, sys, tarfile, time
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
NSIDE, LMAX, L_MIN = 64, 64, 2
N_SKY, N_BATCH, PER = 2048, 64, 32
MASTER_SEED = 42
ITER = 3                      # fixed anafast iteration policy
CHECK_L = (2, 4, 8, 16, 32, 64)
FWER = 0.01
CAL_REPS, CAL_SEED = 20000, 20240601
BUNDLE = ("scene-config.json", "sky-manifest.csv", "sky-results.csv", "ensemble-tests.csv", "validation-report.json",
          "roundtrip.csv", "render-timings.csv", "spectra-direct.npy", "spectra-map.npy")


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


def load(name):
    return json.loads(locate(name).read_text())


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(header); w.writerows(rows)


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def input_cl():
    cl = np.zeros(LMAX + 1)
    ell = np.arange(L_MIN, LMAX + 1)
    cl[L_MIN:] = 1.0 / (ell * (ell + 1.0))
    return cl


def sky_alm(sky_id, ll, mm, sd):
    """Coefficients for one sky from its own stream: SeedSequence(42) child number `sky_id`."""
    rng = np.random.default_rng(np.random.SeedSequence(MASTER_SEED, spawn_key=(sky_id,)))
    z = rng.standard_normal((2, ll.size))
    return np.where(mm == 0, z[0] * sd + 0j, (z[0] + 1j * z[1]) * sd / np.sqrt(2.0))


def direct_cl(alm, ll, mm):
    """Independent estimator: |a_l0|^2 + 2 sum_{m>0} |a_lm|^2, divided by 2l+1 (positive m counted twice)."""
    p = np.abs(alm) ** 2 * np.where(mm == 0, 1.0, 2.0)
    out = np.bincount(ll, weights=p, minlength=LMAX + 1)
    return out / (2.0 * np.arange(LMAX + 1) + 1.0)


def simulate(ids, keep_map=False):
    import healpy as hp
    ll, mm = hp.Alm.getlm(LMAX)
    sd = np.sqrt(input_cl()[ll])
    direct, mapped, maxdiff, kept = [], [], 0.0, None
    for sid in ids:
        alm = sky_alm(int(sid), ll, mm, sd)
        cl_d = direct_cl(alm, ll, mm)
        cl_hp = hp.alm2cl(alm)
        maxdiff = max(maxdiff, float(np.max(np.abs(cl_d[L_MIN:] - cl_hp[L_MIN:]) / cl_d[L_MIN:])))
        m = hp.alm2map(alm, NSIDE, lmax=LMAX, pol=False)
        cl_m = hp.anafast(m, lmax=LMAX, iter=ITER)
        direct.append(cl_d[L_MIN:]); mapped.append(cl_m[L_MIN:])
        if keep_map and kept is None:
            kept = m.astype(np.float32)
    return np.array(direct), np.array(mapped), maxdiff, kept


def prepare():
    import healpy as hp
    cfg = {"nside": NSIDE, "ordering": "RING", "lmax": LMAX, "multipoles": f"{L_MIN}-{LMAX}", "spectrum": "C_l = 1/[l(l+1)], zero monopole and dipole",
           "skies": N_SKY, "batches": N_BATCH, "skies_per_batch": PER, "master_seed": MASTER_SEED,
           "streams": "numpy SeedSequence(42, spawn_key=(sky_id,)) per sky, PCG64", "coefficients": "m=0 real var C_l; m>0 re/im var C_l/2",
           "map_recovery": f"healpy anafast iter={ITER}, no pixel weights, no beam, mask or noise", "checked_multipoles": list(CHECK_L),
           "family_wise_error": FWER, "variance_calibration": f"{CAL_REPS} seeded chi-square ensembles, seed {CAL_SEED}",
           "versions": {"healpy": hp.__version__, "numpy": np.__version__, "omp_num_threads": os.environ.get("OMP_NUM_THREADS", "unset")}}
    dump("scene-config.json", cfg)
    write_csv("sky-manifest.csv", ["sky_id", "batch", "position_in_batch"], [[i, i // PER, i % PER] for i in range(N_SKY)])
    print("prepared", hp.__version__)


def batch(index):
    t0 = time.time(); import healpy  # noqa: F401
    t_import = time.time() - t0
    ids = np.arange(index * PER, (index + 1) * PER)
    t1 = time.time(); direct, mapped, maxdiff, kept = simulate(ids, keep_map=(index == 0)); t_sim = time.time() - t1
    np.save(OUT / f"direct-{index:02d}.npy", direct); np.save(OUT / f"map-{index:02d}.npy", mapped)
    if kept is not None:
        np.save(OUT / "example-sky.npy", kept)
    dump(f"batch-{index:02d}.json", {"batch": index, "first_sky": int(ids[0]), "last_sky": int(ids[-1]), "direct_sha256": sha(direct),
                                     "map_sha256": sha(mapped), "finite": bool(np.isfinite(direct).all() and np.isfinite(mapped).all()),
                                     "max_rel_diff_packed_vs_independent": maxdiff, "seconds_import": t_import, "seconds_simulate_analyze": t_sim,
                                     "omp_num_threads": os.environ.get("OMP_NUM_THREADS", "unset")})
    print("batch", index, round(t_sim, 2))


def reduce_():
    from scipy import stats
    D, M, rows, timing, diffs = [], [], [], [], []
    for b in range(N_BATCH):
        meta = load(f"batch-{b:02d}.json")
        d, m = np.load(locate(f"direct-{b:02d}.npy")), np.load(locate(f"map-{b:02d}.npy"))
        assert d.shape == (PER, LMAX - 1) and np.isfinite(d).all() and np.isfinite(m).all()
        D.append(d); M.append(m); diffs.append(meta["max_rel_diff_packed_vs_independent"])
        rows.append([b, meta["first_sky"], meta["last_sky"], meta["direct_sha256"], meta["map_sha256"]])
        timing.append([b, f"{meta['seconds_import']:.3f}", f"{meta['seconds_simulate_analyze']:.3f}"])
    D, M = np.concatenate(D), np.concatenate(M)
    cl = input_cl()[L_MIN:]
    ids_ok = D.shape[0] == N_SKY
    # re-bundling check: sky 0..31 one by one, sky 32..63 in two chunks of 16 -- must be identical
    d_a, m_a, _, _ = simulate(range(0, 32)); d_b1, _, _, _ = simulate(range(32, 48)); d_b2, _, _, _ = simulate(range(48, 64))
    rebundle = bool(np.array_equal(d_a, D[:32]) and np.array_equal(m_a, M[:32]) and np.array_equal(np.concatenate([d_b1, d_b2]), D[32:64]))
    alpha = FWER / len(CHECK_L)
    rng = np.random.default_rng(CAL_SEED)
    tests, mean_pass, var_in = [], [], []
    for l in CHECK_L:
        k = l - L_MIN; dof = 2 * l + 1
        for name, X in (("direct", D), ("map", M)):
            ratio = X[:, k] / cl[k]
            T = N_SKY * dof * float(ratio.mean())
            p = 2 * min(stats.chi2.cdf(T, N_SKY * dof), stats.chi2.sf(T, N_SKY * dof))
            vr = float(ratio.var(ddof=1)) / (2.0 / dof)
            if name == "direct":
                sims = np.empty(CAL_REPS)
                for r in range(CAL_REPS):
                    sims[r] = (rng.chisquare(dof, N_SKY) / dof).var(ddof=1) * dof / 2.0
                lo, hi = np.quantile(sims, [alpha / 2, 1 - alpha / 2])
                inside = bool(lo <= vr <= hi)
            else:
                lo = hi = float("nan"); inside = None
            tests.append([l, name, f"{float(ratio.mean()):.6f}", f"{p:.4f}", int(p >= alpha) if name == "direct" else "reported",
                          f"{vr:.4f}", f"{lo:.4f}", f"{hi:.4f}", "" if inside is None else int(inside)])
            if name == "direct":
                mean_pass.append(p >= alpha); var_in.append(inside)
    write_csv("ensemble-tests.csv", ["l", "estimator", "mean_ratio_to_input", "two_sided_p_exact_chi2_mean", "mean_pass_alpha_0.00167",
                                     "variance_ratio_to_2Cl2/(2l+1)", "calibration_lo", "calibration_hi", "variance_inside_interval"], tests)
    rel = (M - D) / cl[None, :]
    rms_l = np.sqrt((rel ** 2).mean(axis=0))
    write_csv("roundtrip.csv", ["l", "rms_relative_difference_map_vs_direct_over_input"], [[L_MIN + i, f"{rms_l[i]:.6e}"] for i in range(rms_l.size)])
    rms = float(np.sqrt((rel ** 2).mean()))
    write_csv("sky-results.csv", ["batch", "first_sky", "last_sky", "direct_spectra_sha256", "map_spectra_sha256"], rows)
    write_csv("render-timings.csv", ["batch", "import_s", "simulate_analyze_s"], timing)
    np.save(OUT / "spectra-direct.npy", D.astype(np.float64)); np.save(OUT / "spectra-map.npy", M.astype(np.float64))
    checks = {"1_2048_unique_sky_ids": ids_ok and len({r[1] for r in rows}) == N_BATCH,
              "2_packed_normalization_vs_independent_1e-10": max(diffs) <= 1e-10,
              "3_rebundled_execution_identical": rebundle,
              "4_ensemble_means_exact_chi2_fwer_1pct": all(mean_pass),
              "5_map_roundtrip_rms_1e-3": rms <= 1e-3}
    dump("validation-report.json", {"checks": checks, "variance_inside_calibration_interval": dict(zip(map(str, CHECK_L), map(bool, var_in))),
                                    "roundtrip_rms_all": rms, "roundtrip_rms_max_over_l": float(rms_l.max()),
                                    "max_packed_vs_independent_relative_difference": float(max(diffs)),
                                    "result_sha256": {n: hashlib.sha256(Path(locate(n)).read_bytes()).hexdigest() for n in
                                                      ("sky-manifest.csv", "sky-results.csv", "ensemble-tests.csv", "roundtrip.csv", "spectra-direct.npy", "spectra-map.npy")}})
    print(json.dumps(checks), "rms", rms, "var_in", var_in)


def report():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import healpy as hp
    D, M = np.load(locate("spectra-direct.npy")), np.load(locate("spectra-map.npy"))
    cl = input_cl()[L_MIN:]; ell = np.arange(L_MIN, LMAX + 1)
    tests = list(csv.DictReader(open(locate("ensemble-tests.csv"))))
    rt = list(csv.DictReader(open(locate("roundtrip.csv"))))
    m = np.load(locate("example-sky.npy"))
    plt.figure(figsize=(8, 4.4)); hp.mollview(m, title="Synthetic Gaussian sky (sky 0), temperature", unit="arbitrary units", fig=plt.gcf().number)
    plt.savefig(OUT / "example-sky.png", dpi=150); plt.close("all")
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    ratio = D.mean(axis=0) / cl
    band = 3 * np.sqrt(2.0 / ((2 * ell + 1) * N_SKY))
    ax[0].plot(ell, ratio, ".", color="#3b6ea8", label="mean over 2,048 skies / input")
    ax[0].fill_between(ell, 1 - band, 1 + band, color="#cccccc", label="±3σ expected"); ax[0].set(xlabel="multipole l", ylabel="ratio", title="Ensemble mean of the estimated power")
    ax[0].legend(fontsize=8)
    vr = D.var(axis=0, ddof=1) / (2.0 / (2 * ell + 1)) / cl ** 2
    ax[1].plot(ell, vr, ".", color="#3b6ea8", label="observed")
    cal = [(int(t["l"]), float(t["calibration_lo"]), float(t["calibration_hi"])) for t in tests if t["estimator"] == "direct"]
    for l, lo, hi in cal:
        ax[1].vlines(l, lo, hi, color="#b5442e", lw=3, alpha=0.6)
    ax[1].axhline(1.0, color="k", lw=0.8); ax[1].set(xlabel="multipole l", ylabel="variance / [2 C_l²/(2l+1)]", title="Normalised variance (red: 99.83% calibration)")
    fig.tight_layout(); fig.savefig(OUT / "ensemble-mean-and-variance.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(6.5, 4))
    ax.semilogy([int(r["l"]) for r in rt], [float(r["rms_relative_difference_map_vs_direct_over_input"]) for r in rt], ".-", color="#2e8b57")
    ax.axhline(1e-3, color="#b5442e", ls="--", label="1e-3 limit"); ax.set(xlabel="multipole l", ylabel="RMS (map − direct) / input C_l", title="Map round trip at Nside=64, iter=3"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "roundtrip-error.png", dpi=150); plt.close(fig)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name); info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            with open(locate(name), "rb") as h:
                bundle.addfile(info, h)
    print("reported")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "batch":
        batch(int(sys.argv[2]))
    else:
        {"prepare": prepare, "reduce": reduce_, "report": report}[cmd]()
