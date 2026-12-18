"""Shortcut-learning probes and classical TF-IDF baselines for Brazilian Portuguese fake-news detection.

Reproduction slice of Silva & Bianchi, ENIAC 2026 (doi:10.5753/eniac.2026.30035), code
guimesi/fake-news-ptbr-generalization @51b834e (MIT). Data: recogna-nlp/fakerecogna2-abstrativa
@0247b2ef (MIT). The data-loading, dedup, preprocessing, split, TF-IDF, model, bootstrap, ECE,
log-odds and probe logic below is copied verbatim from the upstream modules (cited per function);
only the torch-free packaging and the AkoFlow stage boundaries are new.
"""
import hashlib, json, math, os, pickle, resource, sys, tarfile, time, warnings
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
UP = Path(os.environ.get("UPSTREAM_DIR", "/app/upstream"))
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SEED = 42
TEST_SIZE, VAL_SIZE = 0.20, 0.10
VAL_SIZE_OF_TRAIN = round(VAL_SIZE / (1.0 - TEST_SIZE), 10)
DEDUP_THRESHOLD, DEDUP_NUM_PERM, DEDUP_SHINGLE_SIZE, MIN_TEXT_LENGTH = 0.85, 128, 5, 10
BOOTSTRAP_ITERS, CALIBRATION_BINS, CV_FOLDS = 10000, 15, 5
TOP_KS = (6, 20, 50)
REF_BASE = {"TFIDF+LogReg": (0.9315, 0.9315), "TFIDF+SVM": (0.9402, 0.9402), "TFIDF+MLP": (0.9412, 0.9412)}
BRANCH_MODEL = {"logreg": "TFIDF+LogReg", "svm": "TFIDF+SVM", "mlp": "TFIDF+MLP"}


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def dump(p, o):
    Path(p).write_text(json.dumps(o, indent=1, default=float))


def peak_mib():
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


# ---- upstream: preprocessing/text_cleaning.py (verbatim regexes + preprocess_base) ----
import re
URL_RE = re.compile(r"http\S+|www\.\S+")
MAIL_RE = re.compile(r"\S+@\S+|@\w+")
NONALPHA_RE = re.compile(r"[^a-záàâãéèêíïóôõúüç\s]")
_SW = None


def get_stopwords_pt():
    global _SW
    if _SW is None:
        from nltk.corpus import stopwords
        _SW = set(stopwords.words("portuguese"))
    return _SW


def preprocess_base(text):
    stopwords_pt = get_stopwords_pt()
    t = str(text).lower()
    t = URL_RE.sub(" ", t)
    t = MAIL_RE.sub(" ", t)
    t = NONALPHA_RE.sub(" ", t)
    return " ".join(w for w in t.split() if w not in stopwords_pt and len(w) > 2)


# ---- upstream: data/loading.py (normalize_schema, encode_labels, parse_dates, dedupe) ----
def normalize_schema(df):
    rename = {}
    for c in df.columns:
        cl = c.strip().lower()
        if cl in ("news", "text", "texto", "noticia", "body", "content"):
            rename[c] = "text"
        elif cl in ("title", "titulo", "título"):
            rename[c] = "title"
        elif cl in ("subtitle", "subtitulo", "subtítulo"):
            rename[c] = "subtitle"
        elif cl in ("category", "categoria"):
            rename[c] = "category"
        elif cl in ("author", "autor"):
            rename[c] = "author"
        elif cl in ("date", "data"):
            rename[c] = "date"
        elif cl in ("url", "link", "source_url"):
            rename[c] = "url"
        elif cl in ("label", "classe", "rotulo", "fake"):
            rename[c] = "label"
    df = df.rename(columns=rename)
    if "url" in df.columns:
        df["source"] = df["url"].astype(str).str.extract(r"https?://(?:www\.)?([^/]+)/?", expand=False)
    return df


def encode_labels(df):
    from sklearn.preprocessing import LabelEncoder
    df = df.copy(); enc = LabelEncoder()
    df["label_enc"] = enc.fit_transform(df["label"].astype(str))
    return df, list(enc.classes_)


def parse_dates(df):
    df = df.copy()
    df["date_parsed"] = pd.to_datetime(df["date"], errors="coerce", dayfirst=True)
    return df


