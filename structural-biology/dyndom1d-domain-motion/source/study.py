"""DynDom1D_Python hinge recovery on deterministic SYNTHETIC two-domain backbone conformers (seed 42)."""
import csv, json, os, re, resource, shutil, subprocess, sys, tarfile, time
import numpy as np, json, sys
from pathlib import Path
SEED=42; N=120; SIGMA=0.2
RES3=["ALA","LEU","GLU","LYS","VAL","ASP","SER","GLY","ILE","THR","ARG","PRO"]
def rot(axis,ang):
    a=np.asarray(axis,float);a/=np.linalg.norm(a);K=np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]]);t=np.radians(ang)
    return np.eye(3)+np.sin(t)*K+(1-np.cos(t))*K@K
def helix(n,axis,start):
    ax=np.asarray(axis,float);ax/=np.linalg.norm(ax)
    u=np.cross(ax,[0,0,1.0]) if abs(ax[2])<.9 else np.cross(ax,[1.0,0,0]);u/=np.linalg.norm(u);v=np.cross(ax,u)
    pts=[start+2.3*np.cos(np.radians(100*i))*u+2.3*np.sin(np.radians(100*i))*v+1.5*i*ax for i in range(n)]
    return np.array(pts)
def base():
    d1=helix(55,[1,0,0],np.array([0,0,0.]))            # res 1-55 along +x
    end1=d1[-1]
    hinge=np.array([end1+[3.8*(k+1)*1.0,0,0] for k in range(10)]) # res 56-65 extended
    start2=hinge[-1]+[3.8,0,0]
    d2=helix(55,[1,0.0,0.0],start2)
    ca=np.vstack([d1,hinge,d2])
    # backbone N and C from CA trace
    nxt=np.roll(ca,-1,0);prv=np.roll(ca,1,0)
    nxt[-1]=ca[-1]+(ca[-1]-ca[-2]);prv[0]=ca[0]+(ca[0]-ca[1])
    Nn=ca+0.32*(prv-ca); C=ca+0.32*(nxt-ca)
    return np.stack([Nn,ca,C],1)
def pdb(path,xyz,seq):
    L=[];k=1
    for r in range(0,N,13):
        L.append(f"SEQRES{r//13+1:4d} A {N:4d}  "+" ".join(seq[r:r+13])+"\n")
    for i in range(N):
        for j,nm in enumerate(("N","CA","C")):
            x,y,z=xyz[i,j];L.append(f"ATOM  {k:5d} {nm:^4s} {seq[i]} A{i+1:4d}    {x:8.3f}{y:8.3f}{z:8.3f}  1.00 20.00           {nm[0]}\n");k+=1
    L.append(f"TER   {k:5d}      {seq[-1]} A{N:4d}\n");L.append("END\n");Path(path).write_text("".join(L))

THETAS = (0, 25, 45, 65)
HINGE = (56, 65)
TAGS = {"baseline": [(45, 5)], "sweep": [(t, w) for w in (5, 7) for t in (25, 45, 65)], "null": [(0, 5), (0, 7)]}
DD = "/opt/dyndom/main.py"
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)


def locate(name):
    d = OUT / name
    if d.is_file():
        return d
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def seq_names():
    rng = np.random.default_rng(SEED)
    return [RES3[i] for i in rng.integers(len(RES3), size=N)]


def conformer(b, theta):
    ctr = b[60, 1]  # hinge pivot: CA of residue 61
    x = b.copy()
    for i in range(N):
        f = 0.0 if i < 55 else (theta * (i - 54) / 11 if i < 65 else float(theta))
        x[i] = (x[i] - ctr) @ rot([0, 1, 0], f).T + ctr
    return x @ rot([1, 2, 3], 37).T + np.array([5.0, -7.0, 3.0])  # global rigid-body motion


def generate():
    b = base(); seq = seq_names(); rng = np.random.default_rng(SEED)
    pdb(OUT / "ref.pdb", b + rng.normal(0, SIGMA, b.shape), seq)
    truth = {"seed": SEED, "synthetic": True, "n_residues": N, "sigma_angstrom": SIGMA, "domain1": [1, 55], "hinge": list(HINGE), "domain2": [66, 120],
             "pivot": "CA of residue 61", "axis": [0, 1, 0], "thetas_deg": list(THETAS)}
    for th in THETAS:
        pdb(OUT / f"mov_t{th}.pdb", conformer(b, th) + rng.normal(0, SIGMA, b.shape), seq)
    (OUT / "ground_truth.json").write_text(json.dumps(truth, indent=2, sort_keys=True) + "\n")
    print("generated", len(THETAS) + 1, "synthetic conformers")


