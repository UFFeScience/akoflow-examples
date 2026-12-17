"""Portuguese WikiNews 5-category news classification with TF-IDF + classical scikit-learn models.
Slice of Garcia, Shiguihara & Berton (PLOS ONE 2024, doi:10.1371/journal.pone.0296929).
Real public data (WikiNoticias dump 2026-12-01, CC BY 2.5) and the authors' scripts
(Klaifer/PortugueseNewsDataset@ce7f1ed, MIT) are baked into the image with SHA-256 checks."""
import bz2, csv, gzip, hashlib, json, os, resource, sys, tarfile, time
from pathlib import Path

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
DUMP = Path("/app/data/ptwikinews-20261201-pages-articles.xml.bz2")
DUMP_SHA = "07872a9b50a00f231fcc4b2ab2b0f218622cdee8155940efc36e7d22f97c07c4"
UPSTREAM = Path("/app/upstream")
CATS = ['Desporto', 'Crime, Direito e Justiça', 'Saúde', 'Economia e negócios', 'Política']
SEED = 42
MODELS = {
    "linear_svc": ("C", [0.1, 1.0, 5.0]),
    "logreg": ("C", [0.5, 1.0, 5.0]),
    "multinomial_nb": ("alpha", [0.1, 0.5, 1.0]),
    "complement_nb": ("alpha", [0.1, 0.5, 1.0]),
}
LABEL = {"linear_svc": "LinearSVC", "logreg": "LogisticRegression", "multinomial_nb": "MultinomialNB",
         "complement_nb": "ComplementNB", "dummy": "Dummy (stratified)"}


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def stats(name, t0):
    return {"activity": name, "seconds": round(time.perf_counter() - t0, 3),
            "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}


def wjson(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False))


def extract():
    """Stream the dump; per-page logic is the upstream extractor.py functions."""
    t0 = time.perf_counter()
    sys.path.insert(0, str(UPSTREAM))
    import extractor as up
    import mwparserfromhell
    from lxml import etree
    digest = sha(DUMP)
    ns = "{http://www.mediawiki.org/xml/export-0.11/}"
    out, seen = [], 0
    with bz2.open(DUMP, "rb") as f:
        for _ev, page in etree.iterparse(f, events=("end",), tag="{*}page"):
            seen += 1
            q = lambda tag: page.find(".//{*}" + tag)
            pns = q("ns").text
            text = q("text").text or ""
            if int(pns) == 0 and not up.is_redirect(text):
                cats, body = up.extract_categories(text)
                dates, body = up.extract_date(body)
                body = up.drop_sources(body)
                out.append({"pageid": page.find("{*}id").text, "title": q("title").text,
                            "categories": cats, "dates": dates,
                            "body": mwparserfromhell.parse(body).strip_code()})
            page.clear()
            while page.getprevious() is not None:
                del page.getparent()[0]
    with gzip.open(OUT / "wikinews_full.json.gz", "wt", encoding="utf-8") as g:
        json.dump(out, g, ensure_ascii=False)
    wjson("extract_stats.json", {"dump": DUMP.name, "dump_bytes": DUMP.stat().st_size, "sha256": digest,
                                 "sha256_match": digest == DUMP_SHA, "pages_seen": seen,
                                 "ns0_non_redirect_articles": len(out), **stats("fetch-and-extract-wikinews", t0)})
    print(json.dumps(json.loads((OUT / "extract_stats.json").read_text()), indent=1))


