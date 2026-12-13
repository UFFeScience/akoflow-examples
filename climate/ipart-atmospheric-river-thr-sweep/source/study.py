"""IPART 2.0.2 THR atmospheric-river detection on deterministic SYNTHETIC IVT fields (seed 20261213)."""
import csv, json, math, os, resource, sys, tarfile, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter

SEED = 20261213
NT = 24
LATS = np.arange(20.0, 71.0, 1.0)
LONS = np.arange(0.0, 101.0, 1.0)
KERNELS = ((2, 2, 2), (4, 3, 3), (8, 4, 4), (16, 6, 6))  # (time steps, lat cells, lon cells)
THRES = (10.0, 50.0, 100.0, 200.0)  # kg/m/s anomaly threshold
FIX_KERNEL = (4, 3, 3)
FIX_THRES = 50.0
# truth ARs: centre lat, centre lon, orientation deg from east, half-length deg, sigma width deg, peak anomaly kg/m/s
TRUTH = [(35.0, 25.0, 40.0, 18.0, 2.5, 450.0), (50.0, 60.0, 30.0, 20.0, 2.5, 550.0), (40.0, 80.0, 60.0, 16.0, 2.5, 400.0)]
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)


def locate(name):
    d = OUT / name
    if d.is_file():
        return d
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def make_fields(with_ar=True):
    rng = np.random.default_rng(SEED)
    la, lo = np.meshgrid(LATS, LONS, indexing="ij")
    bg = 120 + 60 * np.cos(np.deg2rad(la - 20) * 2) + 15 * np.sin(np.deg2rad(lo) * 3)
    ivt = np.empty((NT,) + la.shape); mask = np.zeros((NT,) + la.shape, bool)
    for t in range(NT):
        f = bg + gaussian_filter(rng.normal(0, 1, la.shape), 3) * 60
        if with_ar:
            for (c_la, c_lo, ang, half, sig, amp) in TRUTH:
                th = math.radians(ang); drift = 0.2 * (t - NT / 2)
                dx = lo - (c_lo + drift); dy = la - c_la
                u = dx * math.cos(th) + dy * math.sin(th); v = -dx * math.sin(th) + dy * math.cos(th)
                r = np.exp(-(np.abs(u) / half) ** 4 / 2) * np.exp(-v ** 2 / (2 * sig ** 2))
                f = f + amp * r; mask[t] |= r > 0.5
        ivt[t] = np.clip(f, 1, None)
    qu = ivt * math.cos(math.radians(45)); qv = ivt * math.sin(math.radians(45))
    return ivt, qu, qv, mask


def generate():
    ivt, qu, qv, mask = make_fields(True)
    ivt0, _, _, _ = make_fields(False)
    np.savez_compressed(OUT / "ivt_synthetic.npz", ivt=ivt, qu=qu, qv=qv, truth_mask=mask, ivt_null=ivt0)
    truth = {"synthetic": True, "seed": SEED, "n_times": NT, "grid": "20-70N, 0-100E, 1 degree", "units": "kg m-1 s-1",
             "background": "120 + 60 cos(2(lat-20)) + 15 sin(3 lon) + smoothed noise (sigma 60 kg/m/s)", "truth_ars": [
                 {"lat": a[0], "lon": a[1], "angle_deg": a[2], "half_length_deg": a[3], "sigma_width_deg": a[4], "peak_anomaly": a[5]} for a in TRUTH],
             "kernels": [list(k) for k in KERNELS], "thresholds": list(THRES), "truth_pixels_per_step_mean": float(mask.sum() / NT)}
    (OUT / "ground_truth.json").write_text(json.dumps(truth, indent=2, sort_keys=True) + "\n")
    print("generated", ivt.shape)


def patch_skimage():
    import skimage.morphology as sm
    import ipart.thr as thr
    class Shim:
        def __getattr__(self, n):
            f = getattr(sm, n)
            def w(*a, **k):
                if "selem" in k: k["footprint"] = k.pop("selem")
                return f(*a, **k)
            return w
    thr.morphology = Shim()
    import networkx as nx
    for c in (nx.Graph, nx.DiGraph):
        c.edge = property(lambda self: self.adj); c.node = property(lambda self: self.nodes)
    import ipart.AR_detector as ad
    ad.morphology = Shim()


