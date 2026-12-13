"""ParticlePhaseSpace 0.8.0 on deterministic SYNTHETIC 6D phase-space ensembles (seed 20261210)."""
import csv, json, math, os, resource, sys, tarfile, time
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 20261210
N = 20000
E0 = 6.0  # MeV kinetic energy
SIGX = 1.5  # mm
SIGXP_BASE = 5e-3  # rad (5 mrad)
CORR = 0.4  # mrad per mm, baseline x-x' correlation (non-zero Twiss alpha)
DIVS = (2, 5, 10, 20)  # mrad
ESPREADS = (0.01, 0.05, 0.15)
ME = 0.51099895  # MeV electron rest mass (photons massless)
PDG = {"electron": 11, "photon": 22}
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
COLS = ["x [mm]", "y [mm]", "z [mm]", "px [MeV/c]", "py [MeV/c]", "pz [MeV/c]", "particle type [pdg_code]", "weight", "particle id", "time [ps]"]


def locate(name):
    d = OUT / name
    if d.is_file():
        return d
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def ensemble(rng, sigx, sigxp, sige_rel, corr_mrad_per_mm=0.0):
    """70% electrons / 30% photons. Gaussian x,y; x' = c*x + n (rad); Ek ~ N(E0, sige_rel*E0)."""
    n_e = int(round(0.7 * N)); t = np.array([11] * n_e + [22] * (N - n_e))
    x = rng.normal(0, sigx, N); y = rng.normal(0, sigx, N)
    xp = corr_mrad_per_mm * 1e-3 * x + rng.normal(0, sigxp, N); yp = rng.normal(0, sigxp, N)
    ek = E0 * (1 + sige_rel * rng.standard_normal(N)) if sige_rel else np.full(N, E0)
    p = np.where(t == 11, np.sqrt(ek * ek + 2 * ek * ME), ek)
    pz = p / np.sqrt(1 + xp * xp + yp * yp)
    return pd.DataFrame({COLS[0]: x, COLS[1]: y, COLS[2]: 0.0, COLS[3]: pz * xp, COLS[4]: pz * yp, COLS[5]: pz,
                         COLS[6]: t, COLS[7]: 1.0, COLS[8]: np.arange(N), COLS[9]: 0.0})


def write_ens(name, df):
    df.to_csv(OUT / f"ens_{name}.csv", index=False, float_format="%.12g", lineterminator="\n")


def generate():
    rng = np.random.default_rng(SEED)
    write_ens("baseline", ensemble(rng, SIGX, SIGXP_BASE, 0.01, CORR))
    for d in DIVS:
        write_ens(f"div{d}", ensemble(rng, SIGX, d * 1e-3, 0.01))
    for s in ESPREADS:
        write_ens(f"espread{int(round(s * 100)):02d}", ensemble(rng, SIGX, SIGXP_BASE, s))
    pen = ensemble(rng, 0.0, 0.0, 0.0)
    write_ens("pencil", pen)
    truth = {"synthetic": True, "seed": SEED, "n_particles": N, "e0_mev": E0, "sigma_x_mm": SIGX, "baseline_sigma_xprime_mrad": SIGXP_BASE * 1e3,
             "baseline_corr_mrad_per_mm": CORR, "divergences_mrad": list(DIVS), "energy_spreads": list(ESPREADS), "electron_fraction": 0.7,
             "particle_pdg": PDG, "note": "x' = px/pz (rad). Emittance reported in mm*mrad."}
    (OUT / "ground_truth.json").write_text(json.dumps(truth, indent=2, sort_keys=True) + "\n")
    print("generated synthetic ensembles")


def load_ps(name):
    from ParticlePhaseSpace import DataLoaders, PhaseSpace
    return PhaseSpace(DataLoaders.Load_PandasData(pd.read_csv(locate(f"ens_{name}.csv"))))


def twiss(ps):
    ps.calculate_twiss_parameters(beam_direction="z")
    out = {}
    for pname, d in ps.twiss_parameters.items():
        pname = {"electrons": "electron", "gammas": "photon"}.get(pname, pname)
        t = d["x"]
        out[pname] = {"epsilon_mm_mrad": float(t["epsilon"]) * 1e3, "alpha": float(t["alpha"]), "beta_mm_per_rad": float(t["beta"])}
    return out


def ek_array(ps, ptype):
    d = ps.ps_data
    if "Ek [MeV]" not in d.columns:
        ps.fill.kinetic_E(); d = ps.ps_data
    return d.loc[d["particle type [pdg_code]"] == ptype, "Ek [MeV]"].to_numpy()


def counts(ps):
    d = ps.ps_data["particle type [pdg_code]"]
    return {"electron": int((d == 11).sum()), "photon": int((d == 22).sum())}


