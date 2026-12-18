"""Reading Brazil (Kapelinski et al., ENIAC 2026): Path A offline re-scoring of the committed
run of record of 14 open OCR engines on Brazilian documents (MIT, commit 23327ea).
Stages: prepare | branch-reproduce | branch-degradation | branch-tables | branch-frontier | aggregate | render
"""
import hashlib, json, os, resource, subprocess, sys, tarfile, time
from pathlib import Path

REPO = Path("/opt/ocr-bench"); COMMIT = "23327eab0c1668d8380e28e1a13950bf2ad16b2d"
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
HEADLINE = {"surya_ids_fvr": 0.921, "qwen25vl_forms_fvr": 0.97, "qwen25vl_hyb_ned": 97.53}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def peak_mib():
    return round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024, 1)


def cli(args, log):
    t = time.time()
    p = subprocess.run([sys.executable, "-m", "ocr_bench", *args], cwd=REPO, capture_output=True, text=True)
    (OUT / log).write_text(p.stdout + ("\n--- stderr ---\n" + p.stderr if p.stderr else ""))
    return p.returncode, round(time.time() - t, 2)


def timing(name, **kw):
    (OUT / f"{name}_timing.json").write_text(json.dumps({**kw, "peak_child_rss_mib": peak_mib()}, indent=1))


def prepare():
    assert (REPO / "UPSTREAM_COMMIT").read_text().strip() == COMMIT
    files = sorted(p for d in ("results", "data") for p in (REPO / d).rglob("*") if p.is_file())
    with (OUT / "input-manifest.csv").open("w") as f:
        f.write("path,bytes,sha256\n")
        for p in files:
            f.write(f"{p.relative_to(REPO)},{p.stat().st_size},{sha(p)}\n")
    import ocr_bench, rapidfuzz
    cfg = {"upstream": "https://github.com/CristhianKapelinski/ocr-ptbr-benchmark", "commit": COMMIT, "license": "MIT",
           "files": len(files), "bytes": sum(p.stat().st_size for p in files),
           "versions": {"python": sys.version.split()[0], "rapidfuzz": rapidfuzz.__version__},
           "bootstrap_seed": 20260609, "headline_reference": HEADLINE}
    (OUT / "benchmark-config.json").write_text(json.dumps(cfg, indent=1)); print(json.dumps(cfg))


def branch_reproduce():
    rc, s = cli(["reproduce"], "reproduce.log")
    for n in ("consolidated_results.json", "results_macros.generated.tex"):
        (OUT / n).write_bytes((REPO / "results" / n).read_bytes())
    timing("reproduce", rc=rc, wall_s=s); print("reproduce rc", rc, s)
    if rc: sys.exit(rc)


def branch_degradation():
    from ocr_bench.aggregate import consolidate
    from ocr_bench.config import DEGRADATION_ORDER
    t = time.time(); rc, _ = cli(["matrix"], "matrix.log"); res = consolidate()
    rows = ["engine,display,type," + ",".join(DEGRADATION_ORDER) + ",overall_ned"]
    for k, r in res.items():
        h = r.get("hyb") or {}
        if "by_degradation" in h:
            rows.append(",".join([k, r["display"], r["type"]] + [str(h["by_degradation"].get(d, "")) for d in DEGRADATION_ORDER] + [str(h["ned"])]))
    (OUT / "degradation-matrix.csv").write_text("\n".join(rows) + "\n")
    timing("degradation", rc=rc, wall_s=round(time.time() - t, 2)); print("degradation rc", rc)
    if rc: sys.exit(rc)


def branch_tables():
    rc, s = cli(["tables"], "tables.txt"); rc2, s2 = cli(["tables", "--latex"], "tables-latex.txt")
    timing("tables", rc=rc or rc2, wall_s=round(s + s2, 2)); print("tables rc", rc, rc2)
    if rc or rc2: sys.exit(1)


def branch_frontier():
    from ocr_bench.aggregate import consolidate
    from ocr_bench.figure import render
    t = time.time(); res = consolidate()
    rows = ["engine,display,type,params,forms_fvr,forms_ci_lo,forms_ci_hi,ids_fvr,ids_ci_lo,ids_ci_hi,rib_ned,hyb_ned,en_fvr,forms_med_s,ids_med_s,rib_med_s,hyb_med_s"]
    g = lambda r, a, k: "" if not r.get(a) or r[a].get(k) is None else r[a][k]
    ci = lambda r, a, i: "" if not r.get(a) or not r[a].get("ci") else r[a]["ci"][i]
    for k, r in res.items():
        L = r.get("latency") or {}
        rows.append(",".join(str(x) for x in [k, r["display"], r["type"], r.get("params", ""), g(r, "forms", "fvr"), ci(r, "forms", 0), ci(r, "forms", 1),
                    g(r, "ids", "fvr"), ci(r, "ids", 0), ci(r, "ids", 1), g(r, "rib", "ned"), g(r, "hyb", "ned"), g(r, "en", "fvr"),
                    L.get("forms_med", ""), L.get("ids_med", ""), L.get("rib_med", ""), L.get("hyb_med", "")]))
    (OUT / "engine-metrics.csv").write_text("\n".join(rows) + "\n")
    render(res, OUT / "fig1_cost_accuracy_frontier.png")
    timing("frontier", rc=0, wall_s=round(time.time() - t, 2)); print("frontier ok")


