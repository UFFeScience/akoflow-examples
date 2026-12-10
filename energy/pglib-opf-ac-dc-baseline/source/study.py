#!/usr/bin/env python3
"""Independent audit of PGLib-OPF IEEE 14/30 AC and DC solutions computed by PowerModels.jl."""
import csv, hashlib, json, math, os, re, sys, tarfile
from pathlib import Path
import numpy as np

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
DATA = Path(os.environ.get("PGLIB_DATA", "/opt/data"))
CASES = {"case14_ieee": {"sha256": "bd5c568621de65e4b0922317010868bc7fa94173807faa10ea8fdbbe77c28106", "buses": 14, "branches": 20,
                         "published": {"dc": 2051.5, "ac": 2178.1}},
         "case30_ieee": {"sha256": "cae3290639d989731d32428aacf30c0b918bc91db73bc54791f3aa62d3f76c70", "buses": 30, "branches": 41,
                         "published": {"dc": 7472.8, "ac": 8208.5}}}
FORMS = ("ac", "dc")
TOL_PU, TOL_COST, TOL_OBJ = 1e-5, 1e-4, 1e-3
BUNDLE = ("case-manifest.json", "audit.json", "comparison.csv", "residuals.csv", "objectives.csv", "timing-breakdown.csv", "validation-report.json",
          "solution-case14_ieee-ac.json", "solution-case14_ieee-dc.json", "solution-case30_ieee-ac.json", "solution-case30_ieee-dc.json")


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def exists(name):
    try:
        locate(name); return True
    except SystemExit:
        return False


def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def load(name):
    return json.loads(locate(name).read_text())


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(header); w.writerows(rows)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parse_case(case):
    text = (DATA / f"pglib_opf_{case}.m").read_text()
    text = "\n".join(line.split("%")[0] for line in text.splitlines())
    base = float(re.search(r"mpc\.baseMVA\s*=\s*([-\d.eE+]+)", text).group(1))
    def mat(name):
        m = re.search(r"mpc\." + name + r"\s*=\s*\[(.*?)\];", text, re.S)
        return [[float(v) for v in row.replace(";", " ").split()] for row in m.group(1).strip().split("\n") if row.strip()]
    return {"base": base, "bus": np.array(mat("bus")), "gen": np.array(mat("gen")), "branch": np.array(mat("branch")),
            "gencost": mat("gencost")}


def validate():
    rows = {}
    for case, spec in CASES.items():
        path = DATA / f"pglib_opf_{case}.m"
        net = parse_case(case)
        got = sha256(path)
        costs = net["gencost"]
        rows[case] = {"sha256": got, "sha256_matches_issue": got == spec["sha256"], "base_mva": net["base"],
                      "buses": len(net["bus"]), "branches": len(net["branch"]), "generators": len(net["gen"]),
                      "dimensions_match_issue": len(net["bus"]) == spec["buses"] and len(net["branch"]) == spec["branches"],
                      "active_branches": int((net["branch"][:, 10] == 1).sum()), "active_generators": int((net["gen"][:, 7] == 1).sum()),
                      "cost_models": sorted({int(c[0]) for c in costs}), "cost_terms": sorted({int(c[3]) for c in costs}),
                      "branches_with_rate_a": int((net["branch"][:, 5] > 0).sum()),
                      "branches_with_tap_or_shift": int(((net["branch"][:, 8] != 0) | (net["branch"][:, 9] != 0)).sum()),
                      "published_cost_usd_per_h": spec["published"]}
    dump("case-manifest.json", rows)
    if not all(r["sha256_matches_issue"] and r["dimensions_match_issue"] for r in rows.values()):
        raise SystemExit("case manifest does not match the issue")
    print("validated", {c: (r["buses"], r["branches"]) for c, r in rows.items()})