def nums(text):
    s = set()
    for a, b in re.findall(r"(-?\d+)\s*-\s*(-?\d+)", text):
        s.update(range(int(a), int(b) + 1))
    for t in re.split(r"[,\s]+", re.sub(r"(-?\d+)\s*-\s*(-?\d+)", " ", text)):
        if re.fullmatch(r"-?\d+", t):
            s.add(int(t))
    return sorted(s)


def parse_info(text):
    r = {"n_domains": 0, "domains": [], "angle_deg": None, "ratio": None, "translation_A": None, "bending": []}
    m = re.search(r"THERE ARE (\d+) DOMAINS", text)
    if m:
        r["n_domains"] = int(m.group(1))
    for m in re.finditer(r"RESIDUE NUMBERS:\s*(.+)\nSIZE:\s*(\d+)\nBACKBONE RMSD ON THIS DOMAIN:\s*([\d.]+)A", text):
        r["domains"].append({"residues": nums(m.group(1)), "size": int(m.group(2)), "rmsd_A": float(m.group(3))})
    for key, pat in (("angle_deg", r"ANGLE OF ROTATION:\s*([-\d.]+)"), ("ratio", r"RATIO INTERDOMAIN TO INTRADOMAIN DISPLACEMENT:\s*([-\d.]+)"),
                     ("translation_A", r"TRANSLATION ALONG AXIS:\s*([-\d.]+)")):
        m = re.search(pat, text)
        if m:
            r[key] = float(m.group(1))
    m = re.search(r"BENDING RESIDUES:\s*\t\s*(.+)", text)
    if m:
        r["bending"] = nums(m.group(1))
    return r


def run_dyndom(theta, window, tag):
    work = Path("/tmp/dyndom-" + tag); shutil.rmtree(work, ignore_errors=True); (work / "data").mkdir(parents=True)
    shutil.copy(locate("ref.pdb"), work / "data/ref.pdb"); shutil.copy(locate(f"mov_t{theta}.pdb"), work / "data/mov.pdb")
    (work / "data/command.txt").write_text("input_path=data\noutput_path=output\nfilename1=ref\nchain1id=A\nfilename2=mov\nchain2id=A\n")
    (work / "data/param.txt").write_text(f"window={window}\ndomain=20\nratio=1.0\natoms=backbone\nk_means_n_init=10\nk_means_max_iter=500\n")
    t0 = time.time()
    p = subprocess.run([sys.executable, DD], cwd=work, capture_output=True, text=True)
    wall = time.time() - t0
    (OUT / f"{tag}.stdout.log").write_text(p.stdout + "\n--- stderr ---\n" + p.stderr[-2000:])
    res = {"tag": tag, "theta_deg": theta, "window": window, "tool_returncode": p.returncode, "wall_s": round(wall, 3),
           "tool_error": (p.stderr.strip().splitlines() or [""])[-1] if p.returncode else ""}
    info = list(work.glob("output/*/*.info"))
    if info:
        shutil.copy(info[0], OUT / f"{tag}.info"); res.update(parse_info(info[0].read_text()))
    else:
        res.update({"n_domains": 0, "domains": [], "angle_deg": None, "ratio": None, "translation_A": None, "bending": []})
    for pat, suffix in (("output/*/ref_A_mov_A.pdb", "superposed.pdb"), ("output/*/ref_rot_vecs.pdb", "rotvecs.pdb"), ("output/*/*.pml", "pml")):
        f = list(work.glob(pat))
        if f:
            shutil.copy(f[0], OUT / f"{tag}.{suffix}")
    shutil.rmtree(work, ignore_errors=True)
    return res


