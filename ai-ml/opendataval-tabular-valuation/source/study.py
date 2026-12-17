"""OpenDataVal tabular data-valuation slice (fried, 500/200/500, mix_labels 0.20, seed 42).
Real OpenML data (fetched at image build); label noise is synthetic, injected by opendataval.mix_labels."""
import csv, hashlib, json, os, resource, sys, time
from pathlib import Path
from types import SimpleNamespace
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SEED, TRAIN, VALID, TEST, NOISE, NUM_MODELS = 42, 500, 200, 500, 0.20, 200
METHODS = ["knn_shapley", "data_oob", "data_banzhaf", "loo", "random"]
LABEL = {"knn_shapley": "KNN-Shapley", "data_oob": "Data-OOB", "data_banzhaf": "Data Banzhaf",
         "loo": "Leave-One-Out", "random": "Random"}


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fetcher():
    from opendataval.dataloader import DataFetcher, mix_labels
    return DataFetcher.setup("fried", random_state=SEED, train_count=TRAIN, valid_count=VALID,
                             test_count=TEST, add_noise=mix_labels, noise_kwargs={"noise_rate": NOISE})


def model():
    from sklearn.linear_model import LogisticRegression
    from opendataval.model import ClassifierSkLearnWrapper
    return ClassifierSkLearnWrapper(LogisticRegression, 2)


def arrays(f):
    xt, yt, xv, yv, xs, ys = (np.asarray(a) for a in f.datapoints)
    return dict(x_train=xt, y_train=yt, x_valid=xv, y_valid=yv, x_test=xs, y_test=ys,
                noisy_train_indices=np.asarray(f.noisy_train_indices))


def checked_fetcher():
    """Rebuild the deterministic split and prove it equals the one exported by prepare-dataset."""
    f = fetcher()
    ref = np.load(locate("dataset_splits.npz"))
    for k, v in arrays(f).items():
        if not np.array_equal(ref[k], v):
            raise SystemExit("split mismatch in " + k)
    return f