def dedupe(df, text_col="text", thr=DEDUP_THRESHOLD, num_perm=DEDUP_NUM_PERM, shingle=DEDUP_SHINGLE_SIZE):
    from datasketch import MinHash, MinHashLSH
    df = df.copy()
    df["_clean"] = df[text_col].astype(str).str.strip().str.lower()
    df["_sha1"] = df["_clean"].apply(lambda x: hashlib.sha1(x.encode("utf-8")).hexdigest())
    n_exact = int(df["_sha1"].duplicated().sum())
    df = df.drop_duplicates("_sha1").reset_index(drop=True)
    lsh = MinHashLSH(threshold=thr, num_perm=num_perm)
    mhs = {}
    for i, txt in enumerate(df["_clean"]):
        m = MinHash(num_perm=num_perm)
        for sh in set(txt[j: j + shingle] for j in range(max(0, len(txt) - shingle + 1))):
            m.update(sh.encode("utf-8"))
        mhs[i] = m
        lsh.insert(f"d_{i}", m)
    to_drop = set()
    for i, m in mhs.items():
        for r in lsh.query(m):
            o = int(r.split("_")[1])
            if o != i and o not in to_drop and i not in to_drop:
                to_drop.add(o)
    df = df.drop(index=list(to_drop)).reset_index(drop=True)
    df = df.drop(columns=["_clean", "_sha1"])
    return df, n_exact, len(to_drop)


# ---- upstream: data/splits.py official_split_indices ----
def official_split_indices(df, label_col="label_enc", seed=SEED):
    from sklearn.model_selection import train_test_split
    idx = np.arange(len(df)); y = df[label_col].to_numpy()
    idx_tv, idx_te, y_tv, _ = train_test_split(idx, y, test_size=TEST_SIZE, stratify=y, random_state=seed)
    idx_tr, idx_vl, _, _ = train_test_split(idx_tv, y_tv, test_size=VAL_SIZE_OF_TRAIN, stratify=y_tv, random_state=seed)
    return idx_tr, idx_vl, idx_te


# ---- upstream: evaluation/bootstrap.py + calibration.py ----
def bootstrap_ci(y_true, y_pred, metric, n_boot=BOOTSTRAP_ITERS, seed=SEED, percentile=(2.5, 97.5)):
    y_true = np.asarray(y_true); y_pred = np.asarray(y_pred)
    rng = np.random.RandomState(seed); n = len(y_true); scores = []
    for _ in range(n_boot):
        idx = rng.randint(0, n, n)
        scores.append(metric(y_true[idx], y_pred[idx]))
    return float(np.percentile(scores, percentile[0])), float(np.percentile(scores, percentile[1]))


def expected_calibration_error(probs, y, n_bins=CALIBRATION_BINS):
    conf, pred = probs.max(1), probs.argmax(1)
    bins = np.linspace(0, 1, n_bins + 1); ece = 0.0; n = len(y)
    for i in range(n_bins):
        mask = (conf > bins[i]) & (conf <= bins[i + 1])
        if mask.sum() == 0:
            continue
        ece += (mask.sum() / n) * abs((pred[mask] == y[mask]).mean() - conf[mask].mean())
    return float(ece)


# ---- upstream: statistics/log_odds.py ----
def log_odds_dirichlet(counts_a, counts_b, prior=None, alpha=0.01):
    vocab = set(counts_a) | set(counts_b)
    if prior is None:
        prior = {w: alpha for w in vocab}
    na = sum(counts_a.values()); nb = sum(counts_b.values()); n0 = sum(prior.values())
    rows = []
    for w in vocab:
        ya, yb, y0 = counts_a.get(w, 0), counts_b.get(w, 0), prior.get(w, alpha)
        lo = math.log((ya + y0) / (na + n0 - ya - y0)) - math.log((yb + y0) / (nb + n0 - yb - y0))
        var = 1 / (ya + y0) + 1 / (yb + y0)
        rows.append((w, ya, yb, lo, lo / math.sqrt(var)))
    return pd.DataFrame(rows, columns=["term", "count_a", "count_b", "log_odds", "z"]).sort_values("z", ascending=False)


