"""EEGNetv4 adversarial robustness + classical detector benchmark on BNCI2014_001 (BCI IV 2a).
Reproduces a CPU slice of Costa et al., SBSI 2026 (doi:10.5753/sbsi.2026.248345), following
BeahIF/eeg-adversarial-attacks-sbseg2025@0daa3afac6fa770ac661d334db875cedb83594b2 (MIT) with two fixes:
clean state_dict loading and stratified 80/20 holdout for detectors. Real public EEG data; no synthetic data."""
import csv, hashlib, json, os, sys, time
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SEED = 42
SUBJECTS = [int(s) for s in os.environ.get("EEG_SUBJECTS", "1,2").split(",")]
FGSM_EPS = [0.01, 0.03, 0.05, 0.1]


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def seed_all():
    import random, torch
    random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
    torch.set_num_threads(1); torch.use_deterministic_algorithms(True, warn_only=True)


def build_model(n_ch, n_cls, n_t):
    from braindecode.models import EEGNetv4
    return EEGNetv4(n_ch, n_cls, input_window_samples=n_t, final_conv_length="auto")


def prepare():
    from moabb.datasets import BNCI2014_001
    from moabb.paradigms import MotorImagery
    t = time.time()
    X, y, meta = MotorImagery(n_classes=4).get_data(BNCI2014_001(), subjects=SUBJECTS)
    X = X.astype(np.float32)
    lo, hi = float(X.min()), float(X.max())
    mu = X.mean(axis=(0, 2), keepdims=True); sd = X.std(axis=(0, 2), keepdims=True) + 1e-12
    Xn = ((np.clip((X - mu) / sd, -5, 5) + 5) / 10).astype(np.float32)
    classes = sorted(set(y)); yi = np.array([classes.index(v) for v in y], dtype=np.int64)
    np.save(OUT / "X_norm.npy", Xn); np.save(OUT / "y.npy", yi)
    man = {"dataset": "BNCI2014_001 (BCI Competition IV 2a) via MOABB 1.1.1", "subjects": SUBJECTS,
           "shape": list(Xn.shape), "classes": classes, "class_counts": np.bincount(yi).tolist(),
           "sfreq_hz": 250, "raw_min_V": lo, "raw_max_V": hi, "normalisation": "per-channel z-score, clipped to [-5,5], mapped linearly to [0,1]",
           "sha256": {"X_norm.npy": sha(OUT / "X_norm.npy"), "y.npy": sha(OUT / "y.npy")},
           "load_seconds": round(time.time() - t, 1), "license_note": "public academic data; raw files not redistributed"}
    (OUT / "dataset_manifest.json").write_text(json.dumps(man, indent=2))
    print(json.dumps(man))


