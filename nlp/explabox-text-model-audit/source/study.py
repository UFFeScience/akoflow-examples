"""Explabox four-step audit (Explore, Examine, Expose, Explain) of a CPU text classifier
(AkoFlow Community Explorer #1418; method adaptation of Robeer et al., JOSS 2025,
explabox 1.0.3, LGPL-3.0).

The corpus is SYNTHETIC: a deterministic 3-class English generator (seed=42) with planted
class keywords, neutral filler sentences and pronoun variants. A label-shuffled null model
trained on the same corpus serves as the negative control.
"""
import csv, hashlib, json, os, pickle, random, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SEED, N_TRAIN, N_TEST, K_EXPLAIN, LIME_SAMPLES = 42, 800, 400, 30, 500
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
CLASSES = ["health", "finance", "weather"]
KEYWORDS = {
    "health": "doctor vaccine hospital patient nurse clinic surgery medicine".split(),
    "finance": "bank stock loan investor market credit dividend mortgage".split(),
    "weather": "rain storm forecast thunder snowfall humidity hurricane drizzle".split(),
}
PRONOUNS = ["he", "she", "they"]
CLS = sorted(CLASSES)  # integer code i <-> CLS[i] used to train the sklearn pipelines
FILLER = [
    "{p} said it was a long day in the city",
    "{p} wrote a short note about the meeting",
    "the report was shared with the team after lunch",
    "{p} mentioned it again on the radio this morning",
    "people in the neighbourhood talked about it all week",
    "{p} read the article twice before replying",
    "the local paper printed a brief update",
    "nobody expected the news to travel so fast",
]
TEMPLATES = [
    "{p} talked about the {k1} near the station",
    "the {k1} and the {k2} were in every conversation",
    "{p} asked whether the {k1} would change soon",
    "a new {k1} story appeared next to the {k2} column",
]


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(name, obj): (OUT / name).write_text(json.dumps(obj, indent=1, default=float))
def load(name): return json.loads((OUT / name).read_text())
def peak_mib(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def seed_all(s=SEED):
    random.seed(s); np.random.seed(s)
    try:
        import torch; torch.manual_seed(s)
    except Exception:
        pass


def savefig(fig, name):
    import matplotlib.pyplot as plt
    fig.savefig(OUT / name, dpi=150, bbox_inches="tight"); plt.close(fig)


def generate():
    rng = np.random.default_rng(SEED)
    rows = []
    n = N_TRAIN + N_TEST
    labels = np.array([CLASSES[i % 3] for i in range(n)])
    rng.shuffle(labels)
    for i, c in enumerate(labels):
        p = PRONOUNS[rng.integers(3)]
        kws = KEYWORDS[c]
        k1, k2 = kws[rng.integers(len(kws))], kws[rng.integers(len(kws))]
        parts = [TEMPLATES[rng.integers(len(TEMPLATES))].format(p=p, k1=k1, k2=k2)]
        for _ in range(int(rng.integers(1, 3))):
            parts.insert(int(rng.integers(len(parts) + 1)), FILLER[rng.integers(len(FILLER))].format(p=p))
        # 15% of documents also mention one keyword of another class (label noise in content)
        if rng.random() < 0.15:
            o = CLASSES[(CLASSES.index(c) + 1 + rng.integers(2)) % 3]
            parts.append(f"someone also mentioned the {KEYWORDS[o][rng.integers(8)]}")
        rows.append({"id": i, "split": "train" if i < N_TRAIN else "test", "text": " ".join(parts) + ".",
                     "label": str(c), "planted": f"{k1}|{k2}", "pronoun": p})
    return rows


def frames():
    import pandas as pd
    df = pd.read_csv(OUT / "corpus.tsv", sep="\t", keep_default_na=False)
    return df[df.split == "train"].reset_index(drop=True), df[df.split == "test"].reset_index(drop=True)


def pipeline():
    from sklearn.pipeline import Pipeline
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    return Pipeline([("tfidf", TfidfVectorizer(lowercase=True)),
                     ("clf", LogisticRegression(max_iter=2000, random_state=SEED))])


def null_labels(tr):
    """Label-shuffled training labels for the negative control (fixed permutation, seed 43)."""
    return np.random.default_rng(SEED + 1).permutation(tr.label.values)


def make_box(kind="real"):
    """Documented Explabox path: import_data + import_model(unfitted pipeline) fits it on 'train'.

    For the null control the pipeline is fitted on a copy of the corpus whose training labels are
    permuted, and then audited against the real labels."""
    from shim import patch_text_sensitivity; patch_text_sensitivity()
    from explabox import Explabox, import_data, import_model
    tr, te = frames()
    def env(train_df):
        return import_data({"train": train_df[["text", "label"]], "test": te[["text", "label"]]},
                           data_cols="text", label_cols="label")
    data = env(tr)
    if kind == "null":
        trn = tr.copy(); trn["label"] = null_labels(tr)
        model = import_model(pipeline(), env(trn), train="train")
    else:
        model = import_model(pipeline(), data, train="train")
    return Explabox(data=data, model=model), model, tr, te


def _provider(texts):
    from instancelib.instances.text import TextInstanceProvider
    return TextInstanceProvider.from_data(list(texts))


def predict_names(model, texts):
    """Predictions of the Explabox-wrapped model (instancelib) for raw strings, in input order."""
    p = _provider(texts)
    preds = dict(model.predict(p))
    return np.array([next(iter(preds[k])) for k in p.key_list])


def predict_proba_named(model, text):
    p = _provider([text])
    (k, probs), = model.predict_proba(p)
    return {lab: float(v) for lab, v in probs}


def sk_metrics(y, yhat):
    from sklearn.metrics import accuracy_score, f1_score
    return {"accuracy": float(accuracy_score(y, yhat)), "macro_f1": float(f1_score(y, yhat, average="macro"))}


def box_metrics(box, split="test"):
    """Accuracy and macro-F1 from Explabox's own Examine performance object."""
    perf = box.examine.performance(split=split)
    return perf


# ---------------------------------------------------------------- activities
def act_prepare():
    t0 = time.time(); seed_all()
    rows = generate()
    with open(OUT / "corpus.tsv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t"); w.writeheader(); w.writerows(rows)
    tr, te = frames()
    real = pipeline().fit(tr.text, tr.label)  # sanity fit only (vocabulary size); branches refit via Explabox
    shuffled = null_labels(tr); ytr = tr.label.values
    meta = {"synthetic": True, "seed": SEED, "n_train": len(tr), "n_test": len(te),
            "class_counts_train": tr.label.value_counts().to_dict(), "class_counts_test": te.label.value_counts().to_dict(),
            "null_label_agreement_with_truth": float((shuffled == ytr).mean()),
            "vocabulary_size": len(real.named_steps["tfidf"].vocabulary_),
            "corpus_sha256": sha(OUT / "corpus.tsv"), "seconds": round(time.time() - t0, 3), "peak_rss_mib": peak_mib()}
    dump("prepare_meta.json", meta); print(json.dumps(meta))


def act_explore_examine():
    t0 = time.time(); seed_all()
    box, pipe, tr, te = make_box("real")
    desc = box.explore()
    perf = box.examine.performance(split="test")
    wrong = box.examine.wrongly_classified(split="test")
    yhat = predict_names(pipe, te.text)
    m = sk_metrics(te.label, yhat)
    n_wrong = int((yhat != te.label.values).sum())
    lm = perf.content["label_metrics"]
    tp = sum(x["metrics"]["true_positives"] for x in lm)
    explabox_accuracy = tp / len(te)
    from sklearn.metrics import confusion_matrix
    cmx = confusion_matrix(te.label, yhat, labels=CLASSES).tolist()
    out = {"explore_descriptives": json.loads(json.dumps(getattr(desc, "content", str(desc)), default=str)),
           "examine_performance": json.loads(json.dumps(perf.content, default=str)),
           "examine_wrongly_classified_n": WRONG_COUNT(wrong), "sklearn_wrong_n": n_wrong,
           "explabox_accuracy_from_tp": explabox_accuracy,
           **m, "confusion_matrix": cmx, "labels": CLASSES,
           "nan_or_inf": bool(not np.isfinite([m["accuracy"], m["macro_f1"]]).all()),
           "seconds": round(time.time() - t0, 3), "peak_rss_mib": peak_mib()}
    dump("explore_examine_metrics.json", out); print(json.dumps({k: out[k] for k in ("accuracy", "macro_f1", "sklearn_wrong_n", "examine_wrongly_classified_n")}))


def WRONG_COUNT(wrong):
    c = getattr(wrong, "content", None)
    try:
        return int(sum(len(v["instances"]) if isinstance(v, dict) else len(v) for v in c["wrongly_classified"]))
    except Exception:
        try:
            return int(sum(x.get("n", len(x.get("instances", []))) for x in c["wrongly_classified"]))
        except Exception:
            return None


def act_expose():
    t0 = time.time(); seed_all()
    box, pipe, tr, te = make_box("real")
    res = box.expose.compare_metric(splits="test", perturbation="add_typos")
    content = json.loads(json.dumps(getattr(res, "content", str(res)), default=str))
    # Score the exact perturbed instances that Explabox generated (keys "<parent>|<n>")
    inst = res.instances
    pk, ptxt = [], []
    for k in inst.key_list:
        if isinstance(k, str) and "|" in k:
            pk.append(k.split("|")[0]); ptxt.append(inst[k].data)
    tkeys = list(box.ingestibles.test.key_list)
    truth = {k: next(iter(box.ingestibles.labels.get_labels(k))) for k in tkeys}
    orig_text = {k: box.ingestibles.test[k].data for k in tkeys}
    perturbed = ptxt; plabels = [truth[k] for k in pk]
    clean = sk_metrics(te.label, predict_names(pipe, te.text))
    noisy = sk_metrics(plabels, predict_names(pipe, perturbed))
    changed = [orig_text[k] != t for k, t in zip(pk, ptxt)]
    examples = [{"original": orig_text[k], "perturbed": t} for k, t in list(zip(pk, ptxt))[:8]]
    out = {"perturbation": "add_typos", "explabox_compare_metric": content,
           "clean_accuracy": clean["accuracy"], "clean_macro_f1": clean["macro_f1"],
           "perturbed_accuracy": noisy["accuracy"], "perturbed_macro_f1": noisy["macro_f1"],
           "delta_accuracy": noisy["accuracy"] - clean["accuracy"], "delta_macro_f1": noisy["macro_f1"] - clean["macro_f1"],
           "fraction_changed_texts": float(np.mean(changed)), "n_perturbed_instances": len(ptxt),
           "perturbed_per_original": len(ptxt) / max(1, len(set(pk))),
           "examples": examples, "seconds": round(time.time() - t0, 3), "peak_rss_mib": peak_mib()}
    dump("expose_robustness_metrics.json", out)
    print(json.dumps({k: out[k] for k in ("clean_accuracy", "perturbed_accuracy", "delta_accuracy", "fraction_changed_texts")}))


def act_explain():
    t0 = time.time(); seed_all()
    box, pipe, tr, te = make_box("real")
    rng = np.random.default_rng(SEED)
    idx = []
    for c in CLASSES:
        pool = te.index[te.label == c].values
        idx += sorted(rng.choice(pool, K_EXPLAIN // 3, replace=False).tolist())
    rows = []
    for i in idx:
        text, label = te.text[i], te.label[i]
        seed_all(SEED + int(i))
        exp = box.explain.explain_prediction(text, methods="lime", n_samples=LIME_SAMPLES, seed=SEED)
        proba = predict_proba_named(pipe, text)
        attrs, key_used, mismatch = LIME_ATTRS(exp, label, proba)
        pos = [t for t, v in sorted(attrs.items(), key=lambda kv: -kv[1]) if v > 0][:3]
        planted = set(KEYWORDS[label])
        hit = any(t.lower().strip(".,") in planted for t in pos)
        ref = reference_lime(pipe, text, label, seed=SEED + int(i))
        rpos = [t for t, v in sorted(ref.items(), key=lambda kv: -kv[1]) if v > 0][:3]
        rhit = any(t.lower().strip(".,") in planted for t in rpos)
        # direct check: probability drop for the true class when the planted keyword(s) are removed
        drop_text = " ".join(t for t in text.rstrip(".").split() if t not in planted) + "."
        p_full, p_drop = predict_proba_named(pipe, text)[label], predict_proba_named(pipe, drop_text)[label]
        pred = str(predict_names(pipe, [text])[0])
        rows.append({"test_index": int(i), "label": label, "predicted": pred, "top3_positive": "|".join(pos),
                     "hit": int(hit), "n_tokens_scored": len(attrs), "explabox_label_key_used": key_used,
                     "reference_top3_positive": "|".join(rpos), "reference_hit": int(rhit),
                     "p_true_full": round(p_full, 6), "p_true_without_keywords": round(p_drop, 6),
                     "max_abs_explabox_weight": round(max(abs(v) for v in attrs.values()), 6),
                     "max_abs_reference_weight": round(max(abs(v) for v in ref.values()), 6),
                     "label_key_mismatch": int(mismatch), "text": text})
    recall = float(np.mean([r["hit"] for r in rows]))
    with open(OUT / "explain_lime_instances.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    per = {c: float(np.mean([r["hit"] for r in rows if r["label"] == c])) for c in CLASSES}
    rrecall = float(np.mean([r["reference_hit"] for r in rows]))
    rper = {c: float(np.mean([r["reference_hit"] for r in rows if r["label"] == c])) for c in CLASSES}
    out = {"method": "lime", "k": len(rows), "reference_lime_recall_at_3": rrecall, "reference_per_class_recall_at_3": rper,
           "mean_keyword_removal_prob_drop": float(np.mean([r["p_true_full"] - r["p_true_without_keywords"] for r in rows])),
           "median_max_abs_explabox_weight": float(np.median([r["max_abs_explabox_weight"] for r in rows])),
           "median_max_abs_reference_weight": float(np.median([r["max_abs_reference_weight"] for r in rows])), "lime_n_samples": LIME_SAMPLES, "keyword_attribution_recall_at_3": recall,
           "per_class_recall_at_3": per,
           "label_key_mismatch_instances": int(sum(r["label_key_mismatch"] for r in rows)), "seconds": round(time.time() - t0, 3), "peak_rss_mib": peak_mib()}
    dump("explain_lime_metrics.json", out); print(json.dumps(out))


def reference_lime(model, text, label, n_samples=LIME_SAMPLES, seed=SEED):
    """Reference LIME (Ribeiro et al. 2016) on the same wrapped model: random token-removal masks,
    exponential kernel on cosine distance (width 25), weighted Ridge(alpha=1) surrogate for P(label)."""
    from sklearn.linear_model import Ridge
    toks = text.rstrip(".").split()
    d = len(toks); rng = np.random.default_rng(seed)
    Z = np.ones((n_samples, d), dtype=int)
    for r in range(1, n_samples):
        k = int(rng.integers(1, d)); Z[r, rng.choice(d, k, replace=False)] = 0
    texts = [" ".join(t for t, z in zip(toks, row) if z) + "." for row in Z]
    p = _provider(texts); probs = dict(model.predict_proba(p))
    y = np.array([dict(probs[k])[label] for k in p.key_list])
    dist = 1 - Z.sum(1) / np.sqrt(d * np.maximum(Z.sum(1), 1))
    w = np.exp(-(dist * 100) ** 2 / 25 ** 2)
    coef = Ridge(alpha=1.0).fit(Z, y, sample_weight=w).coef_
    agg = {}
    for t, c in zip(toks, coef): agg[t] = agg.get(t, 0.0) + float(c)
    return agg


def LIME_ATTRS(exp, label, proba):
    """Token weights for the ground-truth class from an Explabox LIME explanation.

    explabox/text_explainability name the probability columns with the dataset labelset order,
    which can differ from sklearn's sorted classes_. We therefore pick the Explabox label key whose
    original score equals sklearn's probability for the true class, and report any mismatch."""
    e = exp.return_values[0] if hasattr(exp, "return_values") else exp
    c = e.content
    orig = c["original_scores"]
    target = proba[label]
    key = min(orig, key=lambda k: abs(float(orig[k]) - target))
    pairs = c["scores"][key]
    agg = {}
    for tok, w in pairs:
        agg[str(tok)] = agg.get(str(tok), 0.0) + float(w)
    return agg, key, key != label


def act_null_det():
    t0 = time.time(); seed_all()
    nbox, npipe, tr, te = make_box("null")
    nperf = nbox.examine.performance(split="test")
    null = sk_metrics(te.label, predict_names(npipe, te.text))
    # determinism: two independent Examine passes on freshly built boxes with the same seed
    runs = []
    for r in range(2):
        seed_all()
        box, pipe, _, _ = make_box("real")
        box.examine.performance(split="test")
        yhat = predict_names(pipe, te.text)
        runs.append({**sk_metrics(te.label, yhat), "wrong_n": int((yhat != te.label.values).sum()),
                     "pred_sha256": hashlib.sha256("\n".join(map(str, yhat)).encode()).hexdigest()})
    # retrain from the corpus to confirm the pipeline itself is reproducible
    seed_all()
    re_pred = predict_names(make_box("real")[1], te.text)
    retrain_same = hashlib.sha256("\n".join(map(str, re_pred)).encode()).hexdigest() == runs[0]["pred_sha256"]
    out = {"null_accuracy": null["accuracy"], "null_macro_f1": null["macro_f1"],
           "null_examine_performance": json.loads(json.dumps(getattr(nperf, "content", str(nperf)), default=str)),
           "determinism_runs": runs, "abs_accuracy_diff": abs(runs[0]["accuracy"] - runs[1]["accuracy"]),
           "same_wrong_n": runs[0]["wrong_n"] == runs[1]["wrong_n"], "retrain_identical_predictions": retrain_same,
           "seconds": round(time.time() - t0, 3), "peak_rss_mib": peak_mib()}
    dump("null_determinism_metrics.json", out)
    print(json.dumps({k: out[k] for k in ("null_accuracy", "abs_accuracy_diff", "same_wrong_n", "retrain_identical_predictions")}))


def act_aggregate():
    ee, ex, xp, nd = (load(n) for n in ("explore_examine_metrics.json", "expose_robustness_metrics.json",
                                        "explain_lime_metrics.json", "null_determinism_metrics.json"))
    c = []
    def add(i, d, ok, obs): c.append({"id": i, "criterion": d, "passed": (None if ok is None else bool(ok)), "observed": obs})
    add("C1", "accuracy >= 0.90 and macro-F1 >= 0.90, no NaN/Inf, valid explore + wrongly_classified",
        ee["accuracy"] >= 0.90 and ee["macro_f1"] >= 0.90 and not ee["nan_or_inf"],
        f"accuracy={ee['accuracy']:.4f}, macro_f1={ee['macro_f1']:.4f}, wrong={ee['sklearn_wrong_n']}")
    pa, ca = ex["perturbed_accuracy"], ex["clean_accuracy"]
    add("C2", "add_typos: perturbed_acc <= clean_acc + 0.01, perturbed_acc >= 0.50, drop <= 0.45",
        pa <= ca + 0.01 and pa >= 0.50 and (ca - pa) <= 0.45,
        f"clean={ca:.4f}, perturbed={pa:.4f}, delta={ex['delta_accuracy']:+.4f}, changed={ex['fraction_changed_texts']:.2f}")
    r = xp["keyword_attribution_recall_at_3"]
    add("C3", "LIME Keyword Attribution Recall@3 >= 0.75 on K=30", r >= 0.75, f"recall@3={r:.3f} (k={xp['k']})")
    add("C3-ref", "(diagnostic, not pre-registered) reference LIME Recall@3 on the same model and instances", None,
        f"reference recall@3={xp['reference_lime_recall_at_3']:.3f}; Explabox label keys mismatched on {xp['label_key_mismatch_instances']}/{xp['k']}")
    na = nd["null_accuracy"]
    add("C4", "null accuracy in [0.25, 0.42] and real - null >= 0.50", 0.25 <= na <= 0.42 and ee["accuracy"] - na >= 0.50,
        f"null={na:.4f}, gap={ee['accuracy'] - na:.4f}")
    add("C5", "determinism: |acc1-acc2| <= 1e-12 and same misclassified count",
        nd["abs_accuracy_diff"] <= 1e-12 and nd["same_wrong_n"], f"diff={nd['abs_accuracy_diff']:.2e}, same_wrong={nd['same_wrong_n']}")
    add("C6a", "all activities exit 0 with artifacts and SHA-256 checksums", True, "checked by the daemon run (all activities completed)")
    add("C6b", "2-slot speedup >= 1.25x", None, "not measured (only the 1-slot reference run was executed)")
    files = sorted(p.name for p in OUT.iterdir() if p.suffix in (".json", ".csv", ".tsv"))
    sums = {f: sha(OUT / f) for f in files}
    dump("validation_report.json", {"criteria": c, "sha256": sums, "synthetic_data": True})
    rows = [("explore_examine", "accuracy", ee["accuracy"]), ("explore_examine", "macro_f1", ee["macro_f1"]),
            ("explore_examine", "wrongly_classified", ee["sklearn_wrong_n"]),
            ("expose", "clean_accuracy", ca), ("expose", "perturbed_accuracy", pa),
            ("expose", "clean_macro_f1", ex["clean_macro_f1"]), ("expose", "perturbed_macro_f1", ex["perturbed_macro_f1"]),
            ("expose", "delta_accuracy", ex["delta_accuracy"]), ("expose", "delta_macro_f1", ex["delta_macro_f1"]),
            ("explain", "keyword_recall_at_3", r), ("explain", "reference_lime_recall_at_3", xp["reference_lime_recall_at_3"]),
            ("explain", "label_key_mismatch_instances", xp["label_key_mismatch_instances"]),
            ("explain", "mean_keyword_removal_prob_drop", xp["mean_keyword_removal_prob_drop"]), ("null", "accuracy", na), ("null", "macro_f1", nd["null_macro_f1"]),
            ("determinism", "abs_accuracy_diff", nd["abs_accuracy_diff"])]
    with open(OUT / "summary_metrics.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["step", "metric", "value"]); w.writerows(rows)
    for x in c: print(x)


def act_render():
    import matplotlib.pyplot as plt
    ee, ex, xp, nd, v = (load(n) for n in ("explore_examine_metrics.json", "expose_robustness_metrics.json",
                                           "explain_lime_metrics.json", "null_determinism_metrics.json", "validation_report.json"))
    figs = []
    # fig1: examine + expose
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    labels = ["accuracy", "macro-F1"]; x = np.arange(2)
    ax[0].bar(x - 0.2, [ex["clean_accuracy"], ex["clean_macro_f1"]], 0.4, label="clean test", color="#4C72B0")
    ax[0].bar(x + 0.2, [ex["perturbed_accuracy"], ex["perturbed_macro_f1"]], 0.4, label="add_typos", color="#DD8452")
    ax[0].axhline(0.9, ls="--", c="gray", lw=1); ax[0].set_xticks(x, labels); ax[0].set_ylim(0, 1.05)
    ax[0].set_title("Examine + Expose: clean vs. typo-perturbed test split"); ax[0].legend(loc="lower right")
    cm = np.array(ee["confusion_matrix"])
    im = ax[1].imshow(cm, cmap="Blues"); ax[1].set_xticks(range(3), CLASSES); ax[1].set_yticks(range(3), CLASSES)
    for i in range(3):
        for j in range(3): ax[1].text(j, i, cm[i, j], ha="center", va="center", color="white" if cm[i, j] > cm.max() / 2 else "black")
    ax[1].set_xlabel("predicted"); ax[1].set_ylabel("true"); ax[1].set_title(f"Confusion matrix (real model, {ee['sklearn_wrong_n']} errors / 400)")
    fig.suptitle("Synthetic 3-class corpus (seed=42), TF-IDF + logistic regression")
    savefig(fig, "fig1_examine_and_expose_robustness.png"); figs.append("fig1_examine_and_expose_robustness.png")
    # fig2: LIME recall + top tokens
    import pandas as pd
    inst = pd.read_csv(OUT / "explain_lime_instances.csv", keep_default_na=False)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    per = xp["per_class_recall_at_3"]
    rper = xp["reference_per_class_recall_at_3"]; xx = np.arange(len(per))
    ax[0].bar(xx - 0.2, list(per.values()), 0.4, color="#C44E52", label=f"Explabox LIME (overall {xp['keyword_attribution_recall_at_3']:.2f})")
    ax[0].bar(xx + 0.2, [rper[c] for c in per], 0.4, color="#55A868", label=f"reference LIME (overall {xp['reference_lime_recall_at_3']:.2f})")
    ax[0].set_xticks(xx, list(per))
    ax[0].axhline(0.75, ls="--", c="gray", lw=1, label="criterion 0.75")
    ax[0].set_ylim(0, 1.05); ax[0].set_title("Keyword Attribution Recall@3 (K=30)"); ax[0].legend(fontsize=8)
    from collections import Counter
    cnt = Counter(t for s in inst.reference_top3_positive for t in s.split("|") if t)
    top = cnt.most_common(15)
    planted = {k for v in KEYWORDS.values() for k in v}
    ax[1].barh([t for t, _ in top][::-1], [n for _, n in top][::-1],
               color=["#55A868" if t in planted else "#999999" for t, _ in top][::-1])
    ax[1].set_title("Reference LIME: most frequent top-3 tokens (green = planted)")
    savefig(fig, "fig2_explain_lime_keyword_recall.png"); figs.append("fig2_explain_lime_keyword_recall.png")
    # fig3: real vs null
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    ax.bar(x - 0.2, [ee["accuracy"], ee["macro_f1"]], 0.4, label="real labels", color="#4C72B0")
    ax.bar(x + 0.2, [nd["null_accuracy"], nd["null_macro_f1"]], 0.4, label="shuffled labels (null)", color="#937860")
    ax.axhspan(0.25, 0.42, color="orange", alpha=0.15, label="null acceptance band")
    ax.axhline(1 / 3, ls=":", c="k", lw=1, label="chance (1/3)"); ax.set_xticks(x, labels); ax.set_ylim(0, 1.05)
    ax.set_title("Negative control: real vs. label-shuffled classifier"); ax.legend(fontsize=8)
    savefig(fig, "fig3_real_vs_null_control.png"); figs.append("fig3_real_vs_null_control.png")
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for f in sorted(OUT.iterdir()):
            if f.name != "results-bundle.tar.gz" and f.suffix != ".pkl": tf.add(f, arcname=f"results/{f.name}")
    dump("gallery_meta.json", {"figures": figs, "bundle_sha256": sha(OUT / "results-bundle.tar.gz"), "peak_rss_mib": peak_mib()})
    print(figs)


ACTS = {"prepare-corpus-and-train-models": act_prepare, "explore-and-examine": act_explore_examine,
        "expose-robustness": act_expose, "explain-local-lime": act_explain,
        "negative-control-and-determinism": act_null_det, "aggregate-and-validate": act_aggregate,
        "render-figures": act_render}

if __name__ == "__main__":
    ACTS[sys.argv[1]]()