def build_ngram_counts(texts, n=1, max_vocab=50000):
    from sklearn.feature_extraction.text import CountVectorizer
    cv = CountVectorizer(ngram_range=(n, n), max_features=max_vocab, token_pattern=r"(?u)\b\w[\w-]+\b",
                         stop_words=list(get_stopwords_pt()))
    X = cv.fit_transform(texts)
    return dict(zip(cv.get_feature_names_out(), np.asarray(X.sum(0)).flatten())), cv


# ================================ stages ================================
def prepare():
    t0 = time.time()
    raw = UP / "data/fakerecogna_abstrativo.csv"
    df = pd.read_csv(raw)
    n_raw = len(df)
    df = normalize_schema(df)
    df, class_names = encode_labels(df)
    df = parse_dates(df)
    df, n_ex, n_nr = dedupe(df, text_col="text")
    n_dedup = len(df)
    t_dedup = time.time() - t0
    # preprocessing.run_pipeline -> apply_preprocessing(method='base'), then split on text_proc
    df["text_proc"] = df["text"].apply(preprocess_base)
    df = df[df["text_proc"].str.len() > MIN_TEXT_LENGTH].reset_index(drop=True)
    idx_tr, idx_vl, idx_te = official_split_indices(df)
    part = np.empty(len(df), dtype=object); part[idx_tr] = "train"; part[idx_vl] = "val"; part[idx_te] = "test"
    ref = pd.read_csv(UP / "freeze/split_indices_official.csv")
    same_len = len(ref) == len(df)
    agree = float((ref["partition"].to_numpy() == part).mean()) if same_len else None
    keep = ["text_proc", "label_enc", "category", "date_parsed"]
    with open(OUT / "corpus.pkl", "wb") as f:
        pickle.dump({"df": df[keep], "idx_tr": idx_tr, "idx_vl": idx_vl, "idx_te": idx_te, "class_names": class_names}, f, protocol=4)
    tok = df["text_proc"].str.split().str.len()
    rows = []
    for p, ix in (("train", idx_tr), ("val", idx_vl), ("test", idx_te)):
        for lab in (0, 1):
            s = tok.iloc[ix][df["label_enc"].iloc[ix].to_numpy() == lab]
            rows.append({"partition": p, "label": lab, "N": len(s), "tokens_mean": round(s.mean(), 2), "tokens_median": float(s.median()),
                         "tokens_p25": float(s.quantile(.25)), "tokens_p75": float(s.quantile(.75)), "tokens_max": int(s.max())})
    pd.DataFrame(rows).to_csv(OUT / "partition_distribution.csv", index=False)
    lens = pd.DataFrame({"partition": part, "label": df["label_enc"], "tokens": tok})
    lens.to_csv(OUT / "token_lengths.csv", index=False)
    tr_te_overlap = len(set(df["text_proc"].iloc[idx_tr]) & set(df["text_proc"].iloc[idx_te]))
    dump(OUT / "corpus_manifest.json", {
        "raw_rows": n_raw, "exact_duplicates": n_ex, "near_duplicates": n_nr, "after_dedup": n_dedup,
        "after_min_length": len(df), "class_names": class_names, "n_train": len(idx_tr), "n_val": len(idx_vl), "n_test": len(idx_te),
        "dates_parsed": int(df["date_parsed"].notna().sum()), "split_rows_match_upstream": same_len,
        "split_partition_agreement_with_upstream": agree, "train_test_identical_text_overlap": tr_te_overlap,
        "seconds_dedup": round(t_dedup, 1), "seconds_total": round(time.time() - t0, 1), "peak_rss_mib": peak_mib()})
    print("prepared", len(df), agree, flush=True)


def load_corpus():
    with open(locate("corpus.pkl"), "rb") as f:
        c = pickle.load(f)
    df = c["df"]; X = df["text_proc"].tolist(); y = df["label_enc"].to_numpy()
    return c, [X[i] for i in c["idx_tr"]], [X[i] for i in c["idx_te"]], y[c["idx_tr"]], y[c["idx_te"]]


def make_model(name):
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier
    from sklearn.svm import LinearSVC
    if name == "TFIDF+LogReg":
        return LogisticRegression(max_iter=1000, C=1.0, random_state=SEED)
    if name == "TFIDF+SVM":
        return CalibratedClassifierCV(LinearSVC(max_iter=2000, C=1.0), cv=3)
    return MLPClassifier(hidden_layer_sizes=(256, 128), max_iter=50, early_stopping=True, random_state=SEED)


