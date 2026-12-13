"""SeqPanther codon-mutation-calling study on a deterministic synthetic viral genome (seed 42)."""
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pysam
from Bio.Seq import Seq

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 42
GENOME_LEN = 3000
RID = "synth_virus"
READ_LEN = 100
MIN_DEPTH = 5
ALT_FRAC = 0.03
SNP_CODONS = [(60, "syn"), (210, "nonsyn"), (400, "syn"), (520, "nonsyn"), (700, "syn"), (900, "nonsyn")]
SWEEP_DEPTHS = (10, 30, 100)
SWEEP_AFS = (0.2, 0.5, 0.9)
MAIN_DEPTH = 50
MAIN_AFS = (0.25, 0.4, 0.55, 0.7, 0.85, 0.95)
PATCH_AF = 0.9
MAIN_BAM = "sample_d50_mixed.bam"
NULL_BAM = "sample_null_d50.bam"
PATCH_BAM = "sample_patch_d50.bam"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as handle:
        return list(csv.DictReader(handle))


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def bam_names():
    names = [MAIN_BAM, NULL_BAM, PATCH_BAM]
    names += [f"sample_d{d}_af{af}.bam" for d in SWEEP_DEPTHS for af in SWEEP_AFS]
    return names


def stage_inputs(bams):
    """Make generate outputs visible in outputs/ (inputs may be staged elsewhere)."""
    files = ["reference.fasta", "reference.fasta.fai", "genes.gff3", "planted_snps.csv"]
    for b in bams:
        files += [b, b + ".bai"]
    for name in files:
        src = locate(name)
        if src.resolve() != (OUT / name).resolve():
            (OUT / name).write_bytes(src.read_bytes())


