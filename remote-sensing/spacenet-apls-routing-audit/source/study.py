#!/usr/bin/env python3
"""APLS routing-metric audit on the SpaceNet Las Vegas fixture (upstream CosmiQ/apls at a pinned commit, compatibility-patched)."""
import csv, hashlib, json, math, os, subprocess, sys, tarfile, time
from pathlib import Path

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
APP = Path("/app")
TOL = 1e-6
ARCHIVED = {"gt_onto_prop": 0.7973714316363272, "prop_onto_gt": 0.6837488820254419, "total": 0.7362019410731921}
FIXTURES = {  # file -> (bytes, sha256) recorded from the pinned checkout
    "gt_json_prop_wkt/ground_truth_randomized/AOI_2_Vegas_img0.geojson": (18526, "8b12a218dcbc97eb482ab854b68588384925a1c758a48c7ad51a80e5cc83aba1"),
    "gt_json_prop_wkt/proposal/sn3_sample_submission_albu.csv": (6481, "2289b8fa394e723fb0308f3dcb0ac6f1ee377d6c747e35c57757b4966e6a144f"),
}
# The 2.9 MB RGB TIFF of the fixture is not shipped (the planning context embeds the build context once per activity and would exceed the Hub snapshot limit).
# Only its georeferencing is used by the metric, so a zero-filled stub with identical size, CRS and transform is shipped instead.
ORIGINAL_TIF = {"bytes": 2889592, "sha256": "b8edfac12f8760722fedd18d646d38f5fb9b65ac7140014dbf4276989d408b3f"}
TIF_GEOREF = {"width": 1300, "height": 1300, "crs": "EPSG:4326", "transform": [2.7000000000043656e-06, 0.0, -115.1706276, 0.0, -2.7000000769233496e-06, 36.2406177]}
SETTINGS = {"snap-02": 2, "snap-04": 4, "snap-08": 8}   # max_snap_dist = topo_hole_size (metres)
BUNDLE = ("fixture-manifest.json", "apls-scores.csv", "control-results.json", "validation-report.json", "run-log-tails.txt", "scores-snap-02.csv", "scores-snap-04.csv", "scores-snap-08.csv")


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


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def git_blob(p):
    data = Path(p).read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def prepare():
    import networkx as nx
    data = APP / "apls/data"
    files, ok = {}, True
    for rel, (size, digest) in FIXTURES.items():
        p = data / rel
        got = (p.stat().st_size, sha256(p))
        files[rel] = {"bytes": got[0], "sha256": got[1], "git_blob_sha1": git_blob(p), "matches_recorded": got == (size, digest)}
        ok &= files[rel]["matches_recorded"]
    import rasterio
    with rasterio.open(data / "images/RGB-PanSharpen_AOI_2_Vegas_img0.tif") as r:
        got = {"width": r.width, "height": r.height, "crs": r.crs.to_string(), "transform": list(tuple(r.transform))[:6]}
    stub_ok = got == TIF_GEOREF
    ok &= stub_ok
    files["images/RGB-PanSharpen_AOI_2_Vegas_img0.tif"] = {"role": "georeference stub (zero-filled, same size, CRS and transform as the original)", "bytes": (data / "images/RGB-PanSharpen_AOI_2_Vegas_img0.tif").stat().st_size,
                                                           "sha256": sha256(data / "images/RGB-PanSharpen_AOI_2_Vegas_img0.tif"), "georeference_read": got,
                                                           "georeference_matches_original": stub_ok, "original_not_shipped": ORIGINAL_TIF}
    graphs = {}
    for role in ("ground_truth_randomized", "proposal"):
        g = nx.read_gpickle(data / "gt_pkl_prop_pkl" / role / "RGB-PanSharpen_AOI_2_Vegas_img0.gpickle")
        graphs[role] = {"nodes": g.number_of_nodes(), "edges": g.number_of_edges(), "type": type(g).__name__,
                        "total_length_m": round(sum(d.get("length", 0.0) for _u, _v, d in g.edges(data=True)), 3),
                        "edges_missing_length": sum(1 for _u, _v, d in g.edges(data=True) if "length" not in d)}
    compat = json.loads((APP / "compat-report.json").read_text())
    dump("fixture-manifest.json", {"upstream_commit": "4a78807cafde62b773e3a1190177526853c61207", "files": files, "all_files_match_issue": ok,
                                   "pickled_graphs": graphs, "compat_patch": compat, "units": "metres (edge 'length' in projected UTM metres)",
                                   "weight": "length", "image_for_crs": "RGB-PanSharpen_AOI_2_Vegas_img0.tif (georeference stub)"})
    print("prepared", ok, graphs)


def parse_scores(csv_path):
    with open(csv_path) as h:
        rows = list(csv.DictReader(h))
    row = next(r for r in rows if r["outroot"].startswith("RGB-PanSharpen"))
    return {k: float(row[k]) for k in ("APLS", "APLS_gt_onto_prop", "APLS_prop_onto_gt", "topo_tp_tot", "topo_fp_tot", "topo_fn_tot",
                                      "topo_precision", "topo_recall", "topo_f1", "sp_metric", "tot_meters_gt", "tot_meters_p")}


