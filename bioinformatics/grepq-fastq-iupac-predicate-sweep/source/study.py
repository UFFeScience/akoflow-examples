"""grepq FASTQ filtering study. All reads are deterministic synthetic data (seed 202508048)."""
import csv
import hashlib
import json
import os
import random
import subprocess
import sys
import tarfile
import time
from pathlib import Path

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 202508048
N = 20000
LENGTHS = (60, 100, 140, 180)  # never equal to the swept thresholds 80/120/160
QUALS = (10, 20, 30, 40)  # constant Phred+33 per read, never equal to 15/25/35
QGRID = (15, 25, 35)
LGRID = (80, 120, 160)
MOTIFS = {  # 16S-like primers written as IUPAC codes, expressed as regex character classes
    "motifA": ("GTGCCAGC[AC]GCCGCGGTAA", ["GTGCCAGCAGCCGCGGTAA", "GTGCCAGCCGCCGCGGTAA"]),
    "motifB": ("GGACTAC[ACG][ACG]GGGTATCTAAT", [f"GGACTAC{a}{b}GGGTATCTAAT" for a in "ACG" for b in "ACG"]),
}
SENTINEL = "G" * 30
COMP = str.maketrans("ACGT", "TGCA")


def revcomp(s):
    return s.translate(COMP)[::-1]


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as h:
        return list(csv.DictReader(h))