def split():
    """Upstream seletor.py rule (exactly one target category) + train_split.py apply/generate."""
    t0 = time.perf_counter()
    sys.path.insert(0, str(UPSTREAM))
    import train_split as ts
    with gzip.open(locate("wikinews_full.json.gz"), "rt", encoding="utf-8") as g:
        data = json.load(g)
    content = []
    for d in data:  # verbatim seletor.py logic
        matches = 0
        for c in CATS:
            if c in d["categories"]:
                matches += 1
                catfound = c
        if matches == 1:
            d["category"] = catfound
            del d["categories"]
            content.append(d)
    paper = {}
    for line in (UPSTREAM / "content/json/split_ids.csv").read_text().split("\n"):
        if line.strip():
            i, p = line.split()
            paper[int(i)] = p
    present = [d for d in content if int(d["pageid"]) in paper]
    coverage = len({int(d["pageid"]) for d in present}) / len(paper)
    if coverage >= 0.90:
        mode, corpus, parts = "paper_split_ids", present, paper
    else:
        mode, corpus = "generated_seed42", content
        parts = dict(ts.splitids(content, seed=SEED))
    labels = sorted({d["category"] for d in corpus})
    tr, te = [], []
    for d in corpus:  # train_split.applysplit sample format
        s = {"pageid": int(d["pageid"]), "text": ". ".join([d[k] or "" for k in ["title", "body"]]),
             "label": labels.index(d["category"])}
        (tr if parts[s["pageid"]] == "train" else te).append(s)
    for name, part in (("wikinews_train.json", tr), ("wikinews_test.json", te)):
        wjson(name, {"part": name.split("_")[1][:-5], "data": part, "labels": labels})
    cnt = lambda part: {labels[k]: sum(1 for s in part if s["label"] == k) for k in range(len(labels))}
    overlap = len({s["pageid"] for s in tr} & {s["pageid"] for s in te})
    wjson("dataset_stats.json", {"single_category_articles": len(content), "paper_ids": len(paper),
                                 "paper_ids_present": len(present), "paper_coverage": round(coverage, 4),
                                 "split_mode": mode, "corpus": len(corpus), "train": len(tr), "test": len(te),
                                 "train_counts": cnt(tr), "test_counts": cnt(te), "id_overlap": overlap,
                                 "labels": labels, **stats("select-and-split-corpus", t0)})
    print((OUT / "dataset_stats.json").read_text())