# ------------------------------------------------------------------ independent physics
def branch_params(net):
    br = net["branch"]
    f, t = br[:, 0].astype(int), br[:, 1].astype(int)
    tap = np.where(br[:, 8] == 0, 1.0, br[:, 8])
    shift = np.deg2rad(br[:, 9])
    y = 1.0 / (br[:, 2] + 1j * br[:, 3])
    ytt = y + 1j * br[:, 4] / 2
    yff = ytt / tap ** 2
    yft = -y / (tap * np.exp(-1j * shift))
    ytf = -y / (tap * np.exp(1j * shift))
    return f, t, yff, yft, ytf, ytt, tap, shift


def check_ac(net, sol, base):
    bus_ids = net["bus"][:, 0].astype(int)
    vm = np.array([sol["bus"][str(b)]["vm"] for b in bus_ids])
    va = np.array([sol["bus"][str(b)]["va"] for b in bus_ids])
    idx = {b: i for i, b in enumerate(bus_ids)}
    V = vm * np.exp(1j * va)
    f, t, yff, yft, ytf, ytt, tap, shift = branch_params(net)
    fi, ti = np.array([idx[b] for b in f]), np.array([idx[b] for b in t])
    If = yff * V[fi] + yft * V[ti]; It = ytf * V[fi] + ytt * V[ti]
    Sf, St = V[fi] * np.conj(If), V[ti] * np.conj(It)
    S_inj = np.zeros(len(bus_ids), dtype=complex)
    for gi, g in enumerate(net["gen"]):
        if g[7] == 1:
            s = sol["gen"][str(gi + 1)]; S_inj[idx[int(g[0])]] += s["pg"] + 1j * s["qg"]
    S_inj -= (net["bus"][:, 2] + 1j * net["bus"][:, 3]) / base
    S_inj -= np.abs(V) ** 2 * np.conj((net["bus"][:, 4] + 1j * net["bus"][:, 5]) / base)
    out = np.zeros(len(bus_ids), dtype=complex)
    np.add.at(out, fi, Sf); np.add.at(out, ti, St)
    resid = S_inj - out
    viol = []
    viol.append(("vm", float(max(0, (net["bus"][:, 12] - vm).max(), (vm - net["bus"][:, 11]).max()))))
    pgl, qgl = [], []
    for gi, g in enumerate(net["gen"]):
        s = sol["gen"][str(gi + 1)]
        pgl.append(max(0, g[9] / base - s["pg"], s["pg"] - g[8] / base)); qgl.append(max(0, g[4] / base - s["qg"], s["qg"] - g[3] / base))
    viol += [("pg", float(max(pgl))), ("qg", float(max(qgl)))]
    rate = net["branch"][:, 5] / base
    th = np.where(rate > 0, np.maximum(np.abs(Sf), np.abs(St)) - rate, 0)
    viol.append(("thermal", float(max(0, th.max()))))
    dang = va[fi] - va[ti]
    viol.append(("angle_diff", float(max(0, (np.deg2rad(net["branch"][:, 11]) - dang).max(), (dang - np.deg2rad(net["branch"][:, 12])).max()))))
    ref = [idx[int(b)] for b in net["bus"][net["bus"][:, 1] == 3][:, 0]]
    viol.append(("reference_angle", float(max(abs(va[i]) for i in ref))))
    rep = {"max_p_residual": float(np.abs(resid.real).max()), "max_q_residual": float(np.abs(resid.imag).max()),
           "worst_bus_p": int(bus_ids[int(np.abs(resid.real).argmax())]), "bounds": dict(viol)}
    # solver-reported flows vs independent reconstruction
    if "branch" in sol and "pf" in next(iter(sol["branch"].values())):
        diff = max(abs(sol["branch"][str(k + 1)]["pf"] - Sf[k].real) for k in range(len(f)))
        rep["max_flow_difference_vs_solver"] = float(diff)
    return rep