def baseline(key):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics import accuracy_score, brier_score_loss, f1_score, precision_score, recall_score
    from sklearn.model_selection import StratifiedKFold
    name = BRANCH_MODEL[key]; t0 = time.time()
    c, Xtr_t, Xte_t, ytr, yte = load_corpus()
    # upstream features/vectorization.fit_tfidf defaults, fitted on train only
    tf = TfidfVectorizer(max_features=30000, ngram_range=(1, 2), sublinear_tf=True, stop_words=None).fit(Xtr_t)
    Xtr, Xte = tf.transform(Xtr_t), tf.transform(Xte_t)
    t_feat = time.time() - t0
    mdl = make_model(name); t1 = time.time(); mdl.fit(Xtr, ytr); t_fit = time.time() - t1
    yp = mdl.predict(Xte); P = mdl.predict_proba(Xte)
    f1m = lambda a, b: float(f1_score(a, b, average="macro", zero_division=0))
    t2 = time.time()
    f_lo, f_hi = bootstrap_ci(yte, yp, f1m); a_lo, a_hi = bootstrap_ci(yte, yp, accuracy_score)
    t_boot = time.time() - t2
    res = {"Model": name, "Accuracy": accuracy_score(yte, yp), "Precision": precision_score(yte, yp, average="macro", zero_division=0),
           "Recall": recall_score(yte, yp, average="macro", zero_division=0), "F1": f1m(yte, yp),
           "F1_95ci_lo": f_lo, "F1_95ci_hi": f_hi, "Acc_95ci_lo": a_lo, "Acc_95ci_hi": a_hi,
           "Brier": float(brier_score_loss(yte, P[:, 1])), "ECE": expected_calibration_error(P, yte),
           "n_iter": int(getattr(mdl, "n_iter_", [0])[0] if np.ndim(getattr(mdl, "n_iter_", 0)) else getattr(mdl, "n_iter_", 0)),
           "seconds_tfidf": round(t_feat, 1), "seconds_fit": round(t_fit, 1), "seconds_bootstrap": round(t_boot, 1)}
    cv_rows = []
    if key != "mlp" and os.environ.get("SKIP_CV") != "1":  # MLP 5-fold CV skipped: >40 min on 1 CPU
        skf = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=SEED)
        for k, (a, b) in enumerate(skf.split(np.zeros(len(ytr)), ytr), 1):
            tfk = TfidfVectorizer(max_features=30000, ngram_range=(1, 2), sublinear_tf=True).fit([Xtr_t[i] for i in a])
            m = make_model(name).fit(tfk.transform([Xtr_t[i] for i in a]), ytr[a])
            p = m.predict(tfk.transform([Xtr_t[i] for i in b]))
            cv_rows.append({"Model": name, "fold": k, "acc": accuracy_score(ytr[b], p), "f1_macro": f1m(ytr[b], p)})
    res["seconds_total"] = round(time.time() - t0, 1); res["peak_rss_mib"] = peak_mib()
    dump(OUT / f"baseline_{key}.json", {"result": res, "cv": cv_rows})
    np.save(OUT / f"pred_{key}.npy", np.c_[yp, P[:, 1]])
    print(name, round(res["F1"], 4), flush=True)