def train(model):
    t0 = time.perf_counter()
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import Pipeline
    from sklearn.model_selection import GridSearchCV, StratifiedKFold
    from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support, confusion_matrix
    from sklearn.svm import LinearSVC
    from sklearn.linear_model import LogisticRegression
    from sklearn.naive_bayes import MultinomialNB, ComplementNB
    from sklearn.dummy import DummyClassifier
    tr = json.loads(locate("wikinews_train.json").read_text())
    te = json.loads(locate("wikinews_test.json").read_text())
    labels = tr["labels"]
    Xtr, ytr = [s["text"] for s in tr["data"]], [s["label"] for s in tr["data"]]
    Xte, yte = [s["text"] for s in te["data"]], [s["label"] for s in te["data"]]
    est = {"linear_svc": LinearSVC(random_state=SEED, dual="auto", max_iter=5000),
           "logreg": LogisticRegression(max_iter=2000, random_state=SEED),
           "multinomial_nb": MultinomialNB(), "complement_nb": ComplementNB()}[model]
    p, grid = MODELS[model]
    pipe = Pipeline([("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=50000, sublinear_tf=True)),
                     ("clf", est)])
    gs = GridSearchCV(pipe, {"clf__" + p: grid}, scoring="f1_macro",
                      cv=StratifiedKFold(5, shuffle=True, random_state=SEED), n_jobs=1)
    gs.fit(Xtr, ytr)
    pred = gs.predict(Xte)
    res = {}

    def summ(name, yhat, best, cvs):
        pr, rc, f1, sup = precision_recall_fscore_support(yte, yhat, labels=list(range(len(labels))), zero_division=0)
        return {"model": name, "macro_f1": round(float(f1_score(yte, yhat, average="macro")), 4),
                "weighted_f1": round(float(f1_score(yte, yhat, average="weighted")), 4),
                "accuracy": round(float(accuracy_score(yte, yhat)), 4), "best_param": best, "cv_macro_f1": cvs,
                "per_class": [{"category": labels[k], "precision": round(float(pr[k]), 4), "recall": round(float(rc[k]), 4),
                               "f1": round(float(f1[k]), 4), "support": int(sup[k])} for k in range(len(labels))],
                "confusion": confusion_matrix(yte, yhat, labels=list(range(len(labels)))).tolist()}
    res[model] = summ(model, pred, {p: gs.best_params_["clf__" + p]}, round(float(gs.best_score_), 4))
    res[model]["cv_grid"] = [{p: g, "mean_macro_f1": round(float(s), 4)} for g, s in
                             zip(grid, gs.cv_results_["mean_test_score"])]
    if model == "complement_nb":
        dm = DummyClassifier(strategy="stratified", random_state=SEED).fit(Xtr, ytr)
        res["dummy"] = summ("dummy", dm.predict(Xte), {"strategy": "stratified"}, None)
    out = {"results": res, "labels": labels, "n_train": len(Xtr), "n_test": len(Xte),
           "predictions": [int(v) for v in pred], **stats("train-eval-" + model.replace("_", "-"), t0)}
    wjson(f"metrics_{model}.json", out)
    print(json.dumps({k: {m: v[m] for m in ("macro_f1", "accuracy", "best_param")} for k, v in res.items()}, indent=1),
          out["seconds"], out["peak_rss_mib"])


def aggregate():
    t0 = time.perf_counter()
    import math
    import numpy as np
    import matplotlib.pyplot as plt
    ex = json.loads(locate("extract_stats.json").read_text())
    ds = json.loads(locate("dataset_stats.json").read_text())
    allm, runtimes = {}, {}
    for m in MODELS:
        j = json.loads(locate(f"metrics_{m}.json").read_text())
        allm.update(j["results"]); runtimes[m] = (j["seconds"], j["peak_rss_mib"])
        labels = j["labels"]
    order = list(MODELS) + ["dummy"]
    with open(OUT / "metrics_summary.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["model", "macro_f1", "weighted_f1", "accuracy", "best_param", "cv_macro_f1", "branch_seconds", "branch_peak_rss_mib"])
        for m in order:
            r = allm[m]; rt = runtimes.get(m, runtimes["complement_nb"] if m == "dummy" else ("", ""))
            w.writerow([LABEL[m], r["macro_f1"], r["weighted_f1"], r["accuracy"], json.dumps(r["best_param"]),
                        "" if r["cv_macro_f1"] is None else r["cv_macro_f1"], rt[0], rt[1]])
    with open(OUT / "per_class_metrics.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["model", "category", "precision", "recall", "f1", "support"])
        for m in order:
            for c in allm[m]["per_class"]:
                w.writerow([LABEL[m], c["category"], c["precision"], c["recall"], c["f1"], c["support"]])
    # figures
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = np.arange(len(order)); mf = [allm[m]["macro_f1"] for m in order]; ac = [allm[m]["accuracy"] for m in order]
    ax.bar(x - 0.2, mf, 0.4, label="Macro-F1"); ax.bar(x + 0.2, ac, 0.4, label="Accuracy")
    for i, (a, b) in enumerate(zip(mf, ac)):
        ax.text(i - 0.2, a + 0.01, f"{a:.3f}", ha="center", fontsize=8); ax.text(i + 0.2, b + 0.01, f"{b:.3f}", ha="center", fontsize=8)
    ax.axhline(0.78, ls="--", c="gray", lw=0.8); ax.set_xticks(x); ax.set_xticklabels([LABEL[m] for m in order], rotation=15, fontsize=8)
    ax.set_ylim(0, 1.05); ax.set_ylabel("score on held-out test set"); ax.legend(loc="lower left")
    ax.set_title(f"Portuguese WikiNews, 5 categories (test n={sum(c['support'] for c in allm['logreg']['per_class'])})")
    fig.tight_layout(); fig.savefig(OUT / "model_comparison_f1.png", dpi=150); plt.close(fig)
    best = max(MODELS, key=lambda m: allm[m]["macro_f1"])
    cm = np.array(allm[best]["confusion"], dtype=float); cmn = cm / cm.sum(1, keepdims=True)
    fig, ax = plt.subplots(figsize=(6.4, 5.4)); im = ax.imshow(cmn, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(labels)):
        for k in range(len(labels)):
            ax.text(k, i, f"{cmn[i, k]:.2f}\n({int(cm[i, k])})", ha="center", va="center", fontsize=7, color="white" if cmn[i, k] > 0.5 else "black")
    ax.set_xticks(range(len(labels))); ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel("predicted"); ax.set_ylabel("true"); ax.set_title(f"Row-normalised confusion matrix, {LABEL[best]}")
    fig.colorbar(im, ax=ax, fraction=0.046); fig.tight_layout(); fig.savefig(OUT / "confusion_matrix_best.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4.2)); x = np.arange(len(labels))
    for i, m in enumerate(MODELS):
        ax.bar(x + (i - 1.5) * 0.2, [c["f1"] for c in allm[m]["per_class"]], 0.2, label=LABEL[m])
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8); ax.set_ylim(0, 1.05); ax.set_ylabel("per-class F1"); ax.legend(fontsize=7, ncol=4, loc="lower center")
    ax.set_title("Per-category F1 by classifier"); fig.tight_layout(); fig.savefig(OUT / "per_class_f1.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 3.8)); tc, ec = ds["train_counts"], ds["test_counts"]
    ax.barh(labels, [tc[l] for l in labels], label="train"); ax.barh(labels, [ec[l] for l in labels], left=[tc[l] for l in labels], label="test")
    ax.set_xlabel("articles"); ax.set_title(f"WikiNoticias corpus after seletor.py ({ds['split_mode']})"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "corpus_class_balance.png", dpi=150); plt.close(fig)
    # criteria
    lin = ["linear_svc", "logreg"]
    c = {
        "C1_dataset_integrity": dict(passed=bool(ex["sha256_match"] and ds["id_overlap"] == 0 and ds["corpus"] >= 1000 and len(labels) == 5
                                              and all(v > 0 for v in ds["train_counts"].values()) and all(v > 0 for v in ds["test_counts"].values()))),
        "C2_linear_quality": dict(passed=all(allm[m]["macro_f1"] >= 0.78 and allm[m]["accuracy"] >= 0.80 for m in lin)),
        "C3_beats_dummy": dict(passed=all(allm[m]["macro_f1"] - allm["dummy"]["macro_f1"] >= 0.40 for m in MODELS)),
        "C4_linear_vs_mnb": dict(passed=max(allm[m]["macro_f1"] for m in lin) >= allm["multinomial_nb"]["macro_f1"] - 0.02),
    }
    c["C1_dataset_integrity"]["observed"] = {k: ds[k] for k in ("corpus", "train", "test", "id_overlap", "split_mode", "paper_coverage", "train_counts", "test_counts")} | {"sha256_match": ex["sha256_match"]}
    c["C2_linear_quality"]["observed"] = {m: {"macro_f1": allm[m]["macro_f1"], "accuracy": allm[m]["accuracy"]} for m in lin}
    c["C3_beats_dummy"]["observed"] = {"dummy_macro_f1": allm["dummy"]["macro_f1"], "margins": {m: round(allm[m]["macro_f1"] - allm["dummy"]["macro_f1"], 4) for m in MODELS}}
    c["C4_linear_vs_mnb"]["observed"] = {"best_linear": max(allm[m]["macro_f1"] for m in lin), "multinomial_nb": allm["multinomial_nb"]["macro_f1"]}
    req = ["metrics_summary.csv", "per_class_metrics.csv", "model_comparison_f1.png", "confusion_matrix_best.png"]
    nan = any(v.strip().lower() == "nan" for f in ["metrics_summary.csv", "per_class_metrics.csv"] for row in csv.reader(open(OUT / f)) for v in row)
    c["C5_artifacts"] = dict(passed=all((OUT / f).stat().st_size > 0 for f in req) and not nan, observed={"files": req, "nan_found": nan})
    val = {"criteria": c, "all_passed": all(v["passed"] for v in c.values()), "best_model": LABEL[best],
           "dump_sha256": ex["sha256"], "reference": "paper Table (classical models) on 2022-04-01 dump; this run uses the 2026-12-01 dump",
           **stats("aggregate-and-validate", t0)}
    wjson("validation_report.json", val)
    print(json.dumps(val, indent=1, ensure_ascii=False))
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as b:
        for q in sorted(OUT.iterdir()):
            if q.name != "results-bundle.tar.gz":
                b.add(q, arcname=q.name)
        for name in ["extract_stats.json", "dataset_stats.json"] + [f"metrics_{m}.json" for m in MODELS]:
            if not (OUT / name).is_file():
                b.add(locate(name), arcname=name)


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"extract": extract, "split": split, "aggregate": aggregate}.get(cmd, lambda: train(sys.argv[2]))()