def reference_sequence():
    rng = np.random.default_rng(SEED)
    bad = {"TAA", "TAG", "TGA"}
    codons = []
    for _ in range(GENOME_LEN // 3 - 1):
        c = "".join(rng.choice(list("ACGT"), 3))
        codons.append(c if c not in bad else "GCT")
    codons[0] = "ATG"
    return "".join(codons) + "TAA"


def plant_snps(ref):
    snps = []
    for codon_idx, kind in SNP_CODONS:
        start = codon_idx * 3
        codon = ref[start:start + 3]
        aa = str(Seq(codon).translate())
        found = None
        for pos_in in ((2, 0, 1) if kind == "syn" else (0, 1, 2)):
            for alt in "ACGT":
                if alt == codon[pos_in]:
                    continue
                new = codon[:pos_in] + alt + codon[pos_in + 1:]
                new_aa = str(Seq(new).translate())
                if new_aa != "*" and (kind == "syn") == (new_aa == aa):
                    found = dict(pos1=start + pos_in + 1, ref=codon[pos_in], alt=alt, codon_index=codon_idx + 1,
                                 ref_codon=codon, alt_codon=new, ref_aa=aa, alt_aa=new_aa, kind=kind)
                    break
            if found:
                break
        snps.append(found)
    return snps


def make_bam(ref, snps, depth, af, name, seed, stratified=False):
    rng = np.random.default_rng(seed)
    afs = list(af) if isinstance(af, (tuple, list)) else [af] * len(snps)
    mut = {s["pos1"] - 1: s["alt"] for s, a in zip(snps, afs) if a > 0}
    af_of = {s["pos1"] - 1: a for s, a in zip(snps, afs)}
    step = READ_LEN / depth
    n = int((len(ref) - READ_LEN) / step) + 1
    chosen = {}
    for p in mut:
        cover = [i for i in range(n) if int(i * step) <= p < int(i * step) + READ_LEN]
        if stratified:
            k = int(round(af_of[p] * len(cover)))
            chosen[p] = set(rng.permutation(cover)[:k].tolist())
        else:
            chosen[p] = {i for i in cover if rng.random() < af_of[p]}
    header = {"HD": {"VN": "1.6", "SO": "unsorted"}, "SQ": [{"SN": RID, "LN": len(ref)}]}
    tmp = str(OUT / ("unsorted_" + name))
    with pysam.AlignmentFile(tmp, "wb", header=header) as bam:
        for i in range(n):
            start = int(i * step)
            seq = list(ref[start:start + READ_LEN])
            for p, alt in mut.items():
                if i in chosen[p]:
                    seq[p - start] = alt
            a = pysam.AlignedSegment()
            a.query_name = f"r{i}"
            a.query_sequence = "".join(seq)
            a.flag = 0
            a.reference_id = 0
            a.reference_start = start
            a.mapping_quality = 60
            a.cigartuples = [(0, READ_LEN)]
            a.query_qualities = pysam.qualitystring_to_array("I" * READ_LEN)
            bam.write(a)
    pysam.sort("-o", str(OUT / name), tmp)
    pysam.index(str(OUT / name))
    os.remove(tmp)


def generate():
    ref = reference_sequence()
    snps = plant_snps(ref)
    (OUT / "reference.fasta").write_text(f">{RID}\n" + "\n".join(ref[i:i + 60] for i in range(0, len(ref), 60)) + "\n")
    pysam.faidx(str(OUT / "reference.fasta"))
    (OUT / "genes.gff3").write_text(
        "##gff-version 3\n" + "\t".join([RID, "synthetic", "CDS", "1", str(GENOME_LEN), ".", "+", "0", "ID=orf1;Name=orf1"]) + "\n")
    write_csv("planted_snps.csv", ["true_af_main", *snps[0]], [[a, *s.values()] for s, a in zip(snps, MAIN_AFS)])
    rows = []
    make_bam(ref, snps, MAIN_DEPTH, MAIN_AFS, MAIN_BAM, SEED + 1, stratified=True)
    rows.append([MAIN_BAM, MAIN_DEPTH, "mixed", "planted"])
    for d in SWEEP_DEPTHS:
        for af in SWEEP_AFS:
            make_bam(ref, snps, d, af, f"sample_d{d}_af{af}.bam", SEED + 100 * d + int(af * 10))
            rows.append([f"sample_d{d}_af{af}.bam", d, af, "planted"])
    make_bam(ref, snps, MAIN_DEPTH, 0.0, NULL_BAM, SEED + 7)
    rows.append([NULL_BAM, MAIN_DEPTH, 0.0, "null"])
    make_bam(ref, snps, MAIN_DEPTH, PATCH_AF, PATCH_BAM, SEED + 8)
    rows.append([PATCH_BAM, MAIN_DEPTH, PATCH_AF, "patch"])
    write_csv("datasets.csv", ["file", "depth", "allele_fraction", "role"], rows)


def run_cc(bam, tag, alt_frac=ALT_FRAC, tolerate_empty=False):
    stage_inputs([bam])
    d = (OUT / tag).resolve()
    d.mkdir(exist_ok=True)
    out = OUT.resolve()
    t = time.perf_counter()
    cmd = ["seqpanther", "codoncounter", "-bam", str(out / bam), "-rid", RID, "-ref", str(out / "reference.fasta"),
           "-gff", str(out / "genes.gff3"), "-c", str(d / "codon.csv"), "-s", str(d / "sub.csv"), "-i", str(d / "indel.csv"),
           "-a", str(alt_frac), "--min_seq_depth", str(MIN_DEPTH), "--alt_nuc_count", str(alt_frac)]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(d))
    secs = time.perf_counter() - t
    if r.returncode != 0:
        if tolerate_empty and "Columns must be same length as key" in r.stderr:
            # Upstream behaviour: codoncounter raises ValueError when no variant passes the filters.
            (d / "codon.csv").unlink(missing_ok=True)
            (d / "sub.csv").unlink(missing_ok=True)
            (d / "crash.txt").write_text("ValueError: Columns must be same length as key (CodonCounter.py:299, empty change table)\n")
            return d, secs
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit("codoncounter failed")
    return d, secs



def planted():
    rows = read_csv("planted_snps.csv")
    return [dict(r, pos1=int(r["pos1"]), codon_index=int(r["codon_index"]), true_af_main=float(r["true_af_main"])) for r in rows]