def train():
    import torch
    seed_all()
    X = np.load(locate("X_norm.npy")); y = np.load(locate("y.npy"))
    rng = np.random.RandomState(SEED); idx = rng.permutation(len(y)); cut = int(0.8 * len(y))
    tr, va = idx[:cut], idx[cut:]
    m = build_model(X.shape[1], 4, X.shape[2])
    opt = torch.optim.Adam(m.parameters(), lr=1e-3)
    lossf = torch.nn.NLLLoss()  # EEGNetv4 (braindecode 0.7) ends in LogSoftmax
    Xt, yt = torch.from_numpy(X[tr]), torch.from_numpy(y[tr]); Xv, yv = torch.from_numpy(X[va]), torch.from_numpy(y[va])
    best, best_state, wait, hist = -1, None, 0, []
    for ep in range(40):
        m.train(); perm = torch.randperm(len(tr)); tot = 0.0
        for i in range(0, len(tr), 32):
            b = perm[i:i + 32]; opt.zero_grad(); l = lossf(m(Xt[b]), yt[b]); l.backward(); opt.step(); tot += float(l) * len(b)
        m.eval()
        with torch.no_grad():
            vl = float(lossf(m(Xv), yv)); acc = float((m(Xv).argmax(1) == yv).float().mean())
        hist.append({"epoch": ep + 1, "train_loss": tot / len(tr), "val_loss": vl, "val_acc": acc}); print(hist[-1], flush=True)
        if acc > best:
            best, wait = acc, 0; best_state = {k: v.clone() for k, v in m.state_dict().items()}
        else:
            wait += 1
            if wait >= 10:
                break
    torch.save(best_state, OUT / "eegnet_state_dict.pt")
    np.savez(OUT / "val_split.npz", X=X[va], y=y[va], idx=va)
    with open(OUT / "training_history.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(hist[0])); w.writeheader(); w.writerows(hist)
    cm = {"clean_val_acc": best, "chance": 0.25, "n_train": int(len(tr)), "n_val": int(len(va)), "epochs_run": len(hist),
          "C1_pass": best >= 0.45}
    (OUT / "clean_metrics.json").write_text(json.dumps(cm, indent=2)); print(cm)


def detect(Xc, Xa):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.svm import SVC
    from sklearn.neighbors import KNeighborsClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
    F = np.concatenate([Xc.mean(axis=2), Xa.mean(axis=2)]); L = np.r_[np.zeros(len(Xc)), np.ones(len(Xa))].astype(int)
    a, b, ya, yb = train_test_split(F, L, test_size=0.2, stratify=L, random_state=SEED)
    res = {}
    for name, clf in [("RandomForest", RandomForestClassifier(random_state=SEED)), ("SVM", SVC(probability=True, random_state=SEED)),
                      ("KNN", KNeighborsClassifier(n_neighbors=5))]:
        clf.fit(a, ya); p = clf.predict(b); s = clf.predict_proba(b)[:, 1]
        res[name] = {"accuracy": accuracy_score(yb, p), "macro_f1": f1_score(yb, p, average="macro"), "roc_auc": roc_auc_score(yb, s)}
    return res


def branch(kind):
    import torch, foolbox as fb
    seed_all()
    d = np.load(locate("val_split.npz")); X, y = torch.from_numpy(d["X"]), torch.from_numpy(d["y"])
    m = build_model(X.shape[1], 4, X.shape[2]); m.load_state_dict(torch.load(locate("eegnet_state_dict.pt"))); m.eval()
    fm = fb.PyTorchModel(m, bounds=(0, 1))
    with torch.no_grad():
        pred = m(X).argmax(1)
    clean = float((pred == y).float().mean()); correct = pred == y
    specs = {"fgsm": [("FGSM", fb.attacks.FGSM(), e) for e in FGSM_EPS],
             "pgd": [("PGD", fb.attacks.LinfPGD(), 0.03)],
             "deepfool": [("DeepFool", fb.attacks.LinfDeepFoolAttack(), 0.03)],
             "cw": [("CW", fb.attacks.L2CarliniWagnerAttack(steps=50), None)]}[kind]
    out = {"attack_family": kind, "clean_acc": clean, "n_val": int(len(y)), "results": []}
    for name, atk, eps in specs:
        t = time.time(); advs = []
        for i in range(0, len(y), 64):
            _, clipped, _ = atk(fm, X[i:i + 64], y[i:i + 64], epsilons=eps); advs.append(clipped.detach())
        Xa = torch.cat(advs)
        with torch.no_grad():
            pa = m(Xa).argmax(1)
        acc = float((pa == y).float().mean()); asr = float(((pa != y) & correct).sum() / max(1, int(correct.sum())))
        pert = (Xa - X).flatten(1)
        r = {"attack": name, "epsilon": eps, "adv_acc": acc, "acc_drop_pp": 100 * (clean - acc), "asr": asr,
             "mean_linf": float(pert.abs().max(1).values.mean()), "mean_l2": float(pert.norm(dim=1).mean()),
             "attack_seconds": round(time.time() - t, 1), "detectors": detect(X.numpy(), Xa.numpy())}
        out["results"].append(r); print(json.dumps(r), flush=True)
        tag = f"{name}" + (f"_eps{eps}" if eps is not None else "")
        if kind != "fgsm" or eps == 0.05:
            np.save(OUT / f"example_{kind}.npy", np.stack([X[0].numpy(), Xa[0].numpy()]))
    (OUT / f"{kind}_results.json").write_text(json.dumps(out, indent=2))


def aggregate():
    import matplotlib.pyplot as plt
    cm = json.loads(locate("clean_metrics.json").read_text())
    fams = {k: json.loads(locate(f"{k}_results.json").read_text()) for k in ("fgsm", "pgd", "deepfool", "cw")}
    rows = [r for k in fams for r in fams[k]["results"]]
    lab = lambda r: r["attack"] + (f" ε={r['epsilon']}" if r["epsilon"] is not None else "")
    with open(OUT / "attack_summary.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["attack", "epsilon", "clean_acc", "adv_acc", "acc_drop_pp", "asr", "mean_linf", "mean_l2", "attack_seconds"])
        for r in rows:
            w.writerow([r["attack"], r["epsilon"] if r["epsilon"] is not None else "", cm["clean_val_acc"], r["adv_acc"], r["acc_drop_pp"], r["asr"], r["mean_linf"], r["mean_l2"], r["attack_seconds"]])
    with open(OUT / "detector_summary.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["attack", "epsilon", "detector", "accuracy", "macro_f1", "roc_auc"])
        for r in rows:
            for dn, dv in r["detectors"].items():
                w.writerow([r["attack"], r["epsilon"] if r["epsilon"] is not None else "", dn, dv["accuracy"], dv["macro_f1"], dv["roc_auc"]])
    g = {lab(r): r for r in rows}
    key = ["FGSM ε=0.05", "PGD ε=0.03", "DeepFool ε=0.03", "CW"]
    c2n = sum(1 for k in key if g[k]["acc_drop_pp"] >= 25 or g[k]["asr"] >= 0.5)
    best = lambda k: max(g[k]["detectors"][d]["accuracy"] for d in ("RandomForest", "SVM"))
    bestall = lambda k: max(v["accuracy"] for v in g[k]["detectors"].values())
    c3a = best("FGSM ε=0.05") >= 0.70
    c3b = min(bestall("DeepFool ε=0.03"), bestall("CW")) <= bestall("FGSM ε=0.1") - 0.10
    crit = {"C1_clean_acc_ge_45": {"value": cm["clean_val_acc"], "pass": cm["clean_val_acc"] >= 0.45},
            "C2_ge3_of_4_degraded": {"value": c2n, "pass": c2n >= 3},
            "C3a_rf_or_svm_fgsm005_ge_70": {"value": best("FGSM ε=0.05"), "pass": c3a},
            "C3b_optimized_harder_by_10pp": {"value": {"fgsm0.1": bestall("FGSM ε=0.1"), "deepfool": bestall("DeepFool ε=0.03"), "cw": bestall("CW")}, "pass": c3b},
            "C4_two_slot_speedup": {"value": None, "pass": None, "note": "not measured (1-slot reference run only)"}}
    metrics = {"clean": cm, "attacks": rows, "criteria": crit}
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2))
    md = ["# Validation report", ""] + [f"- **{k}**: {'PASS' if v['pass'] else ('NOT MEASURED' if v['pass'] is None else 'FAIL')} ({json.dumps(v['value'])})" for k, v in crit.items()]
    (OUT / "validation_report.md").write_text("\n".join(md) + "\n"); print("\n".join(md))
    names = ["Clean"] + [lab(r) for r in rows]; accs = [cm["clean_val_acc"]] + [r["adv_acc"] for r in rows]
    fig, ax = plt.subplots(figsize=(10, 4.5)); ax.bar(names, [100 * a for a in accs], color=["#2a9d8f"] + ["#e76f51"] * len(rows))
    ax.plot(names[1:], [100 * r["asr"] for r in rows], "ko-", label="ASR (%)"); ax.axhline(25, ls="--", c="gray", label="chance (25%)")
    ax.set_ylabel("%"); ax.set_title(f"EEGNetv4 accuracy under white-box attacks (BNCI2014_001, subjects {SUBJECTS})"); ax.legend()
    plt.xticks(rotation=30, ha="right"); fig.tight_layout(); fig.savefig(OUT / "fig1_robustness_degradation.png", dpi=150); plt.close(fig)
    dets = ["RandomForest", "SVM", "KNN"]; M = np.array([[g[n]["detectors"][d]["accuracy"] for d in dets] for n in names[1:]])
    fig, ax = plt.subplots(figsize=(6, 5)); im = ax.imshow(M, vmin=0.4, vmax=1, cmap="viridis")
    ax.set_xticks(range(3), dets); ax.set_yticks(range(len(names) - 1), names[1:])
    for i in range(M.shape[0]):
        for j in range(3):
            ax.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", color="w" if M[i, j] < 0.75 else "k")
    fig.colorbar(im, label="holdout detection accuracy"); ax.set_title("Clean vs adversarial detection"); fig.tight_layout()
    fig.savefig(OUT / "fig2_detector_heatmap.png", dpi=150); plt.close(fig)
    fig, axs = plt.subplots(4, 1, figsize=(10, 8), sharex=True); t = np.arange(1001) / 250
    for ax, k in zip(axs, ("fgsm", "pgd", "deepfool", "cw")):
        e = np.load(locate(f"example_{k}.npy")); ax.plot(t, e[0, 7], lw=.8, label="clean (C3 idx 7)"); ax.plot(t, e[1, 7], lw=.8, alpha=.8, label="adversarial")
        ax.set_ylabel(k.upper()); ax.legend(loc="upper right", fontsize=7)
    axs[-1].set_xlabel("time (s)"); fig.suptitle("Validation epoch 0, channel index 7: clean vs adversarial"); fig.tight_layout()
    fig.savefig(OUT / "fig3_eeg_perturbation_example.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    {"prepare-data": prepare, "train-eegnet": train, "branch": lambda: branch(sys.argv[2]), "aggregate-and-report": aggregate}[sys.argv[1]]()