def apls(tag):
    snap = SETTINGS[tag]
    name = f"run-{tag}"
    t0 = time.time()
    proc = subprocess.run(["python3", "apls.py", "--output_name", name, "--test_method", "gt_pkl_prop_pkl",
                           "--truth_dir", "data/gt_pkl_prop_pkl/ground_truth_randomized", "--prop_dir", "data/gt_pkl_prop_pkl/proposal",
                           "--im_dir", "data/images", "--im_prefix", "RGB-PanSharpen_", "--max_snap_dist", str(snap),
                           "--topo_hole_size", str(snap), "--n_plots", "0", "--weight", "length"],
                          cwd=APP / "apls", capture_output=True, text=True)
    secs = time.time() - t0
    log = proc.stdout + proc.stderr
    Path(OUT / f"log-{tag}.txt").write_text("\n".join(log.splitlines()[-40:]) + "\n")
    if proc.returncode:
        raise SystemExit(f"apls.py failed for {tag}: " + log[-600:])
    found = list((APP / "outputs" / name).rglob("scores__*.csv"))
    if len(found) != 1:
        raise SystemExit("expected one scores csv, found %d" % len(found))
    scores = parse_scores(found[0])
    scores.update(setting=tag, max_snap_dist_m=snap, topo_hole_size_m=snap, seconds=round(secs, 3))
    (OUT / f"scores-{tag}.csv").write_text(found[0].read_text())
    dump(f"result-{tag}.json", scores)
    print(tag, scores["APLS_gt_onto_prop"], scores["APLS_prop_onto_gt"], scores["APLS"])


def controls():
    sys.path.insert(0, str(APP / "apls"))
    import apls as A
    import io, contextlib
    L = 100.0
    gt = {"A": {"A": 0.0, "B": L, "C": 2 * L}, "B": {"A": L, "B": 0.0, "C": L}, "C": {"A": 2 * L, "B": L, "C": 0.0}}

    def score(prop, label):
        with contextlib.redirect_stdout(io.StringIO()):
            C, diffs, routes, dic = A.path_sim_metric(gt, prop, control_nodes=["A", "B", "C"], min_path_length=10, diff_max=1, missing_path_len=-1, normalize=True)
        return {"case": label, "score": C, "route_diffs": [float(x) for x in diffs], "n_routes": len(routes)}
    same = {k: dict(v) for k, v in gt.items()}
    disc = {"A": {"A": 0.0, "B": L}, "B": {"A": L, "B": 0.0}, "C": {"C": 0.0}}          # C unreachable from A
    longer = {"A": {"A": 0.0, "B": L, "C": 3 * L}, "B": {"A": L, "B": 0.0, "C": 2 * L}, "C": {"A": 3 * L, "B": 2 * L, "C": 0.0}}
    far = {"A": {"A": 0.0, "B": L, "C": 10 * L}, "B": {"A": L, "B": 0.0, "C": 9 * L}, "C": {"A": 10 * L, "B": 9 * L, "C": 0.0}}
    res = [score(same, "identical"), score(disc, "disconnected"), score(longer, "longer-path 1.5x"), score(far, "much-longer 5x")]
    # independent expectation over every ordered pair of distinct control nodes: diff = min(1, |dg-dp|/dg), 1 if no proposal path
    def expect(prop):
        d = []
        for a in gt:
            for b in gt:
                if a == b:
                    continue
                dg = gt[a][b]; dp = prop[a].get(b)
                d.append(1.0 if dp is None else min(1.0, abs(dg - dp) / dg))
        return 1.0 - sum(d) / len(d)
    for r, p in zip(res, (same, disc, longer, far)):
        r["independent_expectation"] = expect(p); r["abs_diff"] = abs(r["score"] - r["independent_expectation"])
    dump("control-results.json", {"gt_chain": "A-B-C, edges 100 m each; all six ordered pairs of A, B, C are control pairs", "cases": res,
                                  "tolerance": 1e-12, "all_match": all(r["abs_diff"] <= 1e-12 for r in res)})
    print([(r["case"], round(r["score"], 4)) for r in res])


def combine(a, b):
    return 0.0 if a + b == 0 else 2.0 * a * b / (a + b)


