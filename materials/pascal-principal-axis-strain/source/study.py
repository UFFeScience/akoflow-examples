"""PASCal principal-axis strain study on SYNTHETIC lattice-parameter series (seed 42)."""
import csv
import json
import os
import sys
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 42
SIGMA_A = 1e-4  # Angstrom noise on cell lengths
# principal coefficients: thermal in MK^-1 (1e-6 /K), pressure compressibility in TPa^-1; second value = rotation (deg) about b
TRUE = {
    "temperature": {"orthorhombic": ([-8.0, 12.0, 35.0], 0.0), "monoclinic": ([-5.0, 15.0, 30.0], 20.0)},
    "pressure": {"orthorhombic": ([-15.0, 30.0, 60.0], 0.0), "monoclinic": ([-10.0, 25.0, 50.0], 20.0)},
}
M0 = {"orthorhombic": (7.0, 9.0, 12.0, 90.0), "monoclinic": (7.0, 9.0, 12.0, 100.0)}
PC, NU = -0.05, 0.6  # empirical pressure law ln(L/L0) = -A[(P-PC)^NU - (-PC)^NU], PASCal's own functional family
T = np.linspace(100, 300, 10)
P = np.linspace(0.0, 1.0, 11)  # GPa
P_MED = float(np.median(P))  # compressibility is reported at the median pressure


def amplitude(k_tpa):
    """A such that -d ln L/dP = k at the median pressure (k in TPa^-1, P in GPa)."""
    return k_tpa * 1e-3 / (NU * (P_MED - PC) ** (NU - 1))
CELL_H = ["a_A", "b_A", "c_A", "alpha_deg", "beta_deg", "gamma_deg"]


def basis(system):
    a, b, c, beta = M0[system]
    br = np.radians(beta)
    return np.array([[a, 0, 0], [0, b, 0], [c * np.cos(br), 0, c * np.sin(br)]])


def rotation(theta):
    t = np.radians(theta)
    c, s = np.cos(t), np.sin(t)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def cell_from(m):
    a, b, c = (np.linalg.norm(v) for v in m)

    def ang(u, v):
        return np.degrees(np.arccos(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v))))

    return [a, b, c, ang(m[1], m[2]), ang(m[0], m[2]), ang(m[0], m[1])]


def series(system, coefs, theta, x, x0, scale, sign, noise, rng):
    q = rotation(theta)
    rows = []
    for xi in x:
        if sign < 0:
            lg = -np.array([amplitude(k) for k in coefs]) * ((xi - PC) ** NU - (x0 - PC) ** NU)
        else:
            lg = np.array(coefs) * scale * (xi - x0)
        f = q @ np.diag(np.exp(lg)) @ q.T
        cell = np.array(cell_from(basis(system) @ f.T))
        if noise:
            cell[:3] += rng.normal(0, SIGMA_A, 3)
        rows.append(cell)
    return np.array(rows)


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def read_csv(name):
    with open(OUT / name, newline="") as h:
        return list(csv.DictReader(h))


def locate():
    if not os.path.isdir("inputs"):
        return
    for root, _d, files in os.walk("inputs"):
        for f in files:
            dst = OUT / f
            if not dst.exists():
                dst.write_bytes((Path(root) / f).read_bytes())


def generate():
    rng = np.random.default_rng(SEED)
    for kind, x, x0, scale, sign, xn in (("temperature", T, T[0], 1e-6, 1, "T_K"), ("pressure", P, 0.0, 1e-3, -1, "P_GPa")):
        for system in ("orthorhombic", "monoclinic"):
            coefs, theta = TRUE[kind][system]
            for noisy in (False, True):
                cells = series(system, coefs, theta, x, x0, scale, sign, noisy, rng)
                tag = "noisy" if noisy else "clean"
                write_csv(f"{kind}-{system}-{tag}.csv", [xn] + CELL_H,
                          [[round(float(xi), 6)] + [f"{v:.8f}" for v in c] for xi, c in zip(x, cells)])
    cell = [f"{v:.8f}" for v in cell_from(basis("monoclinic"))]
    write_csv("null-constant.csv", ["T_K"] + CELL_H, [[round(float(t), 6)] + cell for t in T])
    write_csv("truth.csv", ["kind", "system", "noise_sigma_A", "principal_true_sorted", "unit"],
              [[k, s, SIGMA_A, " ".join(str(v) for v in sorted(c)), "MK-1" if k == "temperature" else "TPa-1"]
               for k, d in TRUE.items() for s, (c, _t) in d.items()])
    print("generated synthetic inputs, seed", SEED)