def check_dc(net, sol, base):
    bus_ids = net["bus"][:, 0].astype(int)
    va = np.array([sol["bus"][str(b)]["va"] for b in bus_ids])
    idx = {b: i for i, b in enumerate(bus_ids)}
    br = net["branch"]
    fi = np.array([idx[int(b)] for b in br[:, 0]]); ti = np.array([idx[int(b)] for b in br[:, 1]])
    shift = np.deg2rad(br[:, 9])
    b = -br[:, 3] / (br[:, 2] ** 2 + br[:, 3] ** 2)  # PowerModels DC: p_ft = -b * (theta_f - theta_t - shift)
    p_ft = -b * (va[fi] - va[ti] - shift)
    inj = np.zeros(len(bus_ids))
    for gi, g in enumerate(net["gen"]):
        if g[7] == 1:
            inj[idx[int(g[0])]] += sol["gen"][str(gi + 1)]["pg"]
    inj -= net["bus"][:, 2] / base + net["bus"][:, 4] / base  # load and shunt conductance at 1 p.u.
    out = np.zeros(len(bus_ids)); np.add.at(out, fi, p_ft); np.add.at(out, ti, -p_ft)
    resid = inj - out
    pgl = [max(0, g[9] / base - sol["gen"][str(i + 1)]["pg"], sol["gen"][str(i + 1)]["pg"] - g[8] / base) for i, g in enumerate(net["gen"])]
    rate = br[:, 5] / base
    th = np.where(rate > 0, np.abs(p_ft) - rate, 0)
    dang = va[fi] - va[ti]
    ref = [idx[int(x)] for x in net["bus"][net["bus"][:, 1] == 3][:, 0]]
    rep = {"max_p_residual": float(np.abs(resid).max()), "max_q_residual": 0.0, "worst_bus_p": int(bus_ids[int(np.abs(resid).argmax())]),
           "bounds": {"pg": float(max(pgl)), "thermal": float(max(0, th.max())),
                      "angle_diff": float(max(0, (np.deg2rad(br[:, 11]) - dang).max(), (dang - np.deg2rad(br[:, 12])).max())),
                      "reference_angle": float(max(abs(va[i]) for i in ref))}}
    if "branch" in sol and "pf" in next(iter(sol["branch"].values())):
        rep["max_flow_difference_vs_solver"] = float(max(abs(sol["branch"][str(k + 1)]["pf"] - p_ft[k]) for k in range(len(p_ft))))
    return rep


def recompute_cost(net, sol, base):
    total = 0.0
    for gi, g in enumerate(net["gen"]):
        if g[7] != 1:
            continue
        pg = sol["gen"][str(gi + 1)]["pg"] * base
        coeffs = net["gencost"][gi][4:]
        total += sum(c * pg ** (len(coeffs) - 1 - k) for k, c in enumerate(coeffs))
    return total


def audit():
    rows, comp, res_rows, detail = [], [], [], {}
    for case, spec in CASES.items():
        net = parse_case(case)
        for form in FORMS:
            sol = load(f"solution-{case}-{form}.json")
            s, base = sol["solution"], sol["base_mva"]
            rep = (check_ac if form == "ac" else check_dc)(net, s, base)
            cost = recompute_cost(net, s, base)
            rep.update({"solver_objective": sol["objective"], "recomputed_cost": cost,
                        "cost_relative_difference": abs(cost - sol["objective"]) / abs(sol["objective"]),
                        "termination": sol["termination_status"],
                        "published": spec["published"][form],
                        "published_relative_difference": abs(sol["objective"] - spec["published"][form]) / spec["published"][form],
                        "max_bound_violation": max(rep["bounds"].values())})
            detail[f"{case}-{form}"] = rep
            comp.append([case, form, sol["termination_status"], f"{sol['objective']:.4f}", spec["published"][form],
                         f"{rep['published_relative_difference']:.2e}", f"{cost:.4f}", f"{rep['cost_relative_difference']:.2e}"])
            res_rows.append([case, form, f"{rep['max_p_residual']:.3e}", f"{rep['max_q_residual']:.3e}", f"{rep['max_bound_violation']:.3e}",
                             f"{rep.get('max_flow_difference_vs_solver', float('nan')):.3e}"])
        # checker sensitivity: perturb one generator dispatch of the stored AC solution
        sol = load(f"solution-{case}-ac.json"); s = json.loads(json.dumps(sol["solution"]))
        s["gen"]["1"]["pg"] += 0.01
        pert = check_ac(net, s, sol["base_mva"])
        gbus = int(net["gen"][0][0])
        detail[f"{case}-perturbation"] = {"injected_pg_p_u": 0.01, "generator_bus": gbus, "detected": pert["max_p_residual"] > TOL_PU,
                                          "max_p_residual": pert["max_p_residual"], "worst_bus_p": pert["worst_bus_p"],
                                          "affected_bus_flagged": pert["worst_bus_p"] == gbus}
    dump("audit.json", detail)
    write_csv("comparison.csv", ["case", "formulation", "termination", "objective_usd_per_h", "published_usd_per_h", "relative_difference_to_published", "recomputed_cost", "cost_relative_difference"], comp)
    write_csv("residuals.csv", ["case", "formulation", "max_p_residual_pu", "max_q_residual_pu", "max_bound_violation_pu", "max_flow_difference_vs_solver_pu"], res_rows)
    print(json.dumps({k: round(v.get("max_p_residual", 0), 9) for k, v in detail.items() if "max_p_residual" in v}))