def aggregate():
    import pandas as pd
    t = time.time()
    pt = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"], cwd=REPO, capture_output=True, text=True)
    (OUT / "pytest.log").write_text(pt.stdout + pt.stderr)
    m = pd.read_csv(OUT / "engine-metrics.csv").set_index("engine")
    obs = {"surya_ids_fvr": float(m.loc["surya", "ids_fvr"]), "qwen25vl_forms_fvr": float(m.loc["qwen25vl", "forms_fvr"]),
           "qwen25vl_hyb_ned": float(m.loc["qwen25vl", "hyb_ned"])}
    rlog = (OUT / "reproduce.log").read_text()
    tim = {n: json.loads((OUT / f"{n}_timing.json").read_text()) for n in ("reproduce", "degradation", "tables", "frontier")}
    pb = json.loads((OUT / "consolidated_results.json").read_text())["_paired_bootstrap"]
    rep = {"C1_macro_fidelity": {"pass": tim["reproduce"]["rc"] == 0 and "PASS: reproduced" in rlog,
                                 "observed": [l.strip() for l in rlog.splitlines() if "OK: all" in l or "FAIL" in l]},
           "C2_bootstrap_CIs_within_tolerance": {"pass": tim["reproduce"]["rc"] == 0,
                                                 "observed": {k: {kk: v.get(kk) for kk in ("diff", "ci_lo", "ci_hi", "ci_excludes_zero") if kk in v} for k, v in pb.items()}},
           "C3_headline_metrics": {"pass": all(abs(obs[k] - HEADLINE[k]) < 1e-9 for k in HEADLINE), "observed": obs, "reference": HEADLINE},
           "C4_unit_tests": {"pass": pt.returncode == 0, "observed": (pt.stdout.strip().splitlines() or [""])[-1]},
           "C5_determinism": {"status": "evaluated by comparing the daemon run with an independent local re-run (README)"},
           "C6_two_slot_speedup": {"status": "not measured (1-slot reference run only)"},
           "branch_timing": tim}
    (OUT / "validation-report.json").write_text(json.dumps(rep, indent=1, default=str))
    timing("aggregate", rc=pt.returncode, wall_s=round(time.time() - t, 2))
    print(json.dumps({k: v.get("pass") for k, v in rep.items() if isinstance(v, dict)}))


def render():
    import matplotlib.pyplot as plt, numpy as np, pandas as pd
    d = pd.read_csv(OUT / "degradation-matrix.csv").set_index("display").sort_values("overall_ned", ascending=False)
    cols = [c for c in d.columns if c not in ("engine", "type", "overall_ned")]
    fig, ax = plt.subplots(figsize=(11, 6.2)); v = d[cols].to_numpy(float)
    im = ax.imshow(v, cmap="viridis", vmin=np.nanmin(v), vmax=100, aspect="auto")
    ax.set_xticks(range(len(cols)), cols, rotation=30, ha="right"); ax.set_yticks(range(len(d)), [f"{i} ({o:.1f})" for i, o in zip(d.index, d.overall_ned)])
    for i in range(v.shape[0]):
        for j in range(v.shape[1]):
            if not np.isnan(v[i, j]): ax.text(j, i, f"{v[i, j]:.1f}", ha="center", va="center", fontsize=7.5, color="w" if v[i, j] < 85 else "k")
    fig.colorbar(im, label="NED score (100 = perfect)"); ax.set_title("Degraded Portuguese scans (HYB, n=224): NED by degradation type")
    fig.tight_layout(); fig.savefig(OUT / "fig2_degradation_heatmap.png", dpi=150); plt.close(fig)
    m = pd.read_csv(OUT / "engine-metrics.csv")
    axes = [("forms_fvr", "Forms FVR"), ("ids_fvr", "IDs FVR"), ("rib_ned", "Clean prose NED/100"), ("hyb_ned", "Degraded NED/100")]
    fig, ax = plt.subplots(figsize=(11, 5)); x = np.arange(len(m)); w = 0.2
    for k, (c, lab) in enumerate(axes):
        y = m[c].to_numpy(float) / (100 if "ned" in c else 1); ax.bar(x + (k - 1.5) * w, y, w, label=lab)
    ax.set_xticks(x, m.display, rotation=35, ha="right"); ax.set_ylim(0, 1.05); ax.set_ylabel("score (higher is better)")
    ax.set_title("Accuracy of 14 open OCR engines on four Brazilian document types (missing bar = not evaluated)"); ax.legend(ncol=4, fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "fig3_engine_accuracy_profile.png", dpi=150); plt.close(fig)
    bundle = OUT / "results-bundle.tar.gz"
    with tarfile.open(bundle, "w:gz") as t:
        for p in sorted(OUT.glob("*")):
            if p.name != bundle.name and p.suffix in (".csv", ".json", ".png", ".txt", ".log", ".tex"):
                t.add(p, arcname=f"results/{p.name}")
    print("rendered", sha(bundle))


if __name__ == "__main__":
    a = sys.argv[1]
    {"prepare": prepare, "branch-reproduce": branch_reproduce, "branch-degradation": branch_degradation, "branch-tables": branch_tables,
     "branch-frontier": branch_frontier, "aggregate": aggregate, "render": render}[a]()