def fit_one(kind, name, xerr):
    from PASCal.core import fit
    from PASCal.options import Options, PASCalDataType
    rows = read_csv(name)
    xk = [k for k in rows[0] if k.endswith("_K") or k.endswith("_GPa")][0]
    x = np.array([float(r[xk]) for r in rows])
    cells = np.array([[float(r[h]) for h in CELL_H] for r in rows])
    dt = PASCalDataType.TEMPERATURE if kind == "temperature" else PASCalDataType.PRESSURE
    res = fit(x, np.full_like(x, xerr), cells, Options(data_type=dt))
    nc = res.named_coefficients
    pc = np.asarray(res.principal_components, float)
    err = None
    for k in ("CalAlphaErr", "KErr", "CalKErr", "CompErr"):
        if k in nc:
            err = np.asarray(nc[k], float)
    vol = None
    for k in ("VolCoef", "VolK", "VolComp"):
        if k in nc:
            vol = float(nc[k])
    return pc, err, vol, list(nc.keys())


def branch(kind):
    xerr = 0.1 if kind == "temperature" else 0.001
    out = []
    for system in ("orthorhombic", "monoclinic"):
        coefs = TRUE[kind][system][0]
        for tag in ("clean", "noisy"):
            pc, err, vol, keys = fit_one(kind, f"{kind}-{system}-{tag}.csv", xerr)
            order = np.argsort(pc)
            out.append({"kind": kind, "system": system, "noise": tag, "recovered": [float(v) for v in pc[order]],
                        "recovered_err": None if err is None else [float(v) for v in err[order]],
                        "true": sorted(coefs), "volumetric": vol, "coefficient_keys": keys})
    (OUT / f"{kind}-fit.json").write_text(json.dumps(out, indent=1))
    unit = "MK-1" if kind == "temperature" else "TPa-1"
    write_csv(f"{kind}-fit.csv", ["system", "noise", "axis", "true", "recovered", "recovered_err", "unit"],
              [[r["system"], r["noise"], i + 1, r["true"][i], f"{r['recovered'][i]:.6f}",
                "" if r["recovered_err"] is None else f"{r['recovered_err'][i]:.6f}", unit]
               for r in out for i in range(3)])
    for r in out:
        print(kind, r["system"], r["noise"], r["recovered"], "true", r["true"], "vol", r["volumetric"], "err", r["recovered_err"])


def null():
    pc, _err, vol, _keys = fit_one("temperature", "null-constant.csv", 0.1)
    (OUT / "null-fit.json").write_text(json.dumps({"principal": [float(v) for v in pc], "volumetric": vol}, indent=1))
    write_csv("null-fit.csv", ["axis", "principal_coefficient_MK-1"], [[i + 1, f"{v:.3e}"] for i, v in enumerate(pc)])
    print("null", pc, vol)


def validate():
    t = json.loads((OUT / "temperature-fit.json").read_text())
    p = json.loads((OUT / "pressure-fit.json").read_text())
    n = json.loads((OUT / "null-fit.json").read_text())
    rules = []
    for r in t:
        rel = [abs(a - b) / abs(b) for a, b in zip(r["recovered"], r["true"])]
        if r["noise"] == "clean":
            rules.append((f"R1 temperature {r['system']} clean within 5%", max(rel) <= 0.05, f"max rel err {max(rel):.4f}"))
        else:
            e = r["recovered_err"]
            ok = e is not None and all(abs(a - b) <= 3 * s for a, b, s in zip(r["recovered"], r["true"], e))
            d = "/".join(f"{abs(a - b):.3f}" for a, b in zip(r["recovered"], r["true"]))
            s = "/".join(f"{v:.3f}" for v in (e or []))
            rules.append((f"R1 temperature {r['system']} noisy within 3 sigma", ok, f"abs diff {d} sigma {s}"))
    for r in p:
        rel = [abs(a - b) / abs(b) for a, b in zip(r["recovered"], r["true"])]
        sign = all(np.sign(a) == np.sign(b) for a, b in zip(r["recovered"], r["true"]))
        rules.append((f"R2 pressure {r['system']} {r['noise']} within 5% and sign", max(rel) <= 0.05 and sign,
                      f"max rel err {max(rel):.4f}, signs ok {sign}"))
    mx = max(abs(v) for v in n["principal"])
    rules.append(("R3 null |strain|<=1e-6", mx <= 1e-6, f"max {mx:.2e}"))
    for kind, rs in (("temperature", t), ("pressure", p)):
        for r in rs:
            if r["volumetric"] is not None and r["noise"] == "clean":
                s = sum(r["recovered"])
                rules.append((f"R4 {kind} {r['system']} sum vs volumetric within 2%",
                              abs(s - r["volumetric"]) <= 0.02 * abs(r["volumetric"]), f"sum {s:.3f} vol {r['volumetric']:.3f}"))
    files = sorted(f.name for f in OUT.iterdir() if f.is_file())
    rules.append(("R5 all outputs exist and non-empty", all((OUT / f).stat().st_size > 0 for f in files), f"{len(files)} files"))
    write_csv("validation.csv", ["rule", "passed", "detail"], [[a, int(b), c] for a, b, c in rules])
    (OUT / "validation.json").write_text(json.dumps([{"rule": a, "passed": bool(b), "detail": c} for a, b, c in rules], indent=1))
    print("passed", sum(1 for r in rules if r[1]), "of", len(rules))
    for a, b, c in rules:
        print("PASS" if b else "FAIL", a, c)


