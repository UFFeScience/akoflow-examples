"""Aggregate branch outputs, check pre-declared criteria, and render figures."""
import csv, json, math, os, sys, tarfile
from pathlib import Path

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
E, NU, L, H = 2.0e5, 0.3, 10.0, 1.0


def locate(name):
    p = OUT / name
    if p.is_file():
        return p
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def rd(name):
    with open(locate(name), newline="") as h:
        return list(csv.DictReader(h))


def aggregate():
    mesh, lin, nul = rd("mesh-convergence.csv"), rd("load-linearity.csv"), rd("zero-load-null.csv")
    tip = [float(r["tip_abs_uy"]) for r in mesh]
    U = [float(r["strain_energy_U"]) for r in mesh]
    resid = [float(r["energy_work_rel_residual"]) for r in mesh]
    inc = lambda v: all(b > a for a, b in zip(v, v[1:]))
    chg = lambda v: abs(v[-1] - v[-2]) / abs(v[-1])
    du = max(abs(float(r["disp_ratio_minus_1"])) for r in lin)
    de = max(abs(float(r["energy_ratio_minus_1"])) for r in lin)
    n = nul[0]
    eb = (1.0 * L**3) / (3 * (E / (1 - NU**2)) * H**3 / 12)  # Euler-Bernoulli plane-strain tip, P = 1
    checks = {
        "A1_energy_work_identity_le_1e-10": {"value": max(resid), "pass": max(resid) <= 1e-10},
        "A2_monotonic_increase_U_and_tip": {"U_increasing": inc(U), "tip_increasing": inc(tip), "pass": inc(U) and inc(tip)},
        "A3_finest_two_change_le_2pct": {"U_change": chg(U), "tip_change": chg(tip), "pass": chg(U) <= 0.02 and chg(tip) <= 0.02},
        "B_load_scaling_le_1e-10": {"max_disp_dev": du, "max_energy_dev": de, "pass": du <= 1e-10 and de <= 1e-10},
        "C_zero_load_null": {"max_abs_u": float(n["max_abs_u"]), "max_abs_stress": float(n["max_abs_stress"]), "abs_U": float(n["abs_U"]),
                              "pass": float(n["max_abs_u"]) <= 1e-12 and float(n["max_abs_stress"]) <= 1e-12 and float(n["abs_U"]) <= 1e-12},
    }
    rep = {"checks": checks, "all_pass": all(c["pass"] for c in checks.values()),
           "euler_bernoulli_tip_reference": eb, "finest_tip_over_euler_bernoulli": tip[-1] / eb}
    (OUT / "validation_report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    with open(OUT / "metrics_summary.csv", "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n")
        w.writerow(["level", "nx", "ny", "dofs", "tip_abs_uy", "strain_energy_U", "energy_work_rel_residual", "max_abs_stress"])
        for r in mesh:
            w.writerow([r[k] for k in ("level", "nx", "ny", "dofs", "tip_abs_uy", "strain_energy_U", "energy_work_rel_residual", "max_abs_stress")])
    print(json.dumps(rep["checks"], sort_keys=True))


def render():
    import matplotlib.pyplot as plt
    mesh, lin = rd("mesh-convergence.csv"), rd("load-linearity.csv")
    dofs = [int(r["dofs"]) for r in mesh]
    tip = [float(r["tip_abs_uy"]) for r in mesh]
    U = [float(r["strain_energy_U"]) for r in mesh]
    eb = (L**3) / (3 * (E / (1 - NU**2)) * H**3 / 12)
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    ax[0].semilogx(dofs, tip, "o-", label="LowLevelFEM Q4"); ax[0].axhline(eb, ls="--", c="gray", label="Euler-Bernoulli")
    ax[0].set(xlabel="DOFs", ylabel="|tip uy|", title="Tip deflection vs refinement"); ax[0].legend()
    ax[1].semilogx(dofs, U, "s-", c="C1"); ax[1].set(xlabel="DOFs", ylabel="strain energy U", title="Strain energy vs refinement")
    fig.tight_layout(); fig.savefig(OUT / "fig_mesh_convergence.png", dpi=140); plt.close(fig)
    c = [float(r["factor"]) for r in lin]
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    ax[0].loglog(c, [float(r["tip_abs_uy"]) for r in lin], "o-"); ax[0].set(xlabel="load factor c", ylabel="|tip uy|", title="Displacement ~ c")
    ax[1].loglog(c, [float(r["strain_energy_U"]) for r in lin], "s-", c="C1"); ax[1].set(xlabel="load factor c", ylabel="U", title="Energy ~ c^2")
    fig.tight_layout(); fig.savefig(OUT / "fig_load_linearity.png", dpi=140); plt.close(fig)
    rep = json.loads(locate("validation_report.json").read_text())
    names = list(rep["checks"]); vals = [1 if rep["checks"][k]["pass"] else 0 for k in names]
    fig, ax = plt.subplots(figsize=(8, 3.5))
    ax.barh(names, vals, color=["tab:green" if v else "tab:red" for v in vals]); ax.set_xlim(0, 1.1); ax.set_xticks([0, 1], ["fail", "pass"])
    ax.set_title("Pre-declared criteria"); fig.tight_layout(); fig.savefig(OUT / "fig_cantilever_summary.png", dpi=140); plt.close(fig)
    files = ["mesh-convergence.csv", "load-linearity.csv", "zero-load-null.csv", "metrics_summary.csv", "validation_report.json",
             "specs-mesh.csv", "specs-linearity.csv", "specs-material.csv", "specs-null.csv"]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as b:
        for n in sorted(files):
            i = b.gettarinfo(str(locate(n)), arcname=n); i.mtime = 0; i.uid = i.gid = 0; i.uname = i.gname = ""
            with open(locate(n), "rb") as hnd:
                b.addfile(i, hnd)


{"aggregate": aggregate, "render": render}[sys.argv[1]]()
