"""Offline Persian NLP preprocessing and morphology benchmark with Shekar
(AkoFlow Community Explorer #1422; Amirivojdan, JOSS 2025, doi:10.21105/joss.09128;
shekar 1.8.0, MIT).

The corpus is SYNTHETIC: N = 2,000 sentences built deterministically (seed = 42) from
hand-written canonical Persian templates. Noisy variants are produced by known corruptions
(Arabic ya/kaf, Latin/Arabic-Indic digits, diacritics, missing ZWNJ, repeated letters, kashida),
so the clean template is the gold reference. Only rule-based, offline Shekar components are used.
"""
import csv, hashlib, json, resource, sys, tarfile, time, tracemalloc
from pathlib import Path
import numpy as np

SEED = 42
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
ZW = "\u200c"
FA_DIG = "۰۱۲۳۴۵۶۷۸۹"; AR_DIG = "٠١٢٣٤٥٦٧٨٩"
SUBJ = ["دانشجویان", "معلم ما", "کودکان", "پژوهشگران", "دوستان من", "مادرم", "کارمندان", "نویسنده"]
OBJ = ["کتاب" + ZW + "ها", "نامه" + ZW + "ها", "سیب" + ZW + "های قرمز", "درس" + ZW + "های جدید",
       "گل" + ZW + "ها", "خانه" + ZW + "های کوچک", "مقاله" + ZW + "های علمی", "داستان" + ZW + "های کوتاه"]
VERB = ["می" + ZW + "خوانند", "می" + ZW + "نویسند", "خریدند", "می" + ZW + "بینند",
        "آوردند", "می" + ZW + "توانند ببینند", "فرستادند", "نگه می" + ZW + "دارند"]
PLACE = ["در کتابخانه", "در مدرسه", "در خانه", "در کلاس", "در شهر تهران", "در دانشگاه"]
END = [".", "؟", "!"]
CATS = ["arabic_ya_kaf", "digits", "diacritics", "kashida", "repeated_letters"]  # 160 each = 800
# morphology gold: (form, kind, past_stem, present_stem or None, noun_lemma or None)
VERBS = [("رفت", "رو"), ("گفت", "گوی"), ("خورد", "خور"), ("دید", "بین"), ("نوشت", "نویس"), ("خواند", "خوان"),
         ("کرد", "کن"), ("داشت", "دار"), ("شنید", "شنو"), ("دانست", "دان"), ("خرید", "خر"), ("ساخت", "ساز"),
         ("برداشت", "بردار"), ("فرستاد", "فرست"), ("نشست", "نشین"), ("آورد", "آور")]