def report():
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    for ax, kind, x, xl in ((axs[0], "temperature", T, "T (K)"), (axs[1], "pressure", P, "P (GPa)")):
        rows = read_csv(f"{kind}-orthorhombic-clean.csv")
        for h, col in zip(("a_A", "b_A", "c_A"), ("C0", "C1", "C2")):
            v = np.array([float(r[h]) for r in rows])
            ax.plot(x, v / v[0] - 1, "o-", color=col, label=h[0])
        ax.set_xlabel(xl)
        ax.set_ylabel("relative length change")
        ax.set_title(kind + " (synthetic orthorhombic)")
        ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "strain-vs-T-P.png", dpi=130)
    plt.close(fig)
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.5))
    for ax, kind, unit in ((axs[0], "temperature", "MK$^{-1}$"), (axs[1], "pressure", "TPa$^{-1}$")):
        d = json.loads((OUT / f"{kind}-fit.json").read_text())
        labels = []
        for i, r in enumerate(d):
            ax.scatter([i] * 3, r["recovered"], marker="o", color="C0")
            ax.scatter([i] * 3, r["true"], marker="_", s=300, color="k")
            labels.append(f"{r['system'][:5]} {r['noise']}")
        ax.set_xticks(range(len(d)))
        ax.set_xticklabels(labels, rotation=30, fontsize=8)
        ax.set_ylabel(f"principal coefficient ({unit})")
        ax.set_title(f"{kind}: recovered (dots) vs true (bars)")
    fig.tight_layout()
    fig.savefig(OUT / "recovered-vs-true.png", dpi=130)
    plt.close(fig)
    n = json.loads((OUT / "null-fit.json").read_text())
    fig, ax = plt.subplots(figsize=(4.5, 3.5))
    ax.bar(["1", "2", "3"], [max(abs(v), 1e-20) for v in n["principal"]])
    ax.axhline(1e-6, color="r", ls="--")
    ax.set_yscale("log")
    ax.set_ylim(1e-20, 1e-3)
    ax.set_title("null: |principal| vs 1e-6 limit")
    fig.tight_layout()
    fig.savefig(OUT / "null-control.png", dpi=130)
    plt.close(fig)
    v = json.loads((OUT / "validation.json").read_text())
    (OUT / "validation-report.md").write_text("# Validation report (synthetic data)\n\n" + "\n".join(
        f"- {'PASS' if r['passed'] else 'FAIL'} {r['rule']}: {r['detail']}" for r in v) + "\n")
    import tarfile
    with tarfile.open("results-bundle.tar.gz", "w:gz") as tf:
        for f in sorted(OUT.iterdir()):
            if f.suffix in (".csv", ".json", ".md"):
                tf.add(f, arcname=f.name)
    (OUT / "results-bundle.tar.gz").write_bytes(Path("results-bundle.tar.gz").read_bytes())
    print("report done")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd != "generate":
        locate()
    {"generate": generate, "temperature": lambda: branch("temperature"), "pressure": lambda: branch("pressure"),
     "nullcase": null, "validate": validate, "report": report}[cmd]()