def parse_calls(d):
    """Return {(pos, ref, alt): dict} from codoncounter tables; AF from nucleotide read fractions."""
    subs = {}
    sub_path = d / "sub.csv"
    for r in csv.DictReader(open(sub_path)):
        freqs = {k: int(v) for k, v in (x.split(":") for x in r["Nucleotide Frequency"].split(","))}
        subs[int(r["coor"])] = (int(r["read_count"]), freqs)
    calls = {}
    for r in csv.DictReader(open(d / "codon.csv")):
        pos, change = r["Nucleotide Change"].split(":")
        ref, alt = change.split(">")
        pos = int(pos)
        depth, freqs = subs.get(pos, (0, {}))
        calls[(pos, ref, alt)] = {"pos": pos, "ref": ref, "alt": alt, "aa_change": r["Amino Acid Change"],
                                  "codon_change": r["Codon Change"], "depth": depth,
                                  "af": freqs.get(alt, 0) / depth if depth else float("nan")}
    return calls


def score(calls, truth, af_true):
    keys = {(s["pos1"], s["ref"], s["alt"]): af_true[i] for i, s in enumerate(truth)}
    tp = [k for k in keys if k in calls]
    fp = [k for k in calls if k not in keys]
    errs = [calls[k]["af"] - keys[k] for k in tp]
    return tp, fp, errs


def callA():
    truth = planted()
    d, secs = run_cc(MAIN_BAM, "A_codoncounter_50x")
    calls = parse_calls(d)
    af_true = [s["true_af_main"] for s in truth]
    tp, fp, errs = score(calls, truth, af_true)
    rows = []
    for i, s in enumerate(truth):
        k = (s["pos1"], s["ref"], s["alt"])
        c = calls.get(k)
        exp_aa = f'{s["ref_aa"]}{s["codon_index"]}{s["alt_aa"]}'
        rows.append([s["pos1"], s["kind"], s["ref"], s["alt"], s["ref_codon"], s["alt_codon"], exp_aa,
                     c["aa_change"] if c else "", int(bool(c) and c["aa_change"] == exp_aa),
                     s["true_af_main"], f'{c["af"]:.4f}' if c else "", f'{abs(c["af"] - s["true_af_main"]):.4f}' if c else "",
                     c["depth"] if c else "", int(bool(c))])
    write_csv("codon_mutations_50x.csv",
              ["position", "kind", "ref", "alt", "ref_codon", "alt_codon", "expected_aa_change", "reported_aa_change",
               "aa_match", "true_af", "estimated_af", "abs_af_error", "depth", "detected"], rows)
    write_csv("branchA-summary.csv", ["true_positives", "false_positives", "false_negatives", "max_abs_af_error", "seconds"],
              [[len(tp), len(fp), len(truth) - len(tp), f"{max(abs(e) for e in errs):.4f}" if errs else "", f"{secs:.3f}"]])
    cov = pysam.AlignmentFile(str(OUT / MAIN_BAM)).count_coverage(RID, 0, GENOME_LEN)
    depth = np.sum(np.array(cov), axis=0)
    write_csv("coverage_50x.csv", ["position", "depth"], [[i + 1, int(v)] for i, v in enumerate(depth)])


def sweep():
    truth = planted()
    rows, errs_rows, secs_total = [], [], 0.0
    for dpt in SWEEP_DEPTHS:
        for af in SWEEP_AFS:
            bam = f"sample_d{dpt}_af{af}.bam"
            d, secs = run_cc(bam, f"B_{dpt}x_af{af}")
            secs_total += secs
            calls = parse_calls(d)
            tp, fp, errs = score(calls, truth, [af] * len(truth))
            rmse = float(np.sqrt(np.mean(np.square(errs)))) if errs else float("nan")
            rows.append([dpt, af, len(tp), len(fp), len(truth) - len(tp), f"{len(tp) / len(truth):.4f}",
                         f"{len(tp) / (len(tp) + len(fp)):.4f}" if tp or fp else "", f"{rmse:.4f}", f"{secs:.3f}"])
            for k, e in zip(tp, errs):
                errs_rows.append([dpt, af, k[0], f"{e:.4f}"])
    write_csv("depth_af_sweep_metrics.csv", ["depth", "true_af", "true_positives", "false_positives", "false_negatives",
                                             "recall", "precision", "af_rmse", "seconds"], rows)
    write_csv("depth_af_errors.csv", ["depth", "true_af", "position", "af_error"], errs_rows)


