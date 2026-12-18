"""Contextual topic models in Turftopic (KeyNMF, S3, GMM) on an offline CPU benchmark
(AkoFlow Community Explorer #1417; method adaptation of Kardos et al., JOSS 2025,
turftopic 0.33.1, MIT).

All corpora are SYNTHETIC: a deterministic 6-domain "scientific abstract" generator (seed=42)
and a token-permuted null corpus. Embeddings come from a deterministic offline encoder
(TF-IDF + TruncatedSVD(32) + L2 norm), passed through Turftopic's encoder/embeddings API.
"""
import csv, hashlib, json, os, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings("ignore")
SEED, K, PER, DIM = 42, 6, 200, 32
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
TOPICS = {
    "astronomy": "galaxy stellar telescope redshift nebula supernova orbit planet cosmic quasar spectrum luminosity dwarf cluster halo photometry exoplanet pulsar comet asteroid".split(),
    "genomics": "gene genome sequencing protein dna rna mutation allele chromosome transcription expression enzyme cell variant locus phenotype genotype mitochondria plasmid ribosome".split(),
    "climate": "rainfall temperature drought aerosol monsoon glacier ocean warming carbon precipitation humidity cyclone sediment permafrost albedo ozone emission wetland runoff snowpack".split(),
    "finance": "market stock portfolio volatility interest inflation credit bond equity dividend liquidity asset hedge pricing currency banking loan yield tax investor".split(),
    "neuroscience": "neuron synapse cortex dopamine hippocampus axon dendrite memory spike neural brain receptor glia plasticity thalamus cognition eeg fmri lesion motor".split(),
    "materials": "alloy polymer crystal lattice graphene ceramic diffusion grain fracture tensile coating nanoparticle oxide semiconductor annealing hardness porosity composite corrosion catalyst".split(),
}
NAMES = list(TOPICS)
BACKGROUND = ("study result method analysis data model approach paper sample measure effect value system "
              "observed significant increase reduce show propose novel evaluate compare estimate test experiment "
              "using based between across within higher lower large small first second new previous common general "
              "process structure function rate level factor time period region group number set case condition").split()


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(name, obj): (OUT / name).write_text(json.dumps(obj, indent=1, default=float))
def load(name): return json.loads((OUT / name).read_text())
def peak_mib(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def savefig(fig, name):
    import matplotlib.pyplot as plt
    fig.savefig(OUT / name, dpi=150, bbox_inches="tight"); plt.close(fig)


class OfflineSVDEncoder:
    """Deterministic offline sentence encoder: TF-IDF -> TruncatedSVD -> L2 normalization."""
    def __init__(self, corpus):
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.decomposition import TruncatedSVD
        self.tfidf = TfidfVectorizer(max_features=1500).fit(corpus)
        self.svd = TruncatedSVD(n_components=DIM, random_state=SEED).fit(self.tfidf.transform(corpus))

    def encode(self, sentences, **kwargs):
        from sklearn.preprocessing import normalize
        Z = self.svd.transform(self.tfidf.transform(list(sentences)))
        return normalize(Z).astype(np.float64)


def generate():
    rng = np.random.default_rng(SEED)
    docs, labels = [], []
    for k, name in enumerate(NAMES):
        for _ in range(PER):
            n = int(rng.integers(45, 66))
            src = rng.choice(3, size=n, p=[0.55, 0.35, 0.10])  # own topic, background, other topic noise
            toks = []
            for s in src:
                if s == 0: toks.append(TOPICS[name][rng.integers(len(TOPICS[name]))])
                elif s == 1: toks.append(BACKGROUND[rng.integers(len(BACKGROUND))])
                else:
                    o = NAMES[(k + 1 + rng.integers(K - 1)) % K]; toks.append(TOPICS[o][rng.integers(len(TOPICS[o]))])
            docs.append(toks); labels.append(k)
    order = rng.permutation(len(docs))
    docs = [docs[i] for i in order]; labels = np.array(labels)[order]
    # null: pool every token of the corpus, shuffle, and refill documents with the same lengths
    pool = np.array([t for d in docs for t in d]); rng.shuffle(pool)
    null, i = [], 0
    for d in docs: null.append(list(pool[i:i + len(d)])); i += len(d)
    return [" ".join(d) for d in docs], labels, [" ".join(d) for d in null]


def corpus():
    c = json.loads((OUT / "corpus.json").read_text()); n = json.loads((OUT / "null_corpus.json").read_text())
    return c, np.load(OUT / "labels.npy"), n


def encoder_for(docs):
    return OfflineSVDEncoder(docs)


def make_model(kind, enc, seed=SEED):
    from sklearn.feature_extraction.text import CountVectorizer
    from turftopic import KeyNMF, SemanticSignalSeparation, GMM
    vec = CountVectorizer()
    if kind == "keynmf": return KeyNMF(n_components=K, encoder=enc, vectorizer=vec, random_state=seed)
    if kind == "s3": return SemanticSignalSeparation(n_components=K, encoder=enc, vectorizer=vec, random_state=seed)
    if kind == "gmm": return GMM(n_components=K, encoder=enc, vectorizer=vec, random_state=seed)
    raise ValueError(kind)


def evaluate(model, dt, y):
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
    pred = np.asarray(dt).argmax(axis=1)
    topics = model.get_topics(top_k=10)
    words = [[w for w, _ in t[1]] for t in topics][:K]
    flat = [w for ws in words for w in ws]
    return pred, {
        "ARI": float(adjusted_rand_score(y, pred)), "NMI": float(normalized_mutual_info_score(y, pred)),
        "TD": len(set(flat)) / max(len(flat), 1), "nonfinite": int((~np.isfinite(np.asarray(dt))).sum()),
        "n_predicted_topics": int(len(set(pred.tolist()))), "top_words": words}


def act_generate():
    docs, y, null = generate()
    (OUT / "corpus.json").write_text(json.dumps(docs)); (OUT / "null_corpus.json").write_text(json.dumps(null))
    np.save(OUT / "labels.npy", y)
    E = encoder_for(docs).encode(docs); En = encoder_for(null).encode(null)
    np.save(OUT / "embeddings.npy", E); np.save(OUT / "null_embeddings.npy", En)
    with open(OUT / "corpus_sample.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["doc_id", "true_topic", "text", "null_text"])
        for i in range(60): w.writerow([i, NAMES[y[i]], docs[i], null[i]])
    lens = [len(d.split()) for d in docs]
    dump("corpus_meta.json", {"synthetic": True, "n_docs": len(docs), "topics": NAMES, "docs_per_topic": PER,
         "tokens_min": min(lens), "tokens_max": max(lens), "mix": {"own_topic": 0.55, "background": 0.35, "other_topic": 0.10},
         "encoder": "TfidfVectorizer(max_features=1500) + TruncatedSVD(32, random_state=42) + L2",
         "sha256": {f: sha(OUT / f) for f in ["corpus.json", "null_corpus.json", "labels.npy", "embeddings.npy", "null_embeddings.npy"]}})


def run_branch(kind):
    docs, y, _ = corpus(); E = np.load(OUT / "embeddings.npy"); enc = encoder_for(docs)
    t = time.time(); m = make_model(kind, enc); dt = m.fit_transform(docs, embeddings=E); fit_s = time.time() - t
    pred, met = evaluate(m, dt, y)
    np.save(OUT / f"{kind}_doc_topic.npy", np.asarray(dt)); np.save(OUT / f"{kind}_pred.npy", pred)
    met.update({"model": kind, "fit_seconds": round(fit_s, 3), "peak_rss_mib": peak_mib()})
    dump(f"{kind}_metrics.json", met)


def act_null_det():
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
    docs, y, null = corpus(); En = np.load(OUT / "null_embeddings.npy"); E = np.load(OUT / "embeddings.npy")
    t = time.time(); m = make_model("keynmf", encoder_for(null)); dtn = m.fit_transform(null, embeddings=En)
    predn, metn = evaluate(m, dtn, y); null_s = time.time() - t
    np.save(OUT / "null_pred.npy", predn)
    enc = encoder_for(docs)
    d1 = np.asarray(make_model("keynmf", enc).fit_transform(docs, embeddings=E))
    d2 = np.asarray(make_model("keynmf", enc).fit_transform(docs, embeddings=E))
    dump("null_determinism_metrics.json", {
        "null": {"ARI": metn["ARI"], "NMI": metn["NMI"], "TD": metn["TD"], "top_words": metn["top_words"], "fit_seconds": round(null_s, 3)},
        "determinism": {"ARI_repeat": float(adjusted_rand_score(d1.argmax(1), d2.argmax(1))),
                        "NMI_repeat": float(normalized_mutual_info_score(d1.argmax(1), d2.argmax(1))),
                        "max_abs_diff": float(np.max(np.abs(d1 - d2))),
                        "sha256_run1": hashlib.sha256(d1.tobytes()).hexdigest(), "sha256_run2": hashlib.sha256(d2.tobytes()).hexdigest()},
        "peak_rss_mib": peak_mib()})


def act_aggregate():
    ms = {k: load(f"{k}_metrics.json") for k in ("keynmf", "s3", "gmm")}; nd = load("null_determinism_metrics.json")
    c = []
    def add(i, d, ok, obs): c.append({"id": i, "criterion": d, "passed": (None if ok is None else bool(ok)), "observed": obs})
    ok = {k: m["ARI"] >= 0.70 and m["NMI"] >= 0.72 and m["TD"] >= 0.75 and m["nonfinite"] == 0 for k, m in ms.items()}
    add("C1", ">= 2 of 3 models incl. KeyNMF reach ARI>=0.70, NMI>=0.72, TD>=0.75, 0 NaN/Inf",
        ok["keynmf"] and sum(ok.values()) >= 2, {k: {x: round(ms[k][x], 4) for x in ("ARI", "NMI", "TD", "nonfinite")} | {"meets": ok[k]} for k in ms})
    gap = ms["keynmf"]["ARI"] - nd["null"]["ARI"]
    add("C2", "null KeyNMF ARI<=0.05, NMI<=0.08, ARI gap>=0.65",
        nd["null"]["ARI"] <= 0.05 and nd["null"]["NMI"] <= 0.08 and gap >= 0.65,
        {"ARI_null": round(nd["null"]["ARI"], 4), "NMI_null": round(nd["null"]["NMI"], 4), "ARI_gap": round(gap, 4)})
    det = nd["determinism"]
    add("C3", "KeyNMF repeat ARI>=0.9999 and max|diff|<=1e-10", det["ARI_repeat"] >= 0.9999 and det["max_abs_diff"] <= 1e-10,
        {"ARI_repeat": det["ARI_repeat"], "max_abs_diff": det["max_abs_diff"]})
    add("C4", "2-slot speedup >= 1.25x", None, "not measured (single 1-slot reference run)")
    need = ["corpus.json", "null_corpus.json", "embeddings.npy", "keynmf_metrics.json", "s3_metrics.json", "gmm_metrics.json", "null_determinism_metrics.json"]
    add("C5", "expected outputs exist and are non-empty (gallery checked in render-gallery)",
        all((OUT / f).exists() and (OUT / f).stat().st_size > 0 for f in need), need)
    with open(OUT / "model_comparison.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["model", "ARI", "NMI", "TD", "nonfinite", "n_predicted_topics", "fit_seconds", "top10_words_per_topic"])
        for k, m in ms.items():
            w.writerow([k, f"{m['ARI']:.4f}", f"{m['NMI']:.4f}", f"{m['TD']:.3f}", m["nonfinite"], m["n_predicted_topics"], m["fit_seconds"],
                        " | ".join(" ".join(ws) for ws in m["top_words"])])
        w.writerow(["keynmf_null", f"{nd['null']['ARI']:.4f}", f"{nd['null']['NMI']:.4f}", f"{nd['null']['TD']:.3f}", "", "", nd["null"]["fit_seconds"],
                    " | ".join(" ".join(ws) for ws in nd["null"]["top_words"])])
    best = max(ms, key=lambda k: ms[k]["ARI"])
    dump("summary_metrics.json", {"synthetic_data": True, "models": {k: {x: ms[k][x] for x in ("ARI", "NMI", "TD", "nonfinite", "n_predicted_topics", "fit_seconds")} for k in ms},
         "null_control": {x: nd["null"][x] for x in ("ARI", "NMI", "TD")}, "determinism": det, "best_model": best, "criteria": c})
    lines = ["# Validation report (#1417, synthetic corpus)", "", "| id | criterion | passed | observed |", "|---|---|---|---|"]
    lines += [f"| {x['id']} | {x['criterion']} | {'not measured' if x['passed'] is None else x['passed']} | `{json.dumps(x['observed'])}` |" for x in c]
    (OUT / "validation_report.md").write_text("\n".join(lines) + "\n")


def act_gallery():
    import matplotlib.pyplot as plt
    from sklearn.metrics import confusion_matrix
    s = load("summary_metrics.json"); ms = {k: load(f"{k}_metrics.json") for k in ("keynmf", "s3", "gmm")}
    docs, y, _ = corpus(); E = np.load(OUT / "embeddings.npy")
    labels = {"keynmf": "KeyNMF", "s3": "S³", "gmm": "GMM"}
    # fig1: metrics comparison
    fig, ax = plt.subplots(figsize=(8, 4.2)); keys = ["keynmf", "s3", "gmm"]; x = np.arange(4); wd = 0.26
    for j, met in enumerate(["ARI", "NMI", "TD"]):
        vals = [ms[k][met] for k in keys] + [s["null_control"][met]]
        b = ax.bar(x + (j - 1) * wd, vals, wd, label=met)
        for r, v in zip(b, vals): ax.text(r.get_x() + r.get_width() / 2, v + 0.01, f"{v:.2f}", ha="center", fontsize=7)
    ax.axhline(0.70, ls="--", c="grey", lw=0.8); ax.set_xticks(x); ax.set_xticklabels([labels[k] for k in keys] + ["KeyNMF on null"])
    ax.set_ylim(0, 1.1); ax.legend(ncol=3); ax.set_title("Topic recovery (ARI, NMI) and topic diversity (TD), synthetic 6-topic corpus")
    savefig(fig, "fig1_model_metrics_comparison.png")
    # fig2: 2D projection, truth vs best
    best = s["best_model"]; pred = np.load(OUT / f"{best}_pred.npy")
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.6))
    for a, lab, t in [(ax[0], y, "Ground-truth domains"), (ax[1], pred, f"{labels[best]} argmax topic")]:
        sc = a.scatter(E[:, 0], E[:, 1], c=lab, cmap="tab10", vmin=0, vmax=9, s=6); a.set_title(t); a.set_xlabel("SVD dim 1"); a.set_ylabel("SVD dim 2")
    ax[0].legend(handles=[plt.Line2D([], [], marker="o", ls="", color=plt.cm.tab10(i), label=n) for i, n in enumerate(NAMES)], fontsize=7)
    fig.suptitle("Offline TF-IDF+SVD document embeddings (first 2 of 32 dims), SYNTHETIC corpus"); savefig(fig, "fig2_embedding_topics_2d.png")
    # fig3: confusion matrices of all three models
    fig, ax = plt.subplots(1, 3, figsize=(14, 4.4))
    for a, k in zip(ax, keys):
        cm = confusion_matrix(y, np.load(OUT / f"{k}_pred.npy"), labels=range(K))
        a.imshow(cm, cmap="Blues"); a.set_title(f"{labels[k]} (ARI {ms[k]['ARI']:.2f})")
        for i in range(K):
            for j in range(K): a.text(j, i, cm[i, j], ha="center", va="center", fontsize=7, color="white" if cm[i, j] > 100 else "black")
        a.set_yticks(range(K)); a.set_yticklabels(NAMES, fontsize=7); a.set_xlabel("predicted topic")
    fig.suptitle("Ground-truth domain vs. predicted topic"); savefig(fig, "fig3_confusion_matrices.png")
    # fig4: top words per topic for each model
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.8))
    for a, k in zip(ax, keys):
        a.axis("off"); a.set_title(f"{labels[k]} top-5 words (TD {ms[k]['TD']:.2f})")
        for i, ws in enumerate(ms[k]["top_words"]): a.text(0, 1 - i / K, f"T{i}: " + ", ".join(ws[:5]), fontsize=8, va="top", transform=a.transAxes)
    savefig(fig, "fig4_top_words.png")
    figs = sorted(x.name for x in OUT.glob("*.png"))
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for f in sorted(OUT.iterdir()):
            if f.name != "results-bundle.tar.gz" and f.suffix != ".npy": tf.add(f, arcname=f"results/{f.name}")
    dump("gallery_meta.json", {"figures": figs, "bundle_sha256": sha(OUT / "results-bundle.tar.gz"), "peak_rss_mib": peak_mib()})


ACTS = {"generate-corpus": act_generate, "keynmf": lambda: run_branch("keynmf"), "s3": lambda: run_branch("s3"),
        "gmm": lambda: run_branch("gmm"), "null-control-determinism": act_null_det,
        "aggregate-and-validate": act_aggregate, "render-gallery": act_gallery}

if __name__ == "__main__":
    name = sys.argv[1]; t0 = time.time()
    ACTS[name]()
    print(json.dumps({"activity": name, "seconds": round(time.time() - t0, 2), "peak_rss_mib": peak_mib()}))
