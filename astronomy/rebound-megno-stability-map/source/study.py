"""REBOUND MEGNO stability map over (a2, e2). Deterministic; all initial conditions are computed (no external data)."""
import csv, json, os, sys, tarfile, time
from pathlib import Path
import numpy as np
import rebound

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
NG = int(os.environ.get("NG", "80"))
NTILES = int(os.environ.get("NTILES", "8"))
TORB = float(os.environ.get("TORB", "500"))   # inner-planet orbits
A_RANGE, E_RANGE = (1.5, 4.0), (0.0, 0.8)
ESC = 20.0


def axes():
    return np.linspace(*A_RANGE, NG), np.linspace(*E_RANGE, NG)


def point(a2, e2):
    sim = rebound.Simulation()
    sim.integrator = "whfast"; sim.dt = 0.05   # inner period 2*pi -> dt ~ P/125
    sim.add(m=1.0)
    sim.add(m=1e-3, a=1.0, e=0.0)
    sim.add(m=1e-3, a=a2, e=e2, omega=0.0, f=np.pi)
    sim.move_to_com(); sim.init_megno(seed=42)
    try:
        sim.integrate(TORB * 2 * np.pi, exact_finish_time=0)
        m = float(sim.megno())
        if not np.isfinite(m): return float("nan"), 0
        return m, 0
    except rebound.Escape:
        return float("nan"), 1
    except Exception:
        return float("nan"), 1


def locate(name):
    if (OUT / name).is_file(): return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files: return Path(root) / name
    raise SystemExit("Missing input " + name)


def rows_of(t):
    per = NG // NTILES
    return range(t * per, NG if t == NTILES - 1 else (t + 1) * per)


def cmd_prepare():
    a, e = axes()
    man = {"NG": NG, "NTILES": NTILES, "TORB": TORB, "a_range": A_RANGE, "e_range": E_RANGE, "points": NG * NG,
           "rebound": rebound.__version__, "integrator": "whfast", "dt": 0.05, "megno_seed": 42,
           "tiles": [[r.start, r.stop] for r in (rows_of(t) for t in range(NTILES))]}
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1))
    print("manifest", man["points"], "points")


def cmd_tile(t):
    t = int(t); a, e = axes(); t0 = time.time(); res = []
    for j in rows_of(t):
        for i in range(NG):
            m, esc = point(a[i], e[j]); res.append((j, i, a[i], e[j], m, esc))
    with (OUT / f"tile-{t}.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["row", "col", "a2", "e2", "megno", "escaped_or_failed"]); w.writerows(res)
    print("tile", t, len(res), "points", round(time.time() - t0, 1), "s")


def load_all():
    rows = []
    for t in range(NTILES):
        with locate(f"tile-{t}.csv").open() as f:
            rows += list(csv.DictReader(f))
    return rows


def cmd_assemble():
    rows = load_all(); seen = {(int(r["row"]), int(r["col"])) for r in rows}
    exp = {(j, i) for j in range(NG) for i in range(NG)}
    dup = len(rows) - len(seen); miss = len(exp - seen)
    rows.sort(key=lambda r: (int(r["row"]), int(r["col"])))
    with (OUT / "megno-map.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["row", "col", "a2", "e2", "megno", "escaped_or_failed"])
        for r in rows: w.writerow([r[k] for k in ("row", "col", "a2", "e2", "megno", "escaped_or_failed")])
    M = np.full((NG, NG), np.nan); E = np.zeros((NG, NG), bool)
    for r in rows:
        M[int(r["row"]), int(r["col"])] = float(r["megno"]); E[int(r["row"]), int(r["col"])] = r["escaped_or_failed"] == "1"
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 5.5))
    im = ax.imshow(np.clip(np.ma.masked_invalid(M), 1.8, 6), origin="lower", aspect="auto", cmap="viridis_r",
                   extent=[*A_RANGE, *E_RANGE])
    yy, xx = np.where(E); a, e = axes()
    ax.scatter(a[xx], e[yy], s=4, c="red", marker="x", label="escaped/failed")
    ax.set_xlabel("a2 (inner planet a=1)"); ax.set_ylabel("e2"); ax.set_title("MEGNO <Y> (2 = regular; clipped 1.8-6)")
    fig.colorbar(im, label="MEGNO"); ax.legend(loc="upper left"); fig.tight_layout(); fig.savefig(OUT / "megno-heatmap.png", dpi=130)
    fin = M[np.isfinite(M)]
    summ = {"points": len(rows), "duplicates": dup, "missing": miss, "escaped_or_failed": int(E.sum()),
            "finite_megno": int(fin.size), "regular_fraction_lt_2.5": float((fin < 2.5).mean()) if fin.size else None,
            "chaotic_fraction_gt_4": float((fin > 4).mean()) if fin.size else None}
    (OUT / "assemble-summary.json").write_text(json.dumps(summ, indent=1)); print(summ)


def cmd_validate():
    rows = load_all(); rng = np.random.default_rng(7)
    idx = rng.choice(len(rows), size=min(120, len(rows)), replace=False)
    maxd = 0.0; mask_mismatch = 0
    for k in idx:
        r = rows[int(k)]; m, esc = point(float(r["a2"]), float(r["e2"]))
        if esc != int(r["escaped_or_failed"]): mask_mismatch += 1
        elif esc == 0: maxd = max(maxd, abs(m - float(r["megno"])))
    tol = 1e-9
    summ = json.loads((OUT / "assemble-summary.json").read_text()) if (OUT / "assemble-summary.json").is_file() else json.loads(locate("assemble-summary.json").read_text())
    ok = {"sample_size": int(len(idx)), "max_abs_megno_diff": maxd, "tolerance": tol, "escape_mask_mismatches": mask_mismatch,
          "count_ok": summ["duplicates"] == 0 and summ["missing"] == 0,
          "passed": maxd <= tol and mask_mismatch == 0 and summ["duplicates"] == 0 and summ["missing"] == 0}
    (OUT / "validation.json").write_text(json.dumps(ok, indent=1)); print(ok)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:
        for n in ("manifest.json", "megno-map.csv", "megno-heatmap.png", "assemble-summary.json", "validation.json"):
            p = (OUT / n) if (OUT / n).is_file() else locate(n); tar.add(p, arcname=n)


if __name__ == "__main__":
    c = sys.argv[1]
    {"prepare": cmd_prepare, "tile": lambda: cmd_tile(sys.argv[2]), "assemble": cmd_assemble, "validate": cmd_validate}[c]()