def aggregate():
    man, aud = load("case-manifest.json"), load("audit.json")
    runs = {k: load(f"solution-{k.rsplit('-', 1)[0]}-{k.rsplit('-', 1)[1]}.json") for k in aud if not k.endswith("perturbation")}
    cells = {k: v for k, v in aud.items() if not k.endswith("perturbation")}
    checks = {
        "1_manifests_match_issue": all(m["sha256_matches_issue"] and m["dimensions_match_issue"] for m in man.values()),
        "2_valid_solver_termination": all(r["termination_status"] == "LOCALLY_SOLVED" for r in runs.values()),
        "3_residuals_and_bounds_1e-5": all(v["max_p_residual"] <= TOL_PU and v["max_q_residual"] <= TOL_PU and v["max_bound_violation"] <= TOL_PU for v in cells.values()),
        "4_recomputed_cost_1e-4": all(v["cost_relative_difference"] <= TOL_COST for v in cells.values()),
        "5_objectives_within_0.1pct_of_published": all(v["published_relative_difference"] <= TOL_OBJ for v in cells.values()),
        "6_checker_detects_perturbation": all(v["detected"] and v["affected_bus_flagged"] for k, v in aud.items() if k.endswith("perturbation")),
    }
    report = {"checks": checks, "objectives_usd_per_h": {k: runs[k]["objective"] for k in runs},
              "published_usd_per_h": {k: cells[k]["published"] for k in cells},
              "relative_difference_to_published": {k: cells[k]["published_relative_difference"] for k in cells},
              "timings_s": {k: {"package_load": r["seconds_package_load"], "first_solve_with_compilation": r["seconds_first_solve_with_compilation"],
                                "warm_solve": r["seconds_warm_solve"]} for k, r in runs.items()},
              "versions": next(iter(runs.values()))["versions"],
              "python_numpy": np.__version__,
              "result_sha256": {n: sha256(locate(n)) for n in BUNDLE if n in ("case-manifest.json", "audit.json", "comparison.csv", "residuals.csv") and exists(n)}}
    write_csv("objectives.csv", ["case", "formulation", "objective_usd_per_h_full_precision"],
              [[k.rsplit("-", 1)[0], k.rsplit("-", 1)[1], repr(runs[k]["objective"])] for k in sorted(runs)])
    write_csv("timing-breakdown.csv", ["case", "formulation", "package_load_s", "first_solve_with_compilation_s", "warm_solve_s", "solver_reported_solve_time_s"],
              [[k.rsplit("-", 1)[0], k.rsplit("-", 1)[1], f"{runs[k]['seconds_package_load']:.3f}", f"{runs[k]['seconds_first_solve_with_compilation']:.3f}",
                f"{runs[k]['seconds_warm_solve']:.4f}", f"{runs[k]['solver_reported_solve_time_s']:.4f}"] for k in sorted(runs)])
    dump("validation-report.json", report)
    print(json.dumps(checks))