def probes():
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, f1_score
    from sklearn.preprocessing import StandardScaler
    t0 = time.time()
    c, X_tr_text, X_te_text, y_tr, y_te = load_corpus(); df = c["df"]

    def fit_eval(name, Xa, ya, Xb, yb, nf):  # upstream models/shortcut_probes._fit_eval
        clf = LogisticRegression(max_iter=2000, random_state=SEED).fit(Xa, ya); yp = clf.predict(Xb)
        return {"probe": name, "n_features": int(nf), "Accuracy": float(accuracy_score(yb, yp)), "F1": float(f1_score(yb, yp, average="macro"))}
    rows = []
    len_tr = np.array([[len(t.split())] for t in X_tr_text], dtype=float)
    len_te = np.array([[len(t.split())] for t in X_te_text], dtype=float)
    sc = StandardScaler().fit(len_tr)
    rows.append(fit_eval("token_count", sc.transform(len_tr), y_tr, sc.transform(len_te), y_te, 1))
    tr0 = [t for t, y in zip(X_tr_text, y_tr) if y == 0]; tr1 = [t for t, y in zip(X_tr_text, y_tr) if y == 1]
    ca, _ = build_ngram_counts(tr0, n=1); cb, _ = build_ngram_counts(tr1, n=1)
    lo = log_odds_dirichlet(Counter(ca), Counter(cb))
    terms = []
    for k in TOP_KS:
        vocab = pd.concat([lo.head(k), lo.tail(k)])["term"].tolist()
        cv = CountVectorizer(vocabulary=vocab, binary=True)
        rows.append(fit_eval(f"top{k}_logodds", cv.transform(X_tr_text), y_tr, cv.transform(X_te_text), y_te, 2 * k))
    for i, r in enumerate(pd.concat([lo.head(20), lo.tail(20)]).itertuples()):
        terms.append({"rank": i, "term": r.term, "class": "real (0)" if r.z > 0 else "fake (1)", "count_real": int(r.count_a), "count_fake": int(r.count_b), "z": float(r.z)})
    idx_tr, idx_te = c["idx_tr"], c["idx_te"]
    top_cats = df["category"].iloc[idx_tr].fillna("outros").value_counts().head(10).index
    cat = df["category"].fillna("outros").where(df["category"].fillna("outros").isin(top_cats), "outros")
    meta = pd.get_dummies(cat, prefix="cat")
    year = df["date_parsed"].dt.year
    meta["year"] = year.fillna(0).astype(float); meta["year_missing"] = year.isna().astype(float)
    M = meta.to_numpy(dtype=float); sc2 = StandardScaler().fit(M[idx_tr])
    yy = df["label_enc"].to_numpy()
    rows.append(fit_eval("metadata_category_year", sc2.transform(M[idx_tr]), yy[idx_tr], sc2.transform(M[idx_te]), yy[idx_te], M.shape[1]))
    pd.DataFrame(rows).to_csv(OUT / "shortcut_probes.csv", index=False)
    pd.DataFrame(terms).to_csv(OUT / "top_logodds_terms.csv", index=False)
    d = df.iloc[idx_te].dropna(subset=["date_parsed"]).copy(); d["ano"] = d["date_parsed"].dt.year.astype(int)
    tab = d.groupby(["ano", "label_enc"]).size().unstack(fill_value=0).rename(columns={0: "N_verdadeira", 1: "N_fake"}).reset_index()
    tab["N"] = tab["N_verdadeira"] + tab["N_fake"]; tab.to_csv(OUT / "test_support_by_year.csv", index=False)
    cy = pd.crosstab(cat.iloc[idx_te], yy[idx_te]).rename(columns={0: "N_real", 1: "N_fake"}).reset_index().rename(columns={"category": "category"})
    cy.to_csv(OUT / "test_support_by_category.csv", index=False)
    dump(OUT / "probes_meta.json", {"meta_features": list(meta.columns), "seconds_total": round(time.time() - t0, 1), "peak_rss_mib": peak_mib()})
    print(pd.DataFrame(rows).to_string(index=False), flush=True)