def twiss_branch():
    ps = load_ps("baseline"); t0 = time.time()
    meas = twiss(ps)
    truth = {}
    for pn in ("electron", "photon"):
        sel = pd.read_csv(locate("ens_baseline.csv"))
        sel = sel[sel["particle type [pdg_code]"] == PDG[pn]]
        # analytical Gaussian ground truth from generator parameters
        s_n = SIGXP_BASE; c = CORR * 1e-3
        eps = SIGX * s_n  # sigma_x * sigma_noise (rad*mm); x' = c x + n gives eps = sigx * sig_n exactly
        truth[pn] = {"epsilon_mm_mrad": eps * 1e3, "beta_mm_per_rad": SIGX ** 2 / eps, "alpha": -c * SIGX ** 2 / eps}
    ps.calculate_energy_statistics()
    est = {{"electrons":"electron","gammas":"photon"}.get(k,k): {kk: float(vv) for kk, vv in v.items()} for k, v in ps.energy_stats.items()}
    rows = []
    for pn in ("electron", "photon"):
        rows.append({"particle": pn, "n_particles": counts(ps)[pn], "n_expected": int(round(0.7 * N)) if pn == "electron" else N - int(round(0.7 * N)),
                     "epsilon_true_mm_mrad": truth[pn]["epsilon_mm_mrad"], "epsilon_measured_mm_mrad": meas[pn]["epsilon_mm_mrad"],
                     "beta_true_mm_per_rad": truth[pn]["beta_mm_per_rad"], "beta_measured_mm_per_rad": meas[pn]["beta_mm_per_rad"],
                     "alpha_true": truth[pn]["alpha"], "alpha_measured": meas[pn]["alpha"],
                     "mean_ek_mev": est[pn]["mean energy"]})
    for r in rows:
        r["epsilon_rel_err"] = abs(r["epsilon_measured_mm_mrad"] / r["epsilon_true_mm_mrad"] - 1)
        r["beta_rel_err"] = abs(r["beta_measured_mm_per_rad"] / r["beta_true_mm_per_rad"] - 1)
    # filtering: energy window
    ek = ek_array(ps, 11)
    win = int(((ek >= 0.95 * E0) & (ek <= 1.05 * E0)).sum())
    pd.DataFrame(rows).to_csv(OUT / "twiss_baseline_metrics.csv", index=False, lineterminator="\n")
    (OUT / "twiss.json").write_text(json.dumps({"rows": rows, "electrons_in_5pct_window": win, "wall_s": round(time.time() - t0, 3),
                                                "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}, indent=2, sort_keys=True) + "\n")
    print("twiss", [(r["particle"], round(r["epsilon_rel_err"], 4), round(r["beta_rel_err"], 4)) for r in rows])


def sweep_branch():
    t0 = time.time(); drows, erows = [], []
    for d in DIVS:
        ps = load_ps(f"div{d}"); m = twiss(ps)["electron"]
        drows.append({"sigma_xprime_mrad": d, "sigma_x_mm": SIGX, "expected_epsilon_mm_mrad": SIGX * d, "measured_epsilon_mm_mrad": m["epsilon_mm_mrad"],
                      "beta_measured_mm_per_rad": m["beta_mm_per_rad"], "alpha_measured": m["alpha"]})
    for s in ESPREADS:
        ps = load_ps(f"espread{int(round(s * 100)):02d}"); ek = ek_array(ps, 11)
        sig = s * E0; lo, hi = 0.95 * E0, 1.05 * E0
        expected = 0.5 * (math.erf((hi - E0) / (sig * math.sqrt(2))) - math.erf((lo - E0) / (sig * math.sqrt(2))))
        erows.append({"sigma_E_over_E0": s, "electrons": int(len(ek)), "transmitted": int(((ek >= lo) & (ek <= hi)).sum()),
                      "transmission_measured": float(((ek >= lo) & (ek <= hi)).mean()), "transmission_gaussian_expected": expected})
    pd.DataFrame(drows).to_csv(OUT / "divergence_sweep.csv", index=False, lineterminator="\n")
    pd.DataFrame(erows).to_csv(OUT / "energy_spread_sweep.csv", index=False, lineterminator="\n")
    (OUT / "sweep.json").write_text(json.dumps({"divergence": drows, "energy": erows, "wall_s": round(time.time() - t0, 3),
                                                "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}, indent=2, sort_keys=True) + "\n")
    print("sweep done")


def null_branch():
    t0 = time.time(); ps = load_ps("pencil")
    ps.calculate_twiss_parameters(beam_direction="z")
    eps = {{"electrons":"electron","gammas":"photon"}.get(k,k): float(v["x"]["epsilon"]) * 1e3 for k, v in ps.twiss_parameters.items()}
    ek0 = {pn: float(np.mean(ek_array(ps, PDG[pn]))) for pn in PDG}; n0 = counts(ps)
    rot = ps.transform.rotate(rotation_axis="y", angle=45.0, in_place=False, rotate_momentum_vector=True)
    ek1 = {pn: float(np.mean(ek_array(rot, PDG[pn]))) for pn in PDG}; n1 = counts(rot)
    row = {"epsilon_pencil_electron_mm_mrad": eps.get("electron"), "epsilon_pencil_photon_mm_mrad": eps.get("photon"),
           "mean_ek_before_electron": ek0["electron"], "mean_ek_after_electron": ek1["electron"],
           "mean_ek_before_photon": ek0["photon"], "mean_ek_after_photon": ek1["photon"],
           "max_ek_drift_mev": max(abs(ek1[k] - ek0[k]) for k in PDG), "counts_before": n0, "counts_after": n1}
    pd.DataFrame([{k: (json.dumps(v) if isinstance(v, dict) else v) for k, v in row.items()}]).to_csv(OUT / "pencil_null_invariance.csv", index=False, lineterminator="\n")
    (OUT / "null.json").write_text(json.dumps({"row": row, "wall_s": round(time.time() - t0, 3),
                                               "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}, indent=2, sort_keys=True) + "\n")
    print("null", row["epsilon_pencil_electron_mm_mrad"], row["max_ek_drift_mev"])


def load(name):
    return json.load(open(locate(name + ".json")))


def validate():
    tw = load("twiss"); sw = load("sweep"); nl = load("null")
    c1 = all(r["epsilon_rel_err"] <= 0.05 and r["beta_rel_err"] <= 0.05 and r["n_particles"] == r["n_expected"] for r in tw["rows"])
    eps = [r["measured_epsilon_mm_mrad"] for r in sw["divergence"]]; ref = [r["expected_epsilon_mm_mrad"] for r in sw["divergence"]]
    r_corr = float(np.corrcoef(eps, ref)[0, 1]); mono_e = all(a < b for a, b in zip(eps, eps[1:]))
    tr = [r["transmission_measured"] for r in sw["energy"]]; mono_t = all(a > b for a, b in zip(tr, tr[1:]))
    c2 = bool(mono_e and r_corr >= 0.999 and mono_t)
    row = nl["row"]; e_pen = max(abs(row["epsilon_pencil_electron_mm_mrad"] or 0.0), abs(row["epsilon_pencil_photon_mm_mrad"] or 0.0))
    nan_e = any(v is None or (isinstance(v, float) and math.isnan(v)) for v in (row["epsilon_pencil_electron_mm_mrad"], row["epsilon_pencil_photon_mm_mrad"]))
    c3 = bool((not nan_e) and e_pen <= 1e-9 and row["max_ek_drift_mev"] <= 1e-9 and row["counts_before"] == row["counts_after"])
    rep = {"synthetic": True, "seed": SEED, "package": "ParticlePhaseSpace==0.8.0",
           "C1_twiss_recovery": {"pass": bool(c1), "rows": tw["rows"]},
           "C2_sweeps": {"pass": c2, "emittance_monotonic": bool(mono_e), "emittance_correlation_r": r_corr, "transmission_monotonic_decreasing": bool(mono_t),
                         "transmission": tr},
           "C3_null_rotation": {"pass": c3, "max_pencil_epsilon_mm_mrad": e_pen, "pencil_epsilon_is_nan": bool(nan_e), "max_ek_drift_mev": row["max_ek_drift_mev"],
                                "counts_preserved": row["counts_before"] == row["counts_after"]},
           "peak_rss_mib": {"twiss": tw["peak_rss_mib"], "sweep": sw["peak_rss_mib"], "null": nl["peak_rss_mib"]}}
    (OUT / "validation_report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    rows = [["C1_twiss_recovery", rep["C1_twiss_recovery"]["pass"]], ["C2_sweeps", c2], ["C3_null_rotation", c3]]
    with open(OUT / "metrics.csv", "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(["criterion", "pass"]); w.writerows(rows)
    print(json.dumps({"C1": c1, "C2": c2, "C3": c3, "r": r_corr}))


def render():
    import matplotlib.pyplot as plt
    rep = json.load(open(locate("validation_report.json"))); sw = load("sweep")
    df = pd.read_csv(locate("ens_baseline.csv")); el = df[df["particle type [pdg_code]"] == 11].iloc[:6000]
    xp = el["px [MeV/c]"] / el["pz [MeV/c]"] * 1e3
    tw = [r for r in load("twiss")["rows"] if r["particle"] == "electron"][0]
    fig, a = plt.subplots(figsize=(6.4, 5.2))
    a.scatter(el["x [mm]"], xp, s=2, alpha=0.3, label="synthetic electrons (6000 shown)")
    eps = tw["epsilon_measured_mm_mrad"]; al = tw["alpha_measured"]; be = tw["beta_measured_mm_per_rad"] / 1e3  # mm/mrad
    th = np.linspace(0, 2 * np.pi, 400); gam = (1 + al ** 2) / be
    # x = sqrt(eps*be) cos t ; x' = -sqrt(eps/be)(al cos t + sin t)
    a.plot(np.sqrt(eps * be) * np.cos(th), -np.sqrt(eps / be) * (al * np.cos(th) + np.sin(th)), "r-", label="Twiss ellipse (1 sigma-RMS)")
    a.set_xlabel("x (mm)"); a.set_ylabel("x' (mrad)"); a.set_title("Synthetic baseline beam: trace space and fitted Twiss ellipse"); a.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "fig1_phase_space_twiss_ellipse.png", dpi=130); plt.close(fig)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.6))
    d = sw["divergence"]
    ax[0].plot([r["expected_epsilon_mm_mrad"] for r in d], [r["measured_epsilon_mm_mrad"] for r in d], "o-", label="measured")
    ax[0].plot([0, 32], [0, 32], "k:", label="analytical sigma_x*sigma_x'")
    ax[0].set_xlabel("expected emittance (mm*mrad)"); ax[0].set_ylabel("measured (mm*mrad)"); ax[0].set_title("RMS emittance vs divergence"); ax[0].legend()
    e = sw["energy"]
    ax[1].plot([r["sigma_E_over_E0"] for r in e], [r["transmission_measured"] for r in e], "o-", label="measured (electrons)")
    ax[1].plot([r["sigma_E_over_E0"] for r in e], [r["transmission_gaussian_expected"] for r in e], "k:", label="Gaussian expectation")
    ax[1].set_xlabel("sigma_E / E0"); ax[1].set_ylabel("transmission in [0.95,1.05] E0"); ax[1].set_title("Energy-window transmission"); ax[1].legend()
    fig.tight_layout(); fig.savefig(OUT / "fig2_divergence_energy_sweep.png", dpi=130); plt.close(fig)
    n = load("null")["row"]
    fig, ax = plt.subplots(1, 2, figsize=(10, 4.4))
    ax[0].bar(["pencil e-", "pencil photon"], [abs(n["epsilon_pencil_electron_mm_mrad"] or 0) + 1e-18, abs(n["epsilon_pencil_photon_mm_mrad"] or 0) + 1e-18], color="#4477aa")
    ax[0].set_yscale("log"); ax[0].axhline(1e-9, color="r", ls="--", label="tolerance 1e-9"); ax[0].set_ylabel("RMS emittance (mm*mrad)"); ax[0].set_title("Pencil-beam null"); ax[0].legend()
    ax[1].bar(["e- before", "e- after", "photon before", "photon after"], [n["mean_ek_before_electron"], n["mean_ek_after_electron"], n["mean_ek_before_photon"], n["mean_ek_after_photon"]], color="#228833")
    ax[1].set_ylabel("mean kinetic energy (MeV)"); ax[1].set_title("45 deg rotation: energy conserved"); fig.tight_layout()
    fig.savefig(OUT / "fig3_null_and_rotation_invariance.png", dpi=130); plt.close(fig)
    pngs = ["fig1_phase_space_twiss_ellipse.png", "fig2_divergence_energy_sweep.png", "fig3_null_and_rotation_invariance.png"]
    rep["pngs_present"] = all((OUT / p).is_file() and (OUT / p).stat().st_size > 0 for p in pngs)
    csvs = ["twiss_baseline_metrics.csv", "divergence_sweep.csv", "energy_spread_sweep.csv", "pencil_null_invariance.csv", "metrics.csv"]
    rep["C4_artifacts"] = bool(rep["pngs_present"] and all((OUT / c).stat().st_size > 0 for c in csvs))
    (OUT / "validation_report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    names = ["ground_truth.json", "validation_report.json", "metrics.csv", "twiss.json", "sweep.json", "null.json"] + csvs[:-1]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as b:
        for nme in names:
            p = locate(nme); info = b.gettarinfo(str(p), arcname=nme); info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            b.addfile(info, open(p, "rb"))
    print("rendered", rep["C4_artifacts"])


if __name__ == "__main__":
    c = sys.argv[1]
    {"generate": generate, "twiss": twiss_branch, "sweep": sweep_branch, "nullctl": null_branch, "validate": validate, "render": render}[c]()