def reduce_():
    tags = sorted(SETTINGS)
    res = {t: json.loads(locate(f"result-{t}.json").read_text()) for t in tags}
    rows = []
    for t in tags:
        r = res[t]
        rows.append([t, r["max_snap_dist_m"], r["topo_hole_size_m"], f"{r['APLS_gt_onto_prop']:.10f}", f"{r['APLS_prop_onto_gt']:.10f}", f"{r['APLS']:.10f}",
                     f"{combine(r['APLS_gt_onto_prop'], r['APLS_prop_onto_gt']):.10f}", f"{r['topo_f1']:.6f}", f"{r['sp_metric']:.4f}", f"{r['seconds']:.1f}"])
    with open(OUT / "apls-scores.csv", "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n")
        w.writerow(["setting", "max_snap_dist_m", "topo_hole_size_m", "apls_gt_onto_prop", "apls_prop_onto_gt", "apls_combined_upstream",
                    "apls_combined_independent_harmonic_mean", "topo_f1", "sp_metric", "seconds"])
        w.writerows(rows)
    ref = res["snap-04"]
    manifest = json.loads(locate("fixture-manifest.json").read_text())
    ctrl = json.loads(locate("control-results.json").read_text())
    dev = {k: ref[key] - ARCHIVED[k] for k, key in (("gt_onto_prop", "APLS_gt_onto_prop"), ("prop_onto_gt", "APLS_prop_onto_gt"), ("total", "APLS"))}
    harm = max(abs(combine(r["APLS_gt_onto_prop"], r["APLS_prop_onto_gt"]) - r["APLS"]) for r in res.values())
    checks = {"1_fixture_files_and_georeference_match_recorded_values": manifest["all_files_match_issue"],
              "2_no_missing_edge_weights": all(g["edges_missing_length"] == 0 for g in manifest["pickled_graphs"].values()),
              "3_harmonic_mean_matches_upstream_combined_1e-6": harm <= TOL,
              "4_synthetic_path_controls_match_independent_expectation": ctrl["all_match"]
              and abs(ctrl["cases"][0]["score"] - 1.0) < 1e-12 and ctrl["cases"][1]["score"] < ctrl["cases"][0]["score"],
              "5_all_scores_finite_in_unit_interval": all(0 <= r[k] <= 1 for r in res.values() for k in ("APLS", "APLS_gt_onto_prop", "APLS_prop_onto_gt"))}
    dump("validation-report.json", {"checks": checks, "reference_setting": "snap-04 (max_snap_dist 4 m, topo_hole_size 4 m)",
                                    "reference_scores": {k: ref[k] for k in ("APLS_gt_onto_prop", "APLS_prop_onto_gt", "APLS")},
                                    "archived_scores_from_upstream_sample_output": ARCHIVED, "deviation_reference_minus_archived": dev,
                                    "archived_match_within_1e-6": all(abs(v) <= TOL for v in dev.values()),
                                    "max_abs_harmonic_difference": harm,
                                    "note": "The archived sample output does not state its input mode, library versions or settings; a compatibility-patched upstream run on modern libraries is a different measurement."})
    (OUT / "run-log-tails.txt").write_text("".join(f"== {t}\n" + locate(f"log-{t}.txt").read_text() for t in tags))
    print(json.dumps(checks), dev)


def report():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    tags = sorted(SETTINGS)
    rows = list(csv.DictReader(open(locate("apls-scores.csv"))))
    val = json.loads(locate("validation-report.json").read_text())
    ctrl = json.loads(locate("control-results.json").read_text())
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    x = range(len(rows)); wdt = 0.26
    for i, (key, lab, col) in enumerate((("apls_gt_onto_prop", "ground truth onto proposal", "#3b6ea8"), ("apls_prop_onto_gt", "proposal onto ground truth", "#b5442e"), ("apls_combined_upstream", "combined (harmonic mean)", "#2e8b57"))):
        ax[0].bar([j + (i - 1) * wdt for j in x], [float(r[key]) for r in rows], wdt, label=lab, color=col)
    arch = val["archived_scores_from_upstream_sample_output"]
    for v, col in ((arch["gt_onto_prop"], "#3b6ea8"), (arch["prop_onto_gt"], "#b5442e"), (arch["total"], "#2e8b57")):
        ax[0].axhline(v, color=col, ls=":", lw=1)
    ax[0].set_xticks(list(x), [f"{r['max_snap_dist_m']} m" for r in rows]); ax[0].set_ylim(0, 1); ax[0].set_xlabel("snap tolerance = hole size")
    ax[0].set_ylabel("APLS (length weighted)"); ax[0].set_title("Las Vegas fixture (dotted: archived values)"); ax[0].legend(fontsize=7, loc="lower right")
    names = [c["case"] for c in ctrl["cases"]]
    ax[1].bar(names, [c["score"] for c in ctrl["cases"]], color="#777777")
    for i, c in enumerate(ctrl["cases"]):
        ax[1].text(i, c["score"] + 0.02, f"{c['score']:.3f}", ha="center", fontsize=8)
    ax[1].set_ylim(0, 1.1); ax[1].set_title("Synthetic A-B-C chain controls"); ax[1].tick_params(axis="x", labelsize=8, rotation=12)
    fig.tight_layout(); fig.savefig(OUT / "apls-scores-and-controls.png", dpi=150); plt.close(fig)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name); info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            with open(locate(name), "rb") as h:
                bundle.addfile(info, h)
    print("reported")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "apls":
        apls(sys.argv[2])
    else:
        {"prepare": prepare, "controls": controls, "reduce": reduce_, "report": report}[cmd]()