def aggregate():
    man = json.loads(locate("corpus_manifest.json").read_text())
    base = {k: json.loads(locate(f"baseline_{k}.json").read_text()) for k in BRANCH_MODEL}
    pr = pd.read_csv(locate("shortcut_probes.csv"))
    ref_p = pd.read_csv(UP / "freeze/23_shortcut_probes.csv")
    ref_ci = pd.read_csv(UP / "freeze/13_bootstrap_ci.csv").set_index("Model")
    ref_cal = pd.read_csv(UP / "freeze/13_calibration.csv").set_index("Model")
    final = pd.DataFrame([b["result"] for b in base.values()])
    final.to_csv(OUT / "final_results_cpu.csv", index=False)
    pd.DataFrame([r for b in base.values() for r in b["cv"]]).to_csv(OUT / "cross_validation_cpu.csv", index=False)
    final[["Model", "F1", "F1_95ci_lo", "F1_95ci_hi", "Accuracy", "Acc_95ci_lo", "Acc_95ci_hi"]].to_csv(OUT / "bootstrap_ci_cpu.csv", index=False)
    comp = []
    for r in final.itertuples():
        comp.append({"item": r.Model, "metric": "F1", "this_run": r.F1, "reference": REF_BASE[r.Model][1], "abs_diff": abs(r.F1 - REF_BASE[r.Model][1]),
                     "ref_ci_lo": ref_ci.loc[r.Model, "F1_95ci_lo"], "ref_ci_hi": ref_ci.loc[r.Model, "F1_95ci_hi"],
                     "ref_ECE": ref_cal.loc[r.Model, "ECE"], "this_ECE": r.ECE, "ref_Brier": ref_cal.loc[r.Model, "Brier"], "this_Brier": r.Brier})
    for (r, q) in zip(pr.itertuples(), ref_p.itertuples()):
        comp.append({"item": r.probe, "metric": "F1", "this_run": r.F1, "reference": q.F1, "abs_diff": abs(r.F1 - q.F1)})
    comp = pd.DataFrame(comp); comp.to_csv(OUT / "reference_comparison.csv", index=False)
    f = dict(zip(final.Model, final.F1)); p = dict(zip(pr.probe, pr.F1))
    pd_ = pd.read_csv(locate("partition_distribution.csv"))
    te = pd_[pd_.partition == "test"]; bal = float(te[te.label == 1].N.sum() / te.N.sum())
    with open(locate("corpus.pkl"), "rb") as fh:
        cc = pickle.load(fh)
    idx_overlap = len(set(cc["idx_tr"]) & set(cc["idx_te"]))
    crit = {
        "C1_dedup_split": {"n_test": man["n_test"], "n_test_ref": 10471, "fake_share_test": bal, "train_test_row_overlap": idx_overlap,
                           "train_test_identical_preprocessed_text_pairs": man["train_test_identical_text_overlap"],
                           "partition_agreement_with_upstream": man["split_partition_agreement_with_upstream"],
                           "pass": idx_overlap == 0 and man["n_test"] == 10471 and abs(bal - 0.5) <= 0.01},
        "C2_baselines_within_0.015": {k: {"F1": f[k], "ref": REF_BASE[k][1], "pass": abs(f[k] - REF_BASE[k][1]) <= 0.015} for k in REF_BASE},
        "C3_shortcuts": {"monotone": bool(p["token_count"] < p["top6_logodds"] < p["top20_logodds"] < p["top50_logodds"]),
                         "token_count_ge_0.68": p["token_count"] >= 0.68, "top50_ge_0.84": p["top50_logodds"] >= 0.84,
                         "metadata_ge_0.94": p["metadata_category_year"] >= 0.94, "metadata_gt_logreg": p["metadata_category_year"] > f["TFIDF+LogReg"]},
    }
    crit["C2_baselines_within_0.015"]["pass"] = all(v["pass"] for v in crit["C2_baselines_within_0.015"].values())
    crit["C3_shortcuts"]["pass"] = all(v for k, v in crit["C3_shortcuts"].items() if k != "pass")
    crit["C4_determinism"] = "evaluated outside the workflow (local re-run, SHA-256 of result files)"
    crit["C5_scaling"] = "2-slot profile not measured (1-slot reference run only)"
    dump(OUT / "validation_report.json", {"corpus": man, "criteria": crit, "probes": pr.to_dict("records"), "baselines": final.to_dict("records")})
    print(json.dumps({k: v.get("pass") if isinstance(v, dict) else v for k, v in crit.items()}), flush=True)