def stats(name, t0):
    return {"activity": name, "seconds": round(time.perf_counter() - t0, 3),
            "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}


def prepare():
    t0 = time.perf_counter()
    f = fetcher(); a = arrays(f)
    np.savez(OUT / "dataset_splits.npz", **a)
    meta = json.loads(Path("/opt/data/fetch.json").read_text())
    meta.update(train=TRAIN, valid=VALID, test=TEST, noise_rate=NOISE, random_state=SEED,
                noisy_train_count=int(len(a["noisy_train_indices"])), label_noise="synthetic (opendataval.mix_labels)",
                splits_sha256=sha(OUT / "dataset_splits.npz"), **stats("prepare-dataset", t0))
    (OUT / "metadata.json").write_text(json.dumps(meta, indent=1)); print(json.dumps(meta))


def value(which):
    from opendataval.dataval import KNNShapley, DataOob, DataBanzhaf, LeaveOneOut, RandomEvaluator
    from opendataval.metrics import Metrics
    f = checked_fetcher()
    make = {"knn_shapley": lambda: KNNShapley(k_neighbors=10, random_state=SEED),
            "data_oob": lambda: DataOob(num_models=NUM_MODELS, random_state=SEED),
            "data_banzhaf": lambda: DataBanzhaf(num_models=NUM_MODELS, random_state=SEED),
            "loo": lambda: LeaveOneOut(random_state=SEED),
            "random": lambda: RandomEvaluator(random_state=SEED)}
    groups = {"knn": ["knn_shapley"], "oob": ["data_oob"], "banzhaf": ["data_banzhaf"], "loo": ["loo", "random"]}[which]
    for m in groups:
        t0 = time.perf_counter()
        ev = make[m]().train(f, model(), Metrics.ACCURACY)
        v = np.asarray(ev.evaluate_data_values(), dtype=float)
        np.save(OUT / f"values_{m}.npy", v)
        s = stats(m, t0); s.update(n=int(v.size), finite=bool(np.isfinite(v).all()))
        (OUT / f"timing_{m}.json").write_text(json.dumps(s)); print(json.dumps(s))


def evaluate():
    from opendataval.experiment.exper_methods import noisy_detection, discover_corrupted_sample, remove_high_low
    from opendataval.metrics import Metrics
    from sklearn.metrics import roc_auc_score
    f = checked_fetcher(); noisy = np.asarray(f.noisy_train_indices)
    is_noisy = np.zeros(TRAIN, bool); is_noisy[noisy] = True
    metrics, rows, curves = {}, [], {}
    for m in METHODS:
        v = np.load(locate(f"values_{m}.npy"))
        ev = SimpleNamespace(data_values=v, pred_model=model())
        f1 = noisy_detection(ev, f)["kmeans_f1"]
        disc = discover_corrupted_sample(ev, f, percentile=0.05)
        rm = remove_high_low(ev, f, model=model(), percentile=0.05, metric=Metrics.ACCURACY)
        low = next(v for k, v in rm.items() if k.startswith("remove_least")); high = next(v for k, v in rm.items() if k.startswith("remove_most"))
        i20 = int(round(0.20 / 0.05))
        auroc = float(roc_auc_score(is_noisy, -v)) if np.ptp(v) > 0 else 0.5
        t = json.loads(locate(f"timing_{m}.json").read_text())
        metrics[m] = {"f1": float(f1), "auroc": auroc, "baseline_acc": float(low[0]), "acc_remove_low20": float(low[i20]),
                      "acc_remove_high20": float(high[i20]), "seconds": t["seconds"], "peak_rss_mib": t["peak_rss_mib"],
                      "n": int(v.size), "nonfinite": int((~np.isfinite(v)).sum())}
        curves[m] = {"axis": [float(x) for x in rm["axis"]], "remove_low": [float(x) for x in low],
                     "remove_high": [float(x) for x in high],
                     "discover_axis": [float(x) for x in disc["axis"]], "found": [float(x) for x in disc["corrupt_found"]],
                     "optimal": [min(x / NOISE, 1.0) for x in disc["axis"]]}
        rows.append([m, *[metrics[m][k] for k in ("f1", "auroc", "baseline_acc", "acc_remove_low20", "acc_remove_high20", "seconds", "peak_rss_mib")]])
    (OUT / "metrics.json").write_text(json.dumps({"methods": metrics, "curves": curves}, indent=1))
    with open(OUT / "summary.csv", "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n")
        w.writerow(["method", "f1", "auroc", "baseline_acc", "acc_remove_low20", "acc_remove_high20", "seconds", "peak_rss_mib"])
        w.writerows(rows)
    print(json.dumps(metrics, indent=1))


def report():
    import tarfile
    import matplotlib.pyplot as plt
    d = json.loads(locate("metrics.json").read_text()); M, C = d["methods"], d["curves"]
    colors = dict(zip(METHODS, ("#4477aa", "#228833", "#ccbb44", "#ee6677", "#999999")))
    fig, ax = plt.subplots(figsize=(6.4, 4.6))
    for m in METHODS:
        ax.plot(C[m]["discover_axis"], C[m]["found"], marker="o", ms=3, color=colors[m], label=LABEL[m])
    ax.plot(C["random"]["discover_axis"], C["random"]["optimal"], "k--", lw=1, label="Optimal")
    ax.set_xlabel("fraction of training data inspected (lowest value first)"); ax.set_ylabel("fraction of corrupted labels found")
    ax.set_title("Corrupted-sample discovery, fried (20% synthetic label noise)"); ax.legend(fontsize=8); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(OUT / "corrupted_sample_discovery.png", dpi=150); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for m in METHODS:
        axes[0].plot(C[m]["axis"], C[m]["remove_low"][:len(C[m]["axis"])], color=colors[m], label=LABEL[m])
        axes[1].plot(C[m]["axis"], C[m]["remove_high"][:len(C[m]["axis"])], color=colors[m], label=LABEL[m])
    axes[0].set_title("Removing lowest-value points first"); axes[1].set_title("Removing highest-value points first")
    for a in axes: a.set_xlabel("fraction of training points removed"); a.grid(alpha=.3)
    axes[0].set_ylabel("test accuracy (logistic regression)"); axes[1].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "point_removal_curves.png", dpi=150); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    names = [LABEL[m] for m in METHODS]
    axes[0].bar(names, [M[m]["f1"] for m in METHODS], color=[colors[m] for m in METHODS]); axes[0].axhline(0.45, ls="--", c="k", lw=1)
    axes[0].set_ylabel("noisy_detection F1"); axes[0].set_title("Detection F1 (dashed: C1 threshold 0.45)")
    axes[1].bar(names, [M[m]["seconds"] for m in METHODS], color=[colors[m] for m in METHODS]); axes[1].set_ylabel("seconds (1 CPU)")
    axes[1].set_title("Valuation runtime")
    for a in axes: a.tick_params(axis="x", rotation=30)
    fig.tight_layout(); fig.savefig(OUT / "method_comparison_f1.png", dpi=150); plt.close(fig)
    rnd = M["random"]["f1"]
    c1_ok = [m for m in ("knn_shapley", "data_oob", "data_banzhaf") if M[m]["f1"] >= 0.45 and M[m]["f1"] - rnd >= 0.20]
    top = max(("data_oob", "knn_shapley"), key=lambda m: M[m]["f1"]); T = M[top]
    gap = T["acc_remove_low20"] - T["acc_remove_high20"]
    c2 = T["acc_remove_low20"] >= T["baseline_acc"] - 0.02 and gap >= 0.05
    pngs = ["corrupted_sample_discovery.png", "point_removal_curves.png", "method_comparison_f1.png"]
    c3 = all(M[m]["n"] == TRAIN and M[m]["nonfinite"] == 0 for m in METHODS) and all((OUT / p).stat().st_size > 0 for p in pngs)
    val = {"C1": {"pass": len(c1_ok) >= 2, "methods_passing": c1_ok, "random_f1": rnd, "f1": {m: M[m]["f1"] for m in METHODS}},
           "C2": {"pass": bool(c2), "evaluator": top, "baseline_acc": T["baseline_acc"], "acc_remove_low20": T["acc_remove_low20"],
                  "acc_remove_high20": T["acc_remove_high20"], "gap": gap},
           "C3": {"pass": bool(c3)}, "C4": {"pass": None, "note": "1-slot reference measured; 2-slot run not measured"}}
    (OUT / "validation.json").write_text(json.dumps(val, indent=1)); print(json.dumps(val, indent=1))
    names = ["metadata.json", "metrics.json", "summary.csv", "validation.json", *pngs, *[f"values_{m}.npy" for m in METHODS], *[f"timing_{m}.json" for m in METHODS]]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as b:
        for n in sorted(names):
            p = locate(n); info = b.gettarinfo(str(p), arcname=n); info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            with open(p, "rb") as h: b.addfile(info, h)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "value":
        value(sys.argv[2])
    else:
        {"prepare": prepare, "evaluate": evaluate, "report": report}[cmd]()
