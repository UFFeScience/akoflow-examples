"""Biotite alignment / k-mer / UPGMA-NJ benchmark on a deterministic synthetic 12-protein family (seed 2026)."""
import csv, hashlib, json, os, sys, tarfile
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SEED, N_ANC, K = 2026, 150, 3
AA = "ACDEFGHIKLMNPQRSTVWY"
CLADE_SUBS, LEAF_SUBS, INDEL = 0.25, 0.08, 0.01
LABELS = [f"A{i}" for i in range(1, 7)] + [f"B{i}" for i in range(1, 7)]


def locate(name):
    d = OUT / name
    if d.is_file():
        return d
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(header); w.writerows(rows)


def read_matrix(name):
    rows = list(csv.reader(open(locate(name))))
    return np.array([[float(x) for x in r[1:]] for r in rows[1:]])


def write_matrix(name, m):
    write_csv(name, [""] + LABELS, [[LABELS[i]] + [repr(float(x)) for x in m[i]] for i in range(len(LABELS))])


def evolve(rng, seq, subs):
    out = []
    for c in seq:
        r = rng.random()
        if r < INDEL / 2:
            continue
        out.append(AA[rng.integers(20)] if rng.random() < subs else c)
        if r > 1 - INDEL / 2:
            out.append(AA[rng.integers(20)])
    return "".join(out)


def read_fasta():
    seqs, cur = {}, None
    for line in open(locate("sequences.fasta")):
        line = line.strip()
        if line.startswith(">"):
            cur = line[1:].split()[0]; seqs[cur] = ""
        elif line:
            seqs[cur] += line
    return [seqs[l] for l in LABELS]


def generate():
    rng = np.random.default_rng(SEED)
    anc = "".join(AA[i] for i in rng.integers(20, size=N_ANC))
    lines, labels = [], []
    for clade in "AB":
        ca = evolve(rng, anc, CLADE_SUBS)
        for i in range(1, 7):
            lines.append(f">{clade}{i} clade={clade} SYNTHETIC\n{evolve(rng, ca, LEAF_SUBS)}\n")
    (OUT / "sequences.fasta").write_text("".join(lines))
    write_csv("clade-labels.csv", ["leaf", "clade"], [[l, l[0]] for l in LABELS])
    print("generated", len(lines), "synthetic sequences")


def align():
    import biotite.sequence as seq, biotite.sequence.align as al
    seqs = [seq.ProteinSequence(s) for s in read_fasta()]
    mat = al.SubstitutionMatrix.std_protein_matrix()
    gap = (-10, -1)
    n = len(seqs)
    self_s = [al.align_optimal(s, s, mat, gap_penalty=gap)[0].score for s in seqs]
    D = np.zeros((n, n)); rows = []
    for i in range(n):
        for j in range(i + 1, n):
            a = al.align_optimal(seqs[i], seqs[j], mat, gap_penalty=gap, max_number=1)[0]
            ident = al.get_sequence_identity(a, mode="not_terminal")
            d = max(0.0, 1.0 - a.score / min(self_s[i], self_s[j]))
            D[i, j] = D[j, i] = d
            rows.append([LABELS[i], LABELS[j], int(a.score), f"{ident:.6f}", repr(float(d))])
    write_matrix("alignment_distance_matrix.csv", D)
    write_csv("pairwise-alignments.csv", ["a", "b", "score", "identity", "distance"], rows)
    print("aligned", len(rows), "pairs")


def kmers(s):
    return {s[i:i + K] for i in range(len(s) - K + 1)}


def kmer():
    sets = [kmers(s) for s in read_fasta()]
    n = len(sets)
    J = np.zeros((n, n)); C = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            inter = len(sets[i] & sets[j])
            J[i, j] = J[j, i] = 1 - inter / len(sets[i] | sets[j])
            C[i, j] = C[j, i] = 1 - inter / np.sqrt(len(sets[i]) * len(sets[j]))
    write_matrix("kmer_distance_matrix.csv", J)
    write_matrix("kmer_cosine_distance_matrix.csv", C)
    print("k-mer distances computed, k =", K)


def trees():
    import biotite.sequence.phylo as ph
    D = read_matrix("alignment_distance_matrix.csv")
    for name, fn in (("upgma", ph.upgma), ("nj", ph.neighbor_joining)):
        t = fn(D)
        (OUT / f"{name}.nwk").write_text(ph.to_newick(t, labels=LABELS) + "\n")
        print(name, "built")