def write_json(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def read_json(name):
    return json.loads(locate(name).read_text())


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def pattern_file(name, motifs, minlen=None, minq=None):
    rs = {"regexSetName": name, "regex": [{"regexName": k, "regexString": v[0]} for k, v in motifs.items()]}
    if minlen is not None:
        rs["minimumSequenceLength"] = minlen
    if minq is not None:
        rs["minimumAverageQuality"] = minq
        rs["qualityEncoding"] = "Phred+33"
    write_json(name + ".json", {"regexSet": rs})
    return str(OUT / (name + ".json"))


def grepq(pattern, fastq, *flags, command=None):
    cmd = ["grepq", "--threads", "1", *flags, pattern, fastq] + ([command] if command else [])
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    wall = time.perf_counter() - t0
    if proc.returncode != 0:
        raise SystemExit("grepq failed: " + " ".join(cmd) + "\n" + proc.stderr)
    return proc.stdout, wall


def ids_of(stdout):
    return sorted(line[1:].split()[0] for line in stdout.splitlines() if line.startswith("@"))


def truth_rows():
    return read_csv("truth.csv")


def generate():
    rng = random.Random(SEED)
    rows, lines = [], []
    for i in range(N):
        rid = f"read{i:05d}"
        length = rng.choice(LENGTHS)
        q = rng.choice(QUALS)
        seq = [rng.choice("ACGT") for _ in range(length)]
        r = rng.random()
        kind = "none"
        if r >= 0.70:
            kind = ("fwdA", "rcA", "fwdB", "rcB")[int((r - 0.70) / 0.075)]
            key = "motifA" if kind.endswith("A") else "motifB"
            m = rng.choice(MOTIFS[key][1])
            if kind.startswith("rc"):
                m = revcomp(m)
            pos = rng.randrange(0, length - len(m) + 1)
            seq[pos:pos + len(m)] = list(m)
        s = "".join(seq)
        assert SENTINEL not in s, "sentinel appears by chance"
        lines += [f"@{rid}", s, "+", chr(33 + q) * length]
        rows.append((rid, length, q, kind))
    (OUT / "synthetic_reads.fastq").write_text("\n".join(lines) + "\n")
    write_csv("truth.csv", ["read_id", "length", "phred", "planted"], rows)
    pattern_file("iupac_patterns", MOTIFS)
    pattern_file("any_base", {"anyBase": ("[ACGT]", [])})
    pattern_file("null_pattern", {"sentinel": (SENTINEL, [])})
    counts = {}
    for r in rows:
        counts[r[3]] = counts.get(r[3], 0) + 1
    write_json("generate_summary.json", {"n_reads": N, "seed": SEED, "planted_counts": counts,
                                         "fastq_sha256": hashlib.sha256((OUT / "synthetic_reads.fastq").read_bytes()).hexdigest()})
    print(counts)


def iupac():
    fastq = str(locate("synthetic_reads.fastq"))
    pat = str(locate("iupac_patterns.json"))
    truth = {r["read_id"]: r["planted"] for r in truth_rows()}
    planted = {k for k, v in truth.items() if v != "none"}
    rows, ids_rc = [], None
    for mode, flags in (("both_strands", ["-I", "--reverse-complement"]), ("forward_only", ["-I"])):
        out, wall = grepq(pat, fastq, *flags)
        ids = ids_of(out)
        found = set(ids)
        expected = planted
        tp = len(found & expected)
        fp = len(found - expected)
        fn = len(expected - found)
        rows.append((mode, len(expected), len(found), tp, fp, fn, round(tp / len(expected), 6),
                     round(tp / len(found), 6) if found else 0.0, round(wall, 4)))
        if mode == "both_strands":
            ids_rc = ids
    write_csv("iupac_metrics.csv", ["mode", "expected", "matched", "tp", "fp", "fn", "recall", "precision", "wall_s"], rows)
    # independent oracle: pure-Python scan of every read for both strands
    import re
    rx = [re.compile(v[0]) for v in MOTIFS.values()]
    oracle = set()
    names = Path(fastq).read_text().splitlines()
    for j in range(0, len(names), 4):
        rid, s = names[j][1:], names[j + 1]
        if any(r.search(s) or r.search(revcomp(s)) for r in rx):
            oracle.add(rid)
    pc = subprocess.run(["grepq", "--threads", "1", "-c", pat, fastq], capture_output=True, text=True).stdout.strip()
    summ = subprocess.run(["grepq", pat, fastq, "summarise", "-c", "--names", "--json-matches"], capture_output=True, text=True, cwd=str(OUT))
    write_json("iupac_summary.json", {"matched_ids_sha256": sha("\n".join(ids_rc)), "oracle_equals_grepq": oracle == set(ids_rc),
                                      "oracle_size": len(oracle), "forward_only_count": int(pc),
                                      "summarise_stdout": summ.stdout.strip().splitlines()})
    (OUT / "iupac_matched_ids.txt").write_text("\n".join(ids_rc) + "\n")


def sweep():
    fastq = str(locate("synthetic_reads.fastq"))
    truth = truth_rows()
    rows = []
    for tag, motifs, flags in (("any_base", {"anyBase": ("[ACGT]", [])}, []),
                               ("iupac_rc", MOTIFS, ["--reverse-complement"])):
        for q in QGRID:
            for l in LGRID:
                name = f"predicate_grid_{tag}_Q{q}_L{l}"
                pat = pattern_file(name, motifs, minlen=l, minq=q)
                out, wall = grepq(pat, fastq, "-I", *flags)
                ids = ids_of(out)
                exp = [r["read_id"] for r in truth
                       if int(r["length"]) >= l and int(r["phred"]) >= q and (tag == "any_base" or r["planted"] != "none")]
                rows.append((tag, q, l, len(exp), len(ids), len(ids) - len(exp), sha("\n".join(ids)), round(wall, 4)))
    write_csv("predicate_sweep.csv", ["pattern_set", "min_avg_quality", "min_length", "expected", "grepq", "diff", "ids_sha256", "wall_s"], rows)


def inverted():
    fastq = str(locate("synthetic_reads.fastq"))
    pat = str(locate("iupac_patterns.json"))
    nul = str(locate("null_pattern.json"))
    out_m, w1 = grepq(pat, fastq, "-I", "--reverse-complement")
    out_i, w2 = grepq(pat, fastq, "-I", "--reverse-complement", command="inverted")
    m, i = set(ids_of(out_m)), set(ids_of(out_i))
    out_n, w3 = grepq(nul, fastq, "-I")
    out_ni, w4 = grepq(nul, fastq, "-I", command="inverted")
    n, ni = set(ids_of(out_n)), set(ids_of(out_ni))
    # side observation: inverted with a predicate file also drops reads failing the predicates
    pp = pattern_file("inverted_with_predicates", MOTIFS, minlen=120, minq=25)
    out_p, _ = grepq(pp, fastq, "-I", "--reverse-complement", command="inverted")
    rows = [("motifs_matched", len(m), w1), ("motifs_inverted", len(i), w2), ("intersection", len(m & i), 0.0),
            ("union", len(m | i), 0.0), ("sentinel_matched", len(n), w3), ("sentinel_inverted", len(ni), w4),
            ("inverted_with_predicates_Q25_L120", len(ids_of(out_p)), 0.0)]
    write_csv("partition_metrics.csv", ["quantity", "reads", "wall_s"], [(a, b, round(c, 4)) for a, b, c in rows])
    write_json("partition_summary.json", {"n": N, "matched_ids_sha256": sha("\n".join(sorted(m))), "inverted_ids_sha256": sha("\n".join(sorted(i)))})


def aggregate():
    iu = read_csv("iupac_metrics.csv")
    sw = read_csv("predicate_sweep.csv")
    pm = {r["quantity"]: int(r["reads"]) for r in read_csv("partition_metrics.csv")}
    ps = read_json("partition_summary.json")
    isum = read_json("iupac_summary.json")
    both = [r for r in iu if r["mode"] == "both_strands"][0]
    crit = {}
    crit["C1_recall_precision_1"] = {"pass": float(both["recall"]) == 1.0 and float(both["precision"]) == 1.0 and isum["oracle_equals_grepq"],
                                    "recall": float(both["recall"]), "precision": float(both["precision"])}
    mono = True
    for tag in ("any_base", "iupac_rc"):
        g = {(int(r["min_avg_quality"]), int(r["min_length"])): int(r["grepq"]) for r in sw if r["pattern_set"] == tag}
        for q in QGRID:
            mono &= all(g[(q, LGRID[k])] >= g[(q, LGRID[k + 1])] for k in range(2))
        for l in LGRID:
            mono &= all(g[(QGRID[k], l)] >= g[(QGRID[k + 1], l)] for k in range(2))
    crit["C2_sweep_exact_and_monotone"] = {"pass": mono and all(int(r["diff"]) == 0 for r in sw), "max_abs_diff": max(abs(int(r["diff"])) for r in sw)}
    crit["C3_partition"] = {"pass": pm["motifs_matched"] + pm["motifs_inverted"] == N and pm["intersection"] == 0 and pm["union"] == N,
                            "matched": pm["motifs_matched"], "inverted": pm["motifs_inverted"], "intersection": pm["intersection"]}
    crit["C4_null_zero"] = {"pass": pm["sentinel_matched"] == 0 and pm["sentinel_inverted"] == N,
                            "matched": pm["sentinel_matched"], "inverted": pm["sentinel_inverted"]}
    crit["C5_forward_only_misses_rc"] = {"info": True, "forward_only_recall": float([r for r in iu if r["mode"] == "forward_only"][0]["recall"]),
                                         "forward_only_matched": int([r for r in iu if r["mode"] == "forward_only"][0]["matched"]),
                                         "inverted_with_predicates_reads": pm["inverted_with_predicates_Q25_L120"]}
    report = {"n_reads": N, "criteria": crit, "all_pass": all(v["pass"] for v in crit.values() if "pass" in v),
              "matched_ids_sha256": ps["matched_ids_sha256"], "inverted_ids_sha256": ps["inverted_ids_sha256"],
              "sweep_ids_sha256": sha("".join(r["ids_sha256"] for r in sw))}
    write_json("validation_report.json", report)
    write_csv("grepq_metrics.csv", ["metric", "value"],
              [(f"{k}.{kk}", vv) for k, v in crit.items() for kk, vv in v.items()] + [("all_pass", report["all_pass"])])
    print(json.dumps(report, indent=1))


def render():
    import matplotlib.pyplot as plt
    import numpy as np
    sw = read_csv("predicate_sweep.csv")
    pm = {r["quantity"]: int(r["reads"]) for r in read_csv("partition_metrics.csv")}
    iu = read_csv("iupac_metrics.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, tag in zip(axes, ("any_base", "iupac_rc")):
        z = np.array([[int([r for r in sw if r["pattern_set"] == tag and int(r["min_avg_quality"]) == q and int(r["min_length"]) == l][0]["grepq"])
                       for l in LGRID] for q in QGRID])
        im = ax.imshow(z, cmap="viridis")
        ax.set_xticks(range(3), [f"L>={l}" for l in LGRID])
        ax.set_yticks(range(3), [f"Q>={q}" for q in QGRID])
        for a in range(3):
            for b in range(3):
                ax.text(b, a, str(z[a, b]), ha="center", va="center", color="w")
        ax.set_title("retained reads: " + tag)
    fig.tight_layout()
    fig.savefig(OUT / "predicate_retention_heatmap.png", dpi=130)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4))
    names = ["motifs_matched", "motifs_inverted", "sentinel_matched", "sentinel_inverted"]
    ax.bar(names, [pm[n] for n in names], color=["tab:green", "tab:orange", "tab:gray", "tab:blue"])
    for k, n in enumerate(names):
        ax.text(k, pm[n], str(pm[n]), ha="center", va="bottom")
    ax.set_ylabel("reads (N=20000)")
    ax.set_title("grepq vs grepq inverted partition")
    fig.tight_layout()
    fig.savefig(OUT / "iupac_partition_summary.png", dpi=130)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar([r["mode"] for r in iu], [float(r["recall"]) for r in iu], color=["tab:green", "tab:red"])
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("recall")
    ax.set_title("IUPAC motif recall: both strands vs forward only")
    fig.tight_layout()
    fig.savefig(OUT / "strand_recall.png", dpi=130)
    plt.close(fig)
    names = ["validation_report.json", "grepq_metrics.csv", "iupac_metrics.csv", "predicate_sweep.csv", "partition_metrics.csv",
             "iupac_summary.json", "partition_summary.json", "generate_summary.json", "truth.csv", "iupac_matched_ids.txt"]
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in names:
            info = bundle.gettarinfo(str(locate(name)), arcname=name)
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with open(locate(name), "rb") as h:
                bundle.addfile(info, h)


if __name__ == "__main__":
    {"generate": generate, "iupac": iupac, "sweep": sweep, "inverted": inverted, "aggregate": aggregate, "render": render}[sys.argv[1]]()