def render():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rep, aud = load("validation-report.json"), load("audit.json")
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    for a, case in zip(ax, CASES):
        vals = [rep["objectives_usd_per_h"][f"{case}-{f}"] for f in FORMS]
        pub = [CASES[case]["published"][f] for f in FORMS]
        x = np.arange(2)
        a.bar(x - 0.18, vals, 0.36, label="computed", color="#3b6ea8"); a.bar(x + 0.18, pub, 0.36, label="published", color="#e0a030")
        a.set_xticks(x, ["AC", "DC"]); a.set_title(case.replace("_", " ")); a.set_ylabel("cost ($/h)"); a.legend()
    fig.tight_layout(); fig.savefig(OUT / "objective-comparison.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4))
    keys = [k for k in aud if not k.endswith("perturbation")]
    ax.bar(range(len(keys)), [max(aud[k]["max_p_residual"], 1e-16) for k in keys], color="#2e8b57")
    ax.axhline(TOL_PU, color="#b5442e", ls="--", label="1e-5 p.u. limit"); ax.set_yscale("log")
    ax.set_xticks(range(len(keys)), [k.replace("_ieee", "") for k in keys], rotation=20); ax.set_ylabel("max active-power residual (p.u.)")
    ax.legend(); fig.tight_layout(); fig.savefig(OUT / "balance-residuals.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 4))
    keys = [k for k in rep["timings_s"]]
    first = [rep["timings_s"][k]["first_solve_with_compilation"] for k in keys]
    warm = [rep["timings_s"][k]["warm_solve"] for k in keys]
    load_t = [rep["timings_s"][k]["package_load"] for k in keys]
    x = np.arange(len(keys))
    ax.bar(x - 0.27, load_t, 0.27, label="package load", color="#999999"); ax.bar(x, first, 0.27, label="first solve (compilation)", color="#b5442e")
    ax.bar(x + 0.27, warm, 0.27, label="warm solve", color="#3b6ea8"); ax.set_yscale("log")
    ax.set_xticks(x, [k.replace("_ieee", "") for k in keys], rotation=20); ax.set_ylabel("seconds"); ax.legend()
    ax.set_title("Where the time goes inside each Julia branch")
    fig.tight_layout(); fig.savefig(OUT / "compile-vs-solve-time.png", dpi=150); plt.close(fig)
    # network figure: IEEE 14 DC flow from the solver solution on a circle layout
    net = parse_case("case14_ieee"); sol = load("solution-case14_ieee-dc.json")["solution"]
    ids = net["bus"][:, 0].astype(int); n = len(ids)
    pos = {b: (math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i, b in enumerate(ids)}
    fig, ax = plt.subplots(figsize=(6.5, 6.5))
    for k, row in enumerate(net["branch"]):
        f, t = int(row[0]), int(row[1]); p = sol["branch"][str(k + 1)]["pf"] * 100
        ax.plot([pos[f][0], pos[t][0]], [pos[f][1], pos[t][1]], color="#3b6ea8", lw=1 + abs(p) / 25, alpha=0.7)
    for b in ids:
        gen = any(int(g[0]) == b for g in net["gen"])
        ax.scatter(*pos[b], s=260, color="#e0a030" if gen else "#cccccc", zorder=3, edgecolor="k"); ax.text(*pos[b], str(b), ha="center", va="center", fontsize=8, zorder=4)
    ax.set_title("IEEE 14-bus network, DC OPF branch flows\n(line width proportional to |MW|; amber = generator bus)"); ax.axis("off")
    fig.tight_layout(); fig.savefig(OUT / "ieee14-dc-flows.png", dpi=150); plt.close(fig)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name); info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            with open(locate(name), "rb") as h:
                bundle.addfile(info, h)
    print("rendered", rep["checks"])


if __name__ == "__main__":
    {"validate": validate, "audit": audit, "aggregate": aggregate, "render": render}[sys.argv[1]]()