def branch(name):
    pre = "base_" if name == "baseline" else ""
    out = [run_dyndom(t, w, f"{pre}t{t}_w{w}") for t, w in TAGS[name]]
    (OUT / f"{name}.json").write_text(json.dumps({"branch": name, "runs": out, "peak_rss_mib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024}, indent=2, sort_keys=True) + "\n")
    for r in out:
        print(r["tag"], "rc", r["tool_returncode"], "domains", r["n_domains"], "angle", r["angle_deg"])


def load(name):
    return json.load(open(locate(name + ".json")))


def validate():
    base_r = load("baseline")["runs"][0]; sweep = load("sweep")["runs"]; null = load("null")["runs"]
    lo, hi = HINGE[0] - 5, HINGE[1] + 5
    ok_sizes = base_r["n_domains"] == 2 and all(d["size"] >= 20 for d in base_r["domains"])
    ok_angle = base_r["angle_deg"] is not None and abs(base_r["angle_deg"] - 45.0) <= 5.0
    ok_hinge = bool(base_r["bending"]) and all(lo <= x <= hi for x in base_r["bending"])
    c1 = ok_sizes and ok_angle and ok_hinge
    c2_parts = {}
    for w in (5, 7):
        rs = sorted([r for r in sweep if r["window"] == w], key=lambda r: r["theta_deg"])
        angles = [r["angle_deg"] for r in rs]
        mono = all(a is not None for a in angles) and all(angles[i] < angles[i + 1] for i in range(len(angles) - 1))
        within = all(a is not None and abs(a - r["theta_deg"]) <= 6.0 for a, r in zip(angles, rs))
        two = all(r["n_domains"] == 2 for r in rs)
        c2_parts[f"window{w}"] = {"angles_deg": angles, "monotonic": mono, "within_6deg": within, "two_domains_each": two}
    c2 = all(v["monotonic"] and v["within_6deg"] and v["two_domains_each"] for v in c2_parts.values())
    c3_parts = {r["tag"]: {"n_domains": r["n_domains"], "valid_hinge_pairs": 0 if r["n_domains"] < 2 else r["n_domains"] - 1, "tool_returncode": r["tool_returncode"],
                           "tool_error": r["tool_error"]} for r in null}
    c3 = all(v["valid_hinge_pairs"] == 0 for v in c3_parts.values())
    rows = []
    for r in [base_r] + sweep + null:
        rows.append([r["tag"], r["theta_deg"], r["window"], r["tool_returncode"], r["n_domains"], ";".join(str(d["size"]) for d in r["domains"]),
                     "" if r["angle_deg"] is None else r["angle_deg"], "" if r["angle_deg"] is None else round(r["angle_deg"] - r["theta_deg"], 3),
                     "" if r["ratio"] is None else r["ratio"], "" if r["translation_A"] is None else r["translation_A"],
                     min(r["bending"]) if r["bending"] else "", max(r["bending"]) if r["bending"] else "", len(r["bending"]),
                     ";".join(str(d["rmsd_A"]) for d in r["domains"]), r["wall_s"]])
    with open(OUT / "metrics.csv", "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n")
        w.writerow(["case", "theta_true_deg", "window", "tool_returncode", "n_domains", "domain_sizes", "angle_recovered_deg", "angle_error_deg", "ratio_inter_intra",
                    "translation_A", "bending_min", "bending_max", "n_bending", "domain_rmsd_A", "wall_s"]); w.writerows(rows)
    info_ok = all((OUT / f"{r['tag']}.info").is_file() and (OUT / f"{r['tag']}.info").stat().st_size > 0 for r in [base_r] + sweep)
    rep = {"synthetic": True, "seed": SEED, "tool_commit": "86f76762216921c914fbc4b682a3ab710f107ce8",
           "C1_baseline": {"pass": bool(c1), "domains_ok": bool(ok_sizes), "angle_ok": bool(ok_angle), "hinge_within_5_residues": bool(ok_hinge), "run": base_r},
           "C2_sweep": {"pass": bool(c2), "parts": c2_parts}, "C3_null": {"pass": bool(c3), "parts": c3_parts},
           "info_reports_present": bool(info_ok), "peak_rss_mib": {n: load(n)["peak_rss_mib"] for n in ("baseline", "sweep", "null")}}
    (OUT / "validation_report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"C1": c1, "C2": c2, "C3": c3}))


def ca_from_pdb(path):
    models, cur = [], None
    for line in open(path):
        if line.startswith("MODEL"):
            cur = {}; models.append(cur)
        elif line.startswith("ATOM") and line[12:16].strip() == "CA":
            if cur is None:
                cur = {}; models.append(cur)
            cur[int(line[22:26])] = (float(line[30:38]), float(line[38:46]), float(line[46:54]))
    return models


def rotvec_mag(path):
    out = {}
    for line in open(path):
        if line.startswith("ATOM"):
            out[int(line[22:26])] = float(np.linalg.norm([float(line[30:38]), float(line[38:46]), float(line[46:54])]))
    return out


def render():
    import matplotlib.pyplot as plt
    rep = json.load(open(locate("validation_report.json")))
    sweep = load("sweep")["runs"]; null = load("null")["runs"]; base_r = load("baseline")["runs"][0]
    # Fig 1: structural projection
    sup = locate("t45_w5.superposed.pdb"); models = ca_from_pdb(sup)
    dom = {}
    for k, d in enumerate(base_r["domains"]):
        for r_ in d["residues"]:
            dom[r_] = k
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.8))
    cols = ["#4477aa", "#ee6677"]
    for a, (i, j), lab in zip(ax, ((0, 2), (0, 1)), ("x-z projection", "x-y projection")):
        for mi, (m, ls) in enumerate(zip(models[:2], ("-", "--"))):
            ks = sorted(m)
            for k0, k1 in zip(ks, ks[1:]):
                c = "#228833" if k0 in base_r["bending"] and k1 in base_r["bending"] else cols[dom.get(k0, 0) if dom.get(k0) is not None else 0]
                a.plot([m[k0][i], m[k1][i]], [m[k0][j], m[k1][j]], ls, color=c, lw=2 if mi == 0 else 1.2, alpha=1 if mi == 0 else 0.7)
        a.set_title(f"CA trace, ref (solid) vs fitted moved (dashed): {lab}"); a.set_aspect("equal"); a.set_xlabel("Å"); a.set_ylabel("Å")
    fig.suptitle("Synthetic 120-residue conformers, theta = 45 deg: domains blue/red, bending residues green"); fig.tight_layout()
    fig.savefig(OUT / "fig1_domain_hinge_projection.png", dpi=130); plt.close(fig)
    # Fig 2: sweep
    fig, a = plt.subplots(figsize=(6, 5))
    for w, mk in ((5, "o"), (7, "s")):
        rs = sorted([r for r in sweep if r["window"] == w], key=lambda r: r["theta_deg"])
        a.plot([r["theta_deg"] for r in rs], [np.nan if r["angle_deg"] is None else r["angle_deg"] for r in rs], mk + "-", label=f"window={w}")
    a.plot([20, 70], [20, 70], "k:", label="ideal"); a.fill_between([20, 70], [14, 64], [26, 76], color="gray", alpha=0.15, label="±6° tolerance")
    a.set_xlabel("true hinge angle (deg)"); a.set_ylabel("recovered angle (deg)"); a.set_title("Angle sweep (synthetic data)"); a.legend(); fig.tight_layout()
    fig.savefig(OUT / "fig2_angle_and_window_sweep.png", dpi=130); plt.close(fig)
    # Fig 3: rotation-vector magnitude per residue, null vs hinged
    fig, a = plt.subplots(figsize=(9, 4.8))
    for th in (0, 25, 45, 65):
        try:
            mag = rotvec_mag(locate(f"t{th}_w5.rotvecs.pdb")); ks = sorted(mag)
            a.plot(ks, [mag[k] for k in ks], label=f"theta={th} deg" + (" (rigid null)" if th == 0 else ""))
        except SystemExit:
            pass
    a.axvspan(HINGE[0], HINGE[1], color="green", alpha=0.12, label="true hinge 56-65")
    a.set_xlabel("residue"); a.set_ylabel("rotation-vector magnitude (tool units, window=5)"); a.set_title("Per-residue local rotation: hinged conformers vs rigid null"); a.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "fig3_null_control_summary.png", dpi=130); plt.close(fig)
    pngs = ["fig1_domain_hinge_projection.png", "fig2_angle_and_window_sweep.png", "fig3_null_control_summary.png"]
    rep["pngs_present"] = all((OUT / p).is_file() and (OUT / p).stat().st_size > 0 for p in pngs)
    rep["C4_artifacts"] = bool(rep["pngs_present"] and rep["info_reports_present"] and (OUT / "metrics.csv").stat().st_size > 0)
    (OUT / "validation_report.json").write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n")
    names = ["ground_truth.json", "ref.pdb"] + [f"mov_t{t}.pdb" for t in THETAS] + ["metrics.csv", "validation_report.json", "baseline.json", "sweep.json", "null.json"]
    for r in [base_r] + sweep + null:
        for suf in ("info", "stdout.log", "superposed.pdb", "rotvecs.pdb", "pml"):
            if (OUT / f"{r['tag']}.{suf}").is_file() and f"{r['tag']}.{suf}" not in names:
                names.append(f"{r['tag']}.{suf}")
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as b:
        for n in names:
            p = locate(n); info = b.gettarinfo(str(p), arcname=n); info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            b.addfile(info, open(p, "rb"))
    print("rendered", rep["C4_artifacts"])


if __name__ == "__main__":
    c = sys.argv[1]
    {"generate": generate, "baseline": lambda: branch("baseline"), "sweep": lambda: branch("sweep"), "nullctl": lambda: branch("null"), "validate": validate, "render": render}[c]()