def validate():
    from scipy.stats import spearmanr
    import biotite.sequence.phylo as ph
    A, J, C = read_matrix("alignment_distance_matrix.csv"), read_matrix("kmer_distance_matrix.csv"), read_matrix("kmer_cosine_distance_matrix.csv")
    n = len(LABELS); iu = np.triu_indices(n, 1)
    inv = {}
    for nm, M in (("alignment", A), ("kmer_jaccard", J), ("kmer_cosine", C)):
        inv[nm] = {"max_asymmetry": float(np.abs(M - M.T).max()), "max_diagonal": float(np.abs(np.diag(M)).max()),
                   "finite_nonnegative": bool(np.isfinite(M).all() and (M >= 0).all())}
    inv_pass = all(v["max_asymmetry"] <= 1e-12 and v["max_diagonal"] <= 1e-12 and v["finite_nonnegative"] for v in inv.values())
    clade = np.array([l[0] for l in LABELS])
    same = (clade[:, None] == clade[None, :])[iu]
    sep = {}
    for nm, M in (("alignment", A), ("kmer_jaccard", J)):
        w, b = float(M[iu][same].mean()), float(M[iu][~same].mean())
        sep[nm] = {"mean_within": w, "mean_between": b, "ratio": b / w}
    sep_pass = all(v["ratio"] > 1.5 for v in sep.values())
    purity = {}
    for nm in ("upgma", "nj"):
        t = ph.from_newick(locate(nm + ".nwk").read_text().strip(), labels=LABELS)
        cladeA = {i for i, l in enumerate(LABELS) if l[0] == "A"}; cladeB = set(range(12)) - cladeA
        splits = [set(ph.get_leaves(t, v)) for v in t.nodes]
        ok = any(sp == cladeA or sp == cladeB for sp in splits)  # an edge separating exactly clade A from clade B
        purity[nm] = {"edge_splitting_clades_exists": bool(ok), "clade_purity_100pct": bool(ok)}
    tree_pass = all(v["clade_purity_100pct"] for v in purity.values())
    out = {}
    for nm, M in (("kmer_jaccard", J), ("kmer_cosine", C)):
        r, p = spearmanr(A[iu], M[iu]); out[nm] = {"rho": float(r), "p": float(p)}
    corr_pass = out["kmer_jaccard"]["rho"] >= 0.85 and out["kmer_jaccard"]["p"] < 1e-10
    rep = {"seed": SEED, "k": K, "synthetic": True, "invariants": inv, "separation": sep, "trees": purity, "spearman": out,
           "criteria": {"C1_matrix_invariants": inv_pass, "C2_clade_separation": bool(sep_pass and tree_pass),
                        "C3_alignment_vs_kmer_spearman": bool(corr_pass)}}
    (OUT / "validation_report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    print(json.dumps(rep["criteria"]))


def render():
    import matplotlib.pyplot as plt
    import biotite.sequence.phylo as ph
    from scipy.cluster.hierarchy import linkage, leaves_list
    from scipy.spatial.distance import squareform
    A, J = read_matrix("alignment_distance_matrix.csv"), read_matrix("kmer_distance_matrix.csv")
    rep = json.load(open(locate("validation_report.json")))
    order = list(leaves_list(linkage(squareform(A, checks=False), "average")))
    fig, ax = plt.subplots(1, 2, figsize=(11, 5))
    for a, M, t in ((ax[0], A, "BLOSUM62 alignment distance"), (ax[1], J, "3-mer Jaccard distance")):
        im = a.imshow(M[np.ix_(order, order)], cmap="viridis"); a.set_title(t)
        a.set_xticks(range(12), [LABELS[i] for i in order], rotation=90, fontsize=7); a.set_yticks(range(12), [LABELS[i] for i in order], fontsize=7)
        fig.colorbar(im, ax=a, fraction=0.046)
    fig.suptitle("Synthetic protein family (seed 2026): clustered distance heatmaps"); fig.tight_layout(); fig.savefig(OUT / "distance_matrix_heatmap.png", dpi=130); plt.close(fig)
    iu = np.triu_indices(12, 1)
    same = np.array([LABELS[i][0] == LABELS[j][0] for i, j in zip(*iu)])
    fig, a = plt.subplots(figsize=(5.5, 5))
    a.scatter(A[iu][same], J[iu][same], c="#4477aa", label="within clade", s=18); a.scatter(A[iu][~same], J[iu][~same], c="#ee6677", label="between clades", s=18)
    s = rep["spearman"]["kmer_jaccard"]; a.set_title(f"Alignment vs 3-mer distance, Spearman rho = {s['rho']:.3f}")
    a.set_xlabel("alignment distance"); a.set_ylabel("3-mer Jaccard distance"); a.legend(); fig.tight_layout()
    fig.savefig(OUT / "alignment_vs_kmer_correlation.png", dpi=130); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    for a, nm in zip(axes, ("upgma", "nj")):
        t = ph.from_newick(locate(nm + ".nwk").read_text().strip(), labels=LABELS)
        import scipy.cluster.hierarchy as h
        D = np.zeros((12, 12))
        for i in range(12):
            for j in range(i + 1, 12):
                D[i, j] = D[j, i] = ph.get_distance(t, i, j)
        z = h.linkage(squareform(D, checks=False), "average")
        h.dendrogram(z, labels=LABELS, ax=a, orientation="right")
        for lab in a.get_yticklabels():
            lab.set_color("#4477aa" if lab.get_text()[0] == "A" else "#ee6677")
        a.set_title(("UPGMA" if nm == "upgma" else "Neighbor-Joining") + " tree distances (re-clustered view)")
    fig.tight_layout(); fig.savefig(OUT / "phylogenetic_trees_upgma_nj.png", dpi=130); plt.close(fig)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as b:
        for name in ("sequences.fasta", "clade-labels.csv", "alignment_distance_matrix.csv", "kmer_distance_matrix.csv", "kmer_cosine_distance_matrix.csv",
                     "pairwise-alignments.csv", "upgma.nwk", "nj.nwk", "validation_report.json"):
            info = b.gettarinfo(str(locate(name)), arcname=name); info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            b.addfile(info, open(locate(name), "rb"))
    print("rendered")


if __name__ == "__main__":
    {"generate": generate, "align": align, "kmer": kmer, "trees": trees, "validate": validate, "render": render}[sys.argv[1]]()