def detect(ivt, qu, qv, kernel, thres):
    from ipart import thr
    from ipart.AR_detector import findARs
    from ipart.utils import funcs
    patch_skimage()
    tt = funcs.NCVAR(np.arange(NT, dtype=float), "time", None, {"units": "hours since 2000-01-01"})
    ax = (funcs.NCVAR(np.arange(NT, dtype=float), "time", None, {"units": "hours since 2000-01-01"}),
          funcs.NCVAR(LATS, "latitude", None, {"units": "degrees_north"}), funcs.NCVAR(LONS, "longitude", None, {"units": "degrees_east"}))
    nv = funcs.NCVAR(ivt, "ivt", ax, {"name": "ivt", "units": "kg/m/s"})
    t0 = time.time(); _, recNV, anoNV = thr.THR(nv, list(kernel), verbose=False); t_thr = time.time() - t0
    t0 = time.time()
    times = [x.strftime("%Y-%m-%d %H:%M") for x in pd.date_range("2000-01-01", periods=NT, freq="6h")]
    try:
      tidx, labels, ang, cross, df = findARs(ivt, recNV.data, anoNV.data, qu, qv, LATS, LONS, times=times, thres_low=thres, verbose=False,
                                           min_area=300000.0, min_LW=1.5, min_lat=20, max_lat=80, min_length=1500, min_length_hard=1000)
      labels = np.asarray(labels.data)
    except Exception as e:
      if "at least 1 variable" not in str(e): raise
      labels = np.zeros((NT, 1) + ivt.shape[1:])  # ipart raises when no AR is found at any time step: zero detections
    t_ar = time.time() - t0
    return anoNV.data, labels, t_thr, t_ar


def score(labels, mask):
    lab = np.squeeze(labels) > 0
    tp = int((lab & mask).sum()); fp = int((lab & ~mask).sum()); fn = int((~lab & mask).sum())
    prec = tp / (tp + fp) if tp + fp else float("nan"); rec = tp / (tp + fn) if tp + fn else float("nan")
    n_obj = []
    for t in range(labels.shape[0]):
        n_obj.append(len(set(np.unique(np.squeeze(labels)[t])) - {0}))
    return {"precision": prec, "recall": rec, "iou": tp / (tp + fp + fn) if tp + fp + fn else float("nan"), "mean_ars_per_step": float(np.mean(n_obj)),
            "labelled_pixels": int(lab.sum())}


def load_data():
    z = np.load(locate("ivt_synthetic.npz")); return z["ivt"], z["qu"], z["qv"], z["truth_mask"], z["ivt_null"]