def nucsubs_patch(tag, tsv_rows, header, ref_text, sample):
    d = (OUT / tag).resolve()
    (d / "tsv").mkdir(parents=True, exist_ok=True)
    (d / "con").mkdir(exist_ok=True)
    (d / "patched").mkdir(exist_ok=True)
    with open(d / "tsv" / f"{sample}.tsv", "w") as handle:
        handle.write("\t".join(header) + "\n")
        for r in tsv_rows:
            handle.write("\t".join(r) + "\n")
    (d / "con" / f"{sample}.fasta").write_text(f">{sample}\n{ref_text}\n")
    cmd = ["seqpanther", "nucsubs", "-r", str((OUT / "reference.fasta").resolve()), "-i", RID, "-c", str(d / "con"),
           "-t", str(d / "tsv"), "-o", str(d / "patched")]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(d))
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit("nucsubs failed")
    seq = "".join(l.strip() for l in (d / "patched" / f"{sample}.fasta").read_text().splitlines() if not l.startswith(">"))
    return seq.upper()  # nucsubs emits MAFFT-style lowercase; compare case-insensitively


def nullpatch():
    truth = planted()
    ref_text = "".join(l.strip() for l in (locate("reference.fasta")).read_text().splitlines() if not l.startswith(">"))
    d0, secs0 = run_cc(NULL_BAM, "C_null", tolerate_empty=True)
    null_crashed = (d0 / "crash.txt").exists()
    null_codon_rows = len(list(csv.DictReader(open(d0 / "codon.csv")))) if (d0 / "codon.csv").exists() else 0
    null_sub_rows = len(list(csv.DictReader(open(d0 / "sub.csv")))) if (d0 / "sub.csv").exists() else 0
    d1, secs1 = run_cc(PATCH_BAM, "C_patch")
    t = time.perf_counter()
    r = subprocess.run(["seqpanther", "cc2ns", "-s", str(d1 / "sub.csv"), "-i", str(d1 / "indel.csv"), "-a", "50", "-o", str(d1)],
                       capture_output=True, text=True, cwd=str(d1))
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit("cc2ns failed")
    secs2 = time.perf_counter() - t
    tsv = d1 / "sample_patch_d50.tsv"
    lines = [l.rstrip("\n").split("\t") for l in tsv.read_text().splitlines()]
    header, body = lines[0], lines[1:]
    target = truth[1]  # first nonsynonymous planted SNP
    sel = [r_ for r_ in body if int(r_[1]) == target["pos1"]]
    patched_sel = nucsubs_patch("C_patch_selected", sel, header, ref_text, "sample_patch_d50")
    diffs_sel = [(i + 1, a, b) for i, (a, b) in enumerate(zip(ref_text, patched_sel)) if a != b]
    patched_all = nucsubs_patch("C_patch_all", body, header, ref_text, "sample_patch_d50")
    diffs_all = [(i + 1, a, b) for i, (a, b) in enumerate(zip(ref_text, patched_all)) if a != b]
    planted_set = {(s["pos1"], s["ref"], s["alt"]) for s in truth}
    result = {
        "null_codoncounter_raised_valueerror_on_empty": null_crashed, "null_codon_calls": null_codon_rows, "null_substitution_rows": null_sub_rows,
        "cc2ns_rows": len(body), "cc2ns_rows_for_target": len(sel),
        "target": {"position": target["pos1"], "ref": target["ref"], "alt": target["alt"]},
        "patched_length_equals_reference": len(patched_sel) == len(ref_text),
        "selected_patch_diffs": [list(x) for x in diffs_sel],
        "selected_patch_exact": diffs_sel == [(target["pos1"], target["ref"], target["alt"])] and len(patched_sel) == len(ref_text),
        "full_patch_diffs": [list(x) for x in diffs_all],
        "full_patch_equals_planted_calls": set(diffs_all) == planted_set,
        "seconds": {"null_codoncounter": round(secs0, 3), "patch_codoncounter": round(secs1, 3), "cc2ns": round(secs2, 3)},
    }
    (OUT / "null_and_patch_check.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    (OUT / "patched_selected.fasta").write_text(f">sample_patch_d50_selected\n{patched_sel}\n")


def aggregate():
    a = read_csv("codon_mutations_50x.csv")
    asum = read_csv("branchA-summary.csv")[0]
    sw = read_csv("depth_af_sweep_metrics.csv")
    err = read_csv("depth_af_errors.csv")
    nc = json.loads(locate("null_and_patch_check.json").read_text())
    n = len(a)
    rmse_by_depth = {}
    for dpt in SWEEP_DEPTHS:
        e = [float(r["af_error"]) for r in err if int(r["depth"]) == dpt]
        rmse_by_depth[dpt] = float(np.sqrt(np.mean(np.square(e)))) if e else float("nan")
    ge30 = [r for r in sw if int(r["depth"]) >= 30]
    r10 = [r for r in sw if int(r["depth"]) == 10]
    rm = [rmse_by_depth[d] for d in SWEEP_DEPTHS]
    maxerr = float(asum["max_abs_af_error"]) if asum["max_abs_af_error"] else float("nan")
    checks = [
        ("A_recall_precision_100pct", int(asum["true_positives"]) == n and int(asum["false_positives"]) == 0,
         f'TP {asum["true_positives"]}/{n}, FP {asum["false_positives"]}'),
        ("A_amino_acid_exact", all(r["aa_match"] == "1" for r in a), f'{sum(r["aa_match"] == "1" for r in a)}/{n} amino-acid changes match'),
        ("A_af_error_le_0.03", maxerr <= 0.03, f"max |AF error| = {maxerr:.4f}"),
        ("B_recall_precision_depth_ge_30", all(float(r["recall"]) == 1.0 and float(r["precision"]) == 1.0 for r in ge30),
         "recall/precision per cell: " + ", ".join(f'{r["depth"]}x/AF{r["true_af"]}={r["recall"]}/{r["precision"]}' for r in ge30)),
        ("B_af_rmse_monotone_decreasing", rm[0] > rm[1] > rm[2],
         "pooled RMSE 10x/30x/100x = " + "/".join(f"{x:.4f}" for x in rm)),
        ("C_null_zero_calls", nc["null_codon_calls"] == 0 and nc["null_substitution_rows"] == 0,
         f'null BAM codon calls {nc["null_codon_calls"]}, substitution rows {nc["null_substitution_rows"]}, upstream ValueError on empty result: {nc["null_codoncounter_raised_valueerror_on_empty"]}'),
        ("C_selected_patch_exact", bool(nc["selected_patch_exact"]), f'diffs vs reference: {nc["selected_patch_diffs"]}'),
    ]
    write_csv("validation.csv", ["criterion", "passed", "detail"], [[c, int(ok), dtl] for c, ok, dtl in checks])
    digest = {name: sha256(locate(name)) for name in ("codon_mutations_50x.csv", "depth_af_sweep_metrics.csv" if False else "depth_af_errors.csv",
                                                      "null_and_patch_check.json", "patched_selected.fasta", "planted_snps.csv", "reference.fasta")}
    # null_and_patch_check.json holds timings; hash a timing-free view instead
    nc_clean = {k: v for k, v in nc.items() if k != "seconds"}
    digest["null_and_patch_check.json"] = hashlib.sha256(json.dumps(nc_clean, sort_keys=True).encode()).hexdigest()
    report = {"seed": SEED, "genome_length": GENOME_LEN, "min_seq_depth_param": MIN_DEPTH, "alt_fraction_param": ALT_FRAC,
              "pooled_af_rmse_by_depth": {str(k): v for k, v in rmse_by_depth.items()},
              "all_criteria_passed": all(ok for _, ok, _ in checks),
              "criteria": [{"name": c, "passed": bool(ok), "detail": dtl} for c, ok, dtl in checks],
              "sha256": digest}
    (OUT / "validation_report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("criteria passed:", report["all_criteria_passed"])


BUNDLE = ("datasets.csv", "planted_snps.csv", "codon_mutations_50x.csv", "branchA-summary.csv", "coverage_50x.csv",
          "depth_af_sweep_metrics.csv", "depth_af_errors.csv", "null_and_patch_check.json", "patched_selected.fasta",
          "validation.csv", "validation_report.json", "reference.fasta", "genes.gff3")


def render():
    import tarfile
    import matplotlib.pyplot as plt

    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name)
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with open(locate(name), "rb") as handle:
                bundle.addfile(info, handle)
    truth = planted()
    a = read_csv("codon_mutations_50x.csv")
    cov = read_csv("coverage_50x.csv")
    sw = read_csv("depth_af_sweep_metrics.csv")
    err = read_csv("depth_af_errors.csv")
    colors = {"syn": "#228833", "nonsyn": "#cc3311"}

    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    ax = axes[0, 0]
    ax.plot([int(r["position"]) for r in cov], [int(r["depth"]) for r in cov], color="gray")
    for s in truth:
        ax.axvline(s["pos1"], color=colors[s["kind"]], alpha=0.6)
    ax.set_xlabel("position (bp)")
    ax.set_ylabel("depth")
    ax.set_title("50x synthetic coverage; planted SNPs (green syn, red nonsyn)")
    ax = axes[0, 1]
    xs = [float(r["true_af"]) for r in a]
    ys = [float(r["estimated_af"]) for r in a if r["estimated_af"] != ""]
    ax.plot([0, 1], [0, 1], "k--", lw=1)
    ax.scatter(xs[:len(ys)], ys, c=[colors[r["kind"]] for r in a][:len(ys)])
    ax.set_xlabel("planted allele fraction")
    ax.set_ylabel("SeqPanther estimate")
    ax.set_title("Branch A: AF recovery at 50x")
    ax = axes[1, 0]
    for af, c in zip(SWEEP_AFS, ("#4477aa", "#ccbb44", "#ee6677")):
        pts = [(int(r["depth"]), abs(float(r["af_error"]))) for r in err if float(r["true_af"]) == af]
        ax.scatter([p[0] * (1 + 0.04 * (SWEEP_AFS.index(af) - 1)) for p in pts], [p[1] for p in pts], color=c, label=f"AF {af}", alpha=0.7)
    ax.set_xscale("log")
    ax.set_xticks(SWEEP_DEPTHS, [f"{d}x" for d in SWEEP_DEPTHS])
    ax.set_xlabel("depth")
    ax.set_ylabel("|AF error|")
    ax.set_title("Branch B: AF error vs depth (6 SNPs per cell)")
    ax.legend()
    ax = axes[1, 1]
    mat = np.array([[float(next(r for r in sw if int(r["depth"]) == d and float(r["true_af"]) == af)["recall"])
                     for af in SWEEP_AFS] for d in SWEEP_DEPTHS])
    im = ax.imshow(mat, vmin=0, vmax=1, cmap="viridis")
    ax.set_xticks(range(3), [str(x) for x in SWEEP_AFS])
    ax.set_yticks(range(3), [f"{d}x" for d in SWEEP_DEPTHS])
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", color="white")
    ax.set_xlabel("planted AF")
    ax.set_title("Recall by depth and AF")
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    fig.savefig(OUT / "coverage_and_af_error.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(11, 2.8))
    ax.barh(0, GENOME_LEN, left=0, height=0.4, color="#bbbbbb")
    ax.text(GENOME_LEN / 2, 0, "orf1 (CDS 1-3000, + strand) - synthetic genome", ha="center", va="center")
    for s in truth:
        ax.plot([s["pos1"]], [0.35], marker="v", color=colors[s["kind"]], ms=10)
        ax.text(s["pos1"], 0.5, f'{s["ref_aa"]}{s["codon_index"]}{s["alt_aa"]}', ha="center", fontsize=8)
    ax.set_ylim(-0.4, 0.8)
    ax.set_yticks([])
    ax.set_xlabel("position (bp)")
    ax.set_title("Synthetic 3,000 bp viral genome with 6 planted SNPs (green synonymous, red nonsynonymous)")
    fig.tight_layout()
    fig.savefig(OUT / "synthetic_genome_map.png", dpi=150)
    plt.close(fig)


STEPS = {"generate": generate, "call-planted-variants": callA, "depth-af-sweep": sweep,
         "null-and-patch": nullpatch, "aggregate": aggregate, "render": render}

if __name__ == "__main__":
    STEPS[sys.argv[1]]()