def render():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rep = json.loads(locate("validation_report.json").read_text())
    comp = pd.read_csv(locate("reference_comparison.csv")); fin = pd.read_csv(locate("final_results_cpu.csv"))
    labels = {"token_count": "Token count (1)", "top6_logodds": "Top-6 log-odds (12)", "top20_logodds": "Top-20 log-odds (40)",
              "top50_logodds": "Top-50 log-odds (100)", "metadata_category_year": "Category + year only (12)"}
    names = list(labels) + list(REF_BASE)
    f1 = [comp.set_index("item").loc[n, "this_run"] for n in names]; ref = [comp.set_index("item").loc[n, "reference"] for n in names]
    ci = fin.set_index("Model")
    fig, ax = plt.subplots(figsize=(9, 5))
    col = ["#e8a33d"] * 4 + ["#c0392b"] + ["#2e86c1"] * 3
    y = np.arange(len(names))
    ax.barh(y, f1, color=col)
    for i, n in enumerate(names):
        if n in ci.index:
            ax.errorbar(f1[i], i, xerr=[[f1[i] - ci.loc[n, "F1_95ci_lo"]], [ci.loc[n, "F1_95ci_hi"] - f1[i]]], color="k", capsize=3)
        ax.text(f1[i] + .004, i, f"{f1[i]:.4f}", va="center", fontsize=8)
    ax.scatter(ref, y, marker="|", s=300, color="k", label="paper (frozen) value", zorder=5)
    ax.set_yticks(y, [labels.get(n, n + " (30k TF-IDF)") for n in names]); ax.set_xlim(0.6, 1.0); ax.invert_yaxis()
    ax.set_xlabel("Macro F1 on held-out test set (N=%d)" % rep["corpus"]["n_test"]); ax.legend(loc="lower right", fontsize=8)
    ax.set_title("FakeRecogna 2.0: a 12-feature metadata probe beats full-text TF-IDF models", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "fig1_baselines_vs_shortcuts_f1.png", dpi=130); plt.close(fig)
    tl = pd.read_csv(locate("token_lengths.csv")); tl = tl[tl.partition == "train"]
    fig, ax = plt.subplots(figsize=(8, 4.5)); bins = np.arange(0, 260, 5)
    for lab, c, n in ((0, "#2e86c1", "real (PTT5-summarised)"), (1, "#c0392b", "fake (original)")):
        ax.hist(tl[tl.label == lab].tokens.clip(upper=255), bins=bins, alpha=.6, color=c, label=f"{n}, median {tl[tl.label == lab].tokens.median():.0f}")
    ax.set_xlabel("tokens after preprocessing (clipped at 255)"); ax.set_ylabel("training articles"); ax.legend()
    ax.set_title("Length shortcut: real news is capped by abstractive summarisation", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "fig2_token_length_distribution.png", dpi=130); plt.close(fig)
    sy = pd.read_csv(locate("test_support_by_year.csv"))
    fig, ax = plt.subplots(figsize=(8, 3.2))
    mat = sy[["N_verdadeira", "N_fake"]].to_numpy().T
    im = ax.imshow(np.log10(mat + 1), cmap="viridis", aspect="auto")
    for (i, j), v in np.ndenumerate(mat):
        ax.text(j, i, int(v), ha="center", va="center", color="w" if v < 300 else "k", fontsize=8)
    ax.set_xticks(range(len(sy)), sy.ano); ax.set_yticks([0, 1], ["real", "fake"])
    ax.set_title("Test-set support by class and publication year (dated articles only)", fontsize=10)
    fig.colorbar(im, ax=ax, label="log10(N+1)"); fig.tight_layout(); fig.savefig(OUT / "fig3_class_support_by_year.png", dpi=130); plt.close(fig)
    tt = pd.read_csv(locate("top_logodds_terms.csv"))
    fig, ax = plt.subplots(figsize=(7, 8))
    ax.barh(range(len(tt)), tt.z, color=np.where(tt.z > 0, "#2e86c1", "#c0392b"))
    ax.set_yticks(range(len(tt)), tt.term, fontsize=7); ax.invert_yaxis(); ax.axvline(0, color="k", lw=.8)
    ax.set_xlabel("log-odds z-score (Dirichlet prior, train only); >0 real, <0 fake")
    ax.set_title("Top-20 discriminative unigrams per class", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "fig4_top_logodds_terms.png", dpi=130); plt.close(fig)
    names_b = ["validation_report.json", "corpus_manifest.json", "partition_distribution.csv", "final_results_cpu.csv", "cross_validation_cpu.csv",
               "bootstrap_ci_cpu.csv", "shortcut_probes.csv", "top_logodds_terms.csv", "test_support_by_year.csv", "test_support_by_category.csv",
               "reference_comparison.csv", "probes_meta.json"] + [f"baseline_{k}.json" for k in BRANCH_MODEL]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as t:
        for n in names_b:
            t.add(locate(n), arcname=n)
        for p in sorted(OUT.glob("*.png")):
            t.add(p, arcname=p.name)
    print("rendered", flush=True)


if __name__ == "__main__":
    a = sys.argv[1]
    {"prepare": prepare, "branch-probes": probes, "aggregate": aggregate, "render": render}.get(a, lambda: baseline(a.removeprefix("branch-")))()