def kernel_branch():
    ivt, qu, qv, mask, _ = load_data(); rows = []
    for k in KERNELS:
        ano, labels, t_thr, t_ar = detect(ivt, qu, qv, k, FIX_THRES)
        r = {"kernel_t": k[0], "kernel_lat": k[1], "kernel_lon": k[2], "thres_low": FIX_THRES, "thr_seconds": t_thr, "findars_seconds": t_ar,
             "mean_anomaly_on_truth": float(ano[mask].mean()), "mean_anomaly_off_truth": float(ano[~mask].mean())}
        r.update(score(labels, mask)); rows.append(r); print("kernel", k, r["precision"], r["recall"], flush=True)
    pd.DataFrame(rows).to_csv(OUT / "kernel_sweep.csv", index=False, lineterminator="\n")
    (OUT / "kernel.json").write_text(json.dumps({"rows": rows, "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}, indent=2, sort_keys=True) + "\n")


def thres_branch():
    ivt, qu, qv, mask, _ = load_data(); rows = []
    for th in THRES:
        ano, labels, t_thr, t_ar = detect(ivt, qu, qv, FIX_KERNEL, th)
        r = {"kernel_t": FIX_KERNEL[0], "kernel_lat": FIX_KERNEL[1], "kernel_lon": FIX_KERNEL[2], "thres_low": th, "thr_seconds": t_thr, "findars_seconds": t_ar}
        r.update(score(labels, mask)); rows.append(r); print("thres", th, r["precision"], r["recall"], flush=True)
    pd.DataFrame(rows).to_csv(OUT / "threshold_sweep.csv", index=False, lineterminator="\n")
    (OUT / "thres.json").write_text(json.dumps({"rows": rows, "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}, indent=2, sort_keys=True) + "\n")


def null_branch():
    _, qu, qv, mask, ivt0 = load_data()
    ano, labels, t_thr, t_ar = detect(ivt0, qu, qv, FIX_KERNEL, FIX_THRES)
    lab = np.squeeze(labels) > 0
    row = {"labelled_pixels_null": int(lab.sum()), "max_anomaly_null": float(ano.max()), "kernel": list(FIX_KERNEL), "thres_low": FIX_THRES}
    pd.DataFrame([{**row, "kernel": json.dumps(row["kernel"])}]).to_csv(OUT / "null_background.csv", index=False, lineterminator="\n")
    (OUT / "null.json").write_text(json.dumps({"row": row, "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}, indent=2, sort_keys=True) + "\n")
    print("null", row)


def load(name):
    return json.load(open(locate(name + ".json")))


def validate():
    kr = load("kernel")["rows"]; tr = load("thres")["rows"]; nl = load("null")["row"]
    best = max(kr, key=lambda r: r["iou"] if r["iou"] == r["iou"] else -1)
    c1 = bool(best["recall"] >= 0.7 and best["precision"] >= 0.7)
    lo, hi = tr[0], tr[-1]
    c2 = bool(hi["labelled_pixels"] <= lo["labelled_pixels"] and hi["recall"] <= lo["recall"] + 1e-9)
    c3 = bool(nl["labelled_pixels_null"] == 0)
    rep = {"synthetic": True, "seed": SEED, "package": "ipart==2.0.2",
           "C1_truth_recovery": {"pass": c1, "best_kernel": [best["kernel_t"], best["kernel_lat"], best["kernel_lon"]], "precision": best["precision"], "recall": best["recall"], "iou": best["iou"], "tolerance": "precision>=0.7 and recall>=0.7 pixelwise"},
           "C2_threshold_monotonic": {"pass": c2, "labelled_pixels": [r["labelled_pixels"] for r in tr], "recall": [r["recall"] for r in tr]},
           "C3_null_background": {"pass": c3, "labelled_pixels_null": nl["labelled_pixels_null"], "max_anomaly_null": nl["max_anomaly_null"]},
           "peak_rss_mib": {"kernel": load("kernel")["peak_rss_mib"], "thres": load("thres")["peak_rss_mib"], "null": load("null")["peak_rss_mib"]}}
    (OUT / "validation_report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    with open(OUT / "metrics.csv", "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(["criterion", "pass"]); w.writerows([["C1_truth_recovery", c1], ["C2_threshold_monotonic", c2], ["C3_null_background", c3]])
    print(json.dumps({"C1": c1, "C2": c2, "C3": c3}))


def render():
    import matplotlib.pyplot as plt
    rep = json.load(open(locate("validation_report.json"))); kr = load("kernel")["rows"]; tr = load("thres")["rows"]
    ivt, qu, qv, mask, _ = load_data(); bk = rep["C1_truth_recovery"]["best_kernel"]
    ano, labels, _, _ = detect(ivt, qu, qv, tuple(bk), FIX_THRES); t = NT // 2
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
    for a, d, ti in zip(ax, (ivt[t], ano[t], np.squeeze(labels)[t] > 0), ("Synthetic IVT (kg/m/s)", "THR anomaly (kg/m/s)", "Detected AR mask")):
        im = a.pcolormesh(LONS, LATS, d, shading="auto"); a.contour(LONS, LATS, mask[t], levels=[0.5], colors="r", linewidths=1); a.set_title(ti); fig.colorbar(im, ax=a)
        a.set_xlabel("lon (E)"); a.set_ylabel("lat (N)")
    fig.tight_layout(); fig.savefig(OUT / "fig1_ivt_anomaly_detection.png", dpi=130); plt.close(fig)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.6)); xs = [str((r["kernel_t"], r["kernel_lat"], r["kernel_lon"])) for r in kr]
    ax[0].plot(xs, [r["precision"] for r in kr], "o-", label="precision"); ax[0].plot(xs, [r["recall"] for r in kr], "s-", label="recall"); ax[0].plot(xs, [r["iou"] for r in kr], "^-", label="IoU")
    ax[0].set_xlabel("THR kernel (t, lat, lon)"); ax[0].set_title("Kernel-size sweep"); ax[0].legend(); ax[0].tick_params(axis="x", labelsize=7)
    xt = [r["thres_low"] for r in tr]
    ax[1].plot(xt, [r["precision"] for r in tr], "o-", label="precision"); ax[1].plot(xt, [r["recall"] for r in tr], "s-", label="recall")
    ax[1].set_xlabel("thres_low (kg/m/s)"); ax[1].set_title("Anomaly-threshold sweep"); ax[1].legend()
    fig.tight_layout(); fig.savefig(OUT / "fig2_kernel_threshold_sweeps.png", dpi=130); plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 4.4)); nl = load("null")["row"]
    ax.bar(["null labelled px", "null max anomaly"], [nl["labelled_pixels_null"] + 1e-12, nl["max_anomaly_null"]], color="#4477aa"); ax.set_yscale("symlog"); ax.set_title("Background-only (no AR) control")
    fig.tight_layout(); fig.savefig(OUT / "fig3_null_control.png", dpi=130); plt.close(fig)
    pngs = ["fig1_ivt_anomaly_detection.png", "fig2_kernel_threshold_sweeps.png", "fig3_null_control.png"]
    rep["pngs_present"] = all((OUT / p).is_file() and (OUT / p).stat().st_size > 0 for p in pngs)
    csvs = ["kernel_sweep.csv", "threshold_sweep.csv", "null_background.csv", "metrics.csv"]
    rep["C4_artifacts"] = bool(rep["pngs_present"] and all(locate(c).stat().st_size > 0 for c in csvs))
    (OUT / "validation_report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    names = ["ground_truth.json", "validation_report.json", "metrics.csv", "kernel.json", "thres.json", "null.json"] + csvs[:-1]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as b:
        for nme in names:
            p = locate(nme); info = b.gettarinfo(str(p), arcname=nme); info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            b.addfile(info, open(p, "rb"))
    print("rendered", rep["C4_artifacts"])


if __name__ == "__main__":
    c = sys.argv[1]
    {"generate": generate, "kernel": kernel_branch, "thres": thres_branch, "nullctl": null_branch, "validate": validate, "render": render}[c]()