NOUNS = ["کتاب", "نامه", "درخت", "گل", "خانه", "دانشجو", "مقاله", "شهر", "دوست", "کودک", "پرنده", "دانشگاه"]
PERS = ["م", "ی", "", "یم", "ید", "ند"]


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_s(s): return hashlib.sha256(s.encode()).hexdigest()
def dump(name, obj): (OUT / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=float))
def load(name): return json.loads((OUT / name).read_text())
def peak_mib(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
def rows(): return [json.loads(l) for l in (OUT / "corpus.jsonl").read_text().splitlines()]


def clean_sentence(rng):
    yr = "".join(FA_DIG[int(c)] for c in str(int(rng.integers(1390, 1404))))
    n = "".join(FA_DIG[int(c)] for c in str(int(rng.integers(2, 60))))
    s = f"{SUBJ[rng.integers(len(SUBJ))]} در سال {yr} {n} {OBJ[rng.integers(len(OBJ))]} را {PLACE[rng.integers(len(PLACE))]} {VERB[rng.integers(len(VERB))]}"
    return s + END[rng.integers(len(END))]


def corrupt(s, cat, rng):
    if cat == "arabic_ya_kaf": return s.replace("ی", "ي").replace("ک", "ك")
    if cat == "digits":
        tab = AR_DIG if rng.random() < .5 else "0123456789"
        return "".join(tab[FA_DIG.index(c)] if c in FA_DIG else c for c in s)
    if cat == "diacritics":
        w = s.split(" "); i = int(rng.integers(len(w)))
        w[i] = "".join(c + ("\u064e" if j % 2 == 0 else "\u0650") if c.isalpha() else c for j, c in enumerate(w[i]))
        return " ".join(w)
    if cat == "kashida":
        w = s.split(" "); i = int(rng.integers(len(w)))
        if len(w[i]) > 2: w[i] = w[i][0] + "\u0640\u0640\u0640" + w[i][1:]
        return " ".join(w)
    if cat == "repeated_letters":
        w = s.split(" "); i = int(rng.integers(len(w)))
        w[i] = w[i] + w[i][-1] * 4 if w[i][-1].isalpha() else w[i]
        return " ".join(w)
    if cat == "zwnj_as_space": return s.replace(ZW, " ")
    if cat == "zwnj_missing": return s.replace(ZW, "")
    raise ValueError(cat)


def morph_items():
    items = []
    for past, pres in VERBS:
        for p in PERS:
            items.append({"form": past + p, "kind": "verb_past", "past": past, "present": pres})
            pre, stem = ("بر", pres[2:]) if pres.startswith("بر") else ("", pres)  # preverb before mi-: bar-mi-dar-am
            items.append({"form": pre + "می" + ZW + stem + (p if p else "د"), "kind": "verb_present_prefixed", "past": past, "present": pres})
        if past.startswith("آ"): neg = "نیا" + past[1:]  # na- + a- -> nay-a-: nayavardam
        elif past.startswith("بر"): neg = "برن" + past[2:]  # preverb first: bar-na-dashtam
        else: neg = "ن" + past
        items.append({"form": neg + "م", "kind": "verb_negative", "past": past, "present": pres})
    for n in NOUNS:
        for suf in [ZW + "ها", ZW + "های", ZW + "هایم"]:
            items.append({"form": n + suf, "kind": "noun_plural", "lemma": n})
    return items


# ------------------------------------------------------------------ activities
def act_prepare():
    rng = np.random.default_rng(SEED)
    out = []
    for i in range(800):  # noisy orthographic, gold = clean template
        c = clean_sentence(rng); cat = CATS[i // 160]
        out.append({"id": len(out), "subset": "noisy_orthographic", "category": cat, "text": corrupt(c, cat, rng), "gold": c})
    for i in range(400):  # colloquial / compound spacing (ZWNJ)
        c = clean_sentence(rng); cat = "zwnj_as_space" if i < 200 else "zwnj_missing"
        out.append({"id": len(out), "subset": "compound_zwnj", "category": cat, "text": corrupt(c, cat, rng), "gold": c})
    m = morph_items()
    for i in range(400):  # morphology, sampled from the curated gold set
        it = m[int(rng.integers(len(m)))]
        out.append({"id": len(out), "subset": "morphology", "category": it["kind"], "text": it["form"], "gold": it})
    for i in range(400):  # clean APLL-style negative controls (several sentences each)
        k = int(rng.integers(1, 4)); s = " ".join(clean_sentence(rng) for _ in range(k))
        out.append({"id": len(out), "subset": "clean_control", "category": "clean", "text": s, "gold": s, "n_sentences": k})
    (OUT / "corpus.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n")
    dump("morph_gold.json", m)
    with open(OUT / "corpus_counts.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["subset", "category", "n"])
        from collections import Counter
        for (s, c), n in sorted(Counter((r["subset"], r["category"]) for r in out).items()): w.writerow([s, c, n])
    dump("corpus_meta.json", {"n": len(out), "seed": SEED, "synthetic": True, "unique_morph_gold": len(m),
                              "sha256": {f: sha(OUT / f) for f in ["corpus.jsonl", "morph_gold.json"]}})


def composed():
    from shekar.preprocessing import (AlphabetNormalizer, ArabicUnicodeNormalizer, DigitNormalizer, PunctuationNormalizer,
                                      DiacriticRemover, RepeatedLetterNormalizer, SpacingNormalizer, YaNormalizer)
    return (AlphabetNormalizer() | ArabicUnicodeNormalizer() | DigitNormalizer() | PunctuationNormalizer()
            | DiacriticRemover() | RepeatedLetterNormalizer() | SpacingNormalizer() | YaNormalizer())


def act_normalization():
    from shekar import Normalizer
    N, P = Normalizer(), composed()
    R = rows(); text = [r for r in R if r["subset"] != "morphology"]
    eq = [N(r["text"]) == P(r["text"]) for r in text]
    by = {}
    for r in text:
        n1 = N(r["text"]); b = by.setdefault((r["subset"], r["category"]), {"n": 0, "exact_gold": 0, "noise_removed": 0, "idempotent": 0})
        b["n"] += 1; b["exact_gold"] += n1 == r["gold"]; b["idempotent"] += N(n1) == n1
        b["noise_removed"] += N(r["gold"]) == n1  # output equals normalized clean template
    ctrl = [r for r in text if r["subset"] == "clean_control"]
    noisy = [r for r in text if r["subset"] in ("noisy_orthographic", "compound_zwnj")]
    examples = [{"category": r["category"], "input": r["text"], "output": N(r["text"]), "gold": r["gold"]}
                for r in noisy if N(r["text"]) != r["gold"]][:12]
    with open(OUT / "normalization_by_category.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["subset", "category", "n", "exact_gold_rate", "matches_normalized_clean_rate", "idempotency_rate"])
        for (s, c), b in sorted(by.items()):
            w.writerow([s, c, b["n"], round(b["exact_gold"] / b["n"], 4), round(b["noise_removed"] / b["n"], 4), round(b["idempotent"] / b["n"], 4)])
    dump("normalization_metrics.json", {
        "pipeline_repr": repr(N), "composed_repr": repr(P), "n_texts": len(text),
        "pipeline_equivalence": float(np.mean(eq)),
        "idempotency_rate_controls": float(np.mean([N(N(r["text"])) == N(r["text"]) for r in ctrl])),
        "fixed_point_rate_controls": float(np.mean([N(r["text"]) == r["text"] for r in ctrl])),
        "gold_exact_rate_noisy_orthographic": float(np.mean([N(r["text"]) == r["gold"] for r in noisy if r["subset"] == "noisy_orthographic"])),
        "gold_exact_rate_compound_zwnj": float(np.mean([N(r["text"]) == r["gold"] for r in noisy if r["subset"] == "compound_zwnj"])),
        "by_category": {f"{s}/{c}": b for (s, c), b in sorted(by.items())},
        "failure_examples": examples, "peak_rss_mib": peak_mib()})


def act_tokenization():
    from shekar import Normalizer, SentenceTokenizer, WordTokenizer
    from shekar.preprocessing import EmojiRemover, PunctuationRemover
    N, ST, WT = Normalizer(), SentenceTokenizer(), WordTokenizer()
    abl = EmojiRemover() | PunctuationRemover()
    R = rows(); ctrl = [r for r in R if r["subset"] == "clean_control"]
    sb = [len(list(ST(r["text"]))) == r["n_sentences"] for r in ctrl]
    gold_cmp, kept, kept_norm, ntok, ntok_abl = 0, 0, 0, [], []
    for r in R:
        if r["subset"] == "morphology": continue
        comp = [w for w in r["gold"].replace("؟", " ").replace(".", " ").replace("!", " ").split() if ZW in w]
        toks = set(WT(r["gold"])); toks_n = set(WT(N(r["text"])))
        gold_cmp += len(comp); kept += sum(w in toks for w in comp); kept_norm += sum(w in toks_n for w in comp)
        ntok.append(len(list(WT(r["gold"])))); ntok_abl.append(len(list(WT(abl(r["gold"])))))
    with open(OUT / "tokenization_by_subset.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["subset", "n", "mean_tokens", "mean_tokens_after_emoji_punct_removal"])
        for s in ["noisy_orthographic", "compound_zwnj", "clean_control"]:
            idx = [i for i, r in enumerate([r for r in R if r["subset"] != "morphology"]) if r["subset"] == s]
            w.writerow([s, len(idx), round(float(np.mean([ntok[i] for i in idx])), 3), round(float(np.mean([ntok_abl[i] for i in idx])), 3)])
    dump("tokenization_metrics.json", {
        "sentence_boundary_accuracy": float(np.mean(sb)), "n_control_docs": len(ctrl),
        "gold_zwnj_compounds": gold_cmp, "zwnj_preservation_on_gold": kept / gold_cmp,
        "zwnj_preservation_after_normalizing_noisy": kept_norm / gold_cmp,
        "mean_tokens": float(np.mean(ntok)), "mean_tokens_after_ablation": float(np.mean(ntok_abl)), "peak_rss_mib": peak_mib()})


def act_morphology():
    from shekar import Stemmer, Lemmatizer
    S, L = Stemmer(), Lemmatizer()
    R = [r for r in rows() if r["subset"] == "morphology"]
    per, out = {}, []
    for r in R:
        g, f = r["gold"], r["text"]; s, l = S(f), L(f)
        if g["kind"].startswith("verb"):
            ok_s = s in (g["past"], g["present"]); ok_l = l.split("/")[0] == g["past"]
        else:
            ok_s = s == g["lemma"]; ok_l = l == g["lemma"]
        out.append([f, g["kind"], s, l, int(ok_s), int(ok_l)])
        d = per.setdefault(g["kind"], [0, 0, 0]); d[0] += 1; d[1] += ok_s; d[2] += ok_l
    with open(OUT / "morphology_predictions.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["form", "kind", "stemmer", "lemmatizer", "stemmer_correct", "lemmatizer_correct"]); w.writerows(out)
    verbs = [o for o in out if o[1].startswith("verb")]
    uniq = {o[0]: o for o in out}
    dump("morphology_metrics.json", {
        "n": len(out), "n_unique_forms": len(uniq),
        "stemmer_acc": float(np.mean([o[4] for o in out])), "lemmatizer_acc": float(np.mean([o[5] for o in out])),
        "stemmer_verb_acc": float(np.mean([o[4] for o in verbs])), "lemmatizer_verb_acc": float(np.mean([o[5] for o in verbs])),
        "lemmatizer_acc_unique": float(np.mean([o[5] for o in uniq.values()])),
        "stem_lemma_divergence": float(np.mean([o[2] != o[3] for o in out])),
        "vocab_compression_stemmer": len({o[2] for o in uniq.values()}) / len(uniq),
        "vocab_compression_lemmatizer": len({o[3] for o in uniq.values()}) / len(uniq),
        "by_kind": {k: {"n": v[0], "stemmer_acc": v[1] / v[0], "lemmatizer_acc": v[2] / v[0]} for k, v in sorted(per.items())},
        "peak_rss_mib": peak_mib()})


def act_determinism():
    from shekar import Normalizer, WordTokenizer, Lemmatizer
    texts = [r["text"] for r in rows() if r["subset"] != "morphology"]
    passes, stages = [], {}
    for rep in (1, 2):
        N, WT, L = Normalizer(), WordTokenizer(), Lemmatizer()
        tracemalloc.start(); t = time.perf_counter(); norm = [N(x) for x in texts]; tn = time.perf_counter() - t
        t = time.perf_counter(); toks = [list(WT(x)) for x in norm]; tt = time.perf_counter() - t
        t = time.perf_counter(); lem = [[L(w) for w in ws] for ws in toks]; tl = time.perf_counter() - t
        peak = tracemalloc.get_traced_memory()[1] / 2**20; tracemalloc.stop()
        ser = json.dumps([norm, lem], ensure_ascii=False)
        passes.append({"pass": rep, "sha256": sha_s(ser), "outputs": [norm, lem]})
        ntok = sum(len(x) for x in toks)
        stages[rep] = {"normalize_s": tn, "tokenize_s": tt, "lemmatize_s": tl, "n_texts": len(texts), "n_tokens": ntok,
                       "normalize_texts_per_s": len(texts) / tn, "tokenize_texts_per_s": len(texts) / tt,
                       "lemmatize_tokens_per_s": ntok / tl, "tracemalloc_peak_mib": peak}
    a, b = passes
    agree = float(np.mean([x == y for x, y in zip(a["outputs"][0] + a["outputs"][1], b["outputs"][0] + b["outputs"][1])]))
    with open(OUT / "throughput_by_stage.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["pass", "stage", "seconds", "items", "items_per_second"])
        for rep, s in stages.items():
            w.writerow([rep, "normalize", round(s["normalize_s"], 4), s["n_texts"], round(s["normalize_texts_per_s"], 1)])
            w.writerow([rep, "word_tokenize", round(s["tokenize_s"], 4), s["n_texts"], round(s["tokenize_texts_per_s"], 1)])
            w.writerow([rep, "lemmatize", round(s["lemmatize_s"], 4), s["n_tokens"], round(s["lemmatize_tokens_per_s"], 1)])
    dump("determinism_metrics.json", {"agreement": agree, "sha256_pass1": a["sha256"], "sha256_pass2": b["sha256"],
                                      "hash_equal": a["sha256"] == b["sha256"], "stages": stages, "peak_rss_mib": peak_mib()})


def act_aggregate():
    n, t, m, d = (load(f"{k}_metrics.json") for k in ("normalization", "tokenization", "morphology", "determinism"))
    c = []
    def add(i, desc, ok, obs): c.append({"id": i, "criterion": desc, "passed": None if ok is None else bool(ok), "observed": obs})
    add("C1", "Normalizer() vs composed 8-operator pipeline equivalence >= 0.99", n["pipeline_equivalence"] >= .99, n["pipeline_equivalence"])
    add("C2", "Idempotency on clean controls == 1.0", n["idempotency_rate_controls"] == 1.0, n["idempotency_rate_controls"])
    add("C3", "Gold exact normalization on noisy orthographic subset >= 0.95", n["gold_exact_rate_noisy_orthographic"] >= .95, n["gold_exact_rate_noisy_orthographic"])
    add("C4", "WordTokenizer keeps gold ZWNJ compounds intact >= 0.98", t["zwnj_preservation_on_gold"] >= .98, t["zwnj_preservation_on_gold"])
    add("C5", "Lemmatizer exact match on morphology gold >= 0.95", m["lemmatizer_acc"] >= .95, m["lemmatizer_acc"])
    add("C6", "Lemmatizer verb accuracy > Stemmer verb accuracy", m["lemmatizer_verb_acc"] > m["stemmer_verb_acc"],
        {"lemmatizer": m["lemmatizer_verb_acc"], "stemmer": m["stemmer_verb_acc"]})
    add("C7", "Determinism: agreement == 1.0 and equal SHA-256", d["agreement"] == 1.0 and d["hash_equal"], {"agreement": d["agreement"], "hash_equal": d["hash_equal"]})
    add("C8", "2-slot speedup >= 1.25x", None, "not measured (1-slot reference run only)")
    need = ["corpus.jsonl", "normalization_by_category.csv", "tokenization_by_subset.csv", "morphology_predictions.csv", "throughput_by_stage.csv"]
    add("C9", "Artifacts exist and are non-empty", all((OUT / f).exists() and (OUT / f).stat().st_size > 0 for f in need), need)
    with open(OUT / "summary_metrics.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["metric", "value"])
        for k, v in [("pipeline_equivalence", n["pipeline_equivalence"]), ("idempotency_rate_controls", n["idempotency_rate_controls"]),
                     ("fixed_point_rate_controls", n["fixed_point_rate_controls"]),
                     ("gold_exact_rate_noisy_orthographic", n["gold_exact_rate_noisy_orthographic"]),
                     ("gold_exact_rate_compound_zwnj", n["gold_exact_rate_compound_zwnj"]),
                     ("sentence_boundary_accuracy", t["sentence_boundary_accuracy"]), ("zwnj_preservation_on_gold", t["zwnj_preservation_on_gold"]),
                     ("zwnj_preservation_after_normalizing_noisy", t["zwnj_preservation_after_normalizing_noisy"]),
                     ("stemmer_acc", m["stemmer_acc"]), ("lemmatizer_acc", m["lemmatizer_acc"]),
                     ("stemmer_verb_acc", m["stemmer_verb_acc"]), ("lemmatizer_verb_acc", m["lemmatizer_verb_acc"]),
                     ("determinism_agreement", d["agreement"]),
                     ("normalize_texts_per_s_pass1", d["stages"]["1"]["normalize_texts_per_s"]),
                     ("lemmatize_tokens_per_s_pass1", d["stages"]["1"]["lemmatize_tokens_per_s"])]:
            w.writerow([k, round(v, 6)])
    dump("validation_report.json", {"criteria": c, "synthetic_data": True,
                                    "sha256": {f: sha(OUT / f) for f in need}})
    lines = ["# Validation report (#1422, synthetic corpus)", ""] + [f"- {x['id']} {'PASS' if x['passed'] else ('N/A' if x['passed'] is None else 'FAIL')}: {x['criterion']} (observed {x['observed']})" for x in c]
    (OUT / "validation_report.md").write_text("\n".join(lines) + "\n")


def act_gallery():
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    n, m, d, t = (load(f"{k}_metrics.json") for k in ("normalization", "morphology", "determinism", "tokenization"))
    bc = list(csv.DictReader(open(OUT / "normalization_by_category.csv")))
    fig, ax = plt.subplots(figsize=(9, 4.2)); x = np.arange(len(bc)); wd = .27
    for j, (k, lab, col) in enumerate([("exact_gold_rate", "exact match to clean gold", "#4477aa"),
                                       ("matches_normalized_clean_rate", "same as normalized clean text", "#ccbb44"),
                                       ("idempotency_rate", "idempotent N(N(x)) = N(x)", "#228833")]):
        ax.bar(x + (j - 1) * wd, [float(r[k]) for r in bc], wd, label=lab, color=col)
    ax.set_xticks(x); ax.set_xticklabels([r["category"].replace("_", "\n") for r in bc], fontsize=8)
    ax.axhline(.95, ls="--", c="grey", lw=.8); ax.set_ylim(0, 1.08); ax.set_ylabel("rate")
    ax.set_title("Shekar Normalizer by Persian noise category (synthetic corpus, N = 1,600 texts)"); ax.legend(fontsize=8, loc="lower left")
    fig.tight_layout(); fig.savefig(OUT / "fig1_normalization_by_noise.png", dpi=150); plt.close(fig)
    kinds = sorted(m["by_kind"]); fig, ax = plt.subplots(figsize=(8, 4)); x = np.arange(len(kinds))
    ax.bar(x - .2, [m["by_kind"][k]["stemmer_acc"] for k in kinds], .4, label="Stemmer", color="#ee6677")
    ax.bar(x + .2, [m["by_kind"][k]["lemmatizer_acc"] for k in kinds], .4, label="Lemmatizer", color="#4477aa")
    ax.set_xticks(x); ax.set_xticklabels([k.replace("_", "\n") for k in kinds], fontsize=8); ax.set_ylim(0, 1.08)
    ax.set_ylabel("accuracy (verbs: correct stem / past stem)"); ax.legend(); ax.set_title("Stemmer vs Lemmatizer on 400 synthetic Persian forms")
    fig.tight_layout(); fig.savefig(OUT / "fig2_stemmer_vs_lemmatizer.png", dpi=150); plt.close(fig)
    s = d["stages"]["1"]; fig, ax = plt.subplots(figsize=(6, 3.4))
    ax.bar(["normalize", "word tokenize", "lemmatize"], [s["normalize_s"], s["tokenize_s"], s["lemmatize_s"]], color=["#4477aa", "#ee6677", "#228833"])
    ax.set_ylabel("seconds (1 CPU, pass 1)"); ax.set_title(f"Stage time for {s['n_texts']} texts / {s['n_tokens']} tokens")
    fig.tight_layout(); fig.savefig(OUT / "fig3_stage_throughput.png", dpi=150); plt.close(fig)
    figs = sorted(x.name for x in OUT.glob("*.png"))
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tf:
        for f in sorted(OUT.iterdir()):
            if f.name != "results-bundle.tar.gz": tf.add(f, arcname="results/" + f.name)
    dump("gallery_meta.json", {"figures": figs, "bundle_sha256": sha(OUT / "results-bundle.tar.gz"), "peak_rss_mib": peak_mib()})


ACTS = {"prepare-persian-corpus": act_prepare, "normalization-equivalence": act_normalization,
        "tokenization-segmentation": act_tokenization, "stemming-vs-lemmatization": act_morphology,
        "determinism-throughput": act_determinism, "aggregate-and-validate": act_aggregate, "render-gallery": act_gallery}

if __name__ == "__main__":
    name = sys.argv[1]; t0 = time.time(); ACTS[name]()
    print(json.dumps({"activity": name, "seconds": round(time.time() - t0, 3), "peak_rss_mib": peak_mib()}))
