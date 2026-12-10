#!/usr/bin/env python
"""Time-explicit LCA with bw_timex on a synthetic product system (all data generated in-workflow)."""
import csv
import hashlib
import json
import os
import sys
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
START = datetime(2020, 1, 1)
EF_HIGH = 0.8      # kg CO2 / kWh, 2020 grid
EF_LOW = 0.1       # kg CO2 / kWh, decarbonised grid
USE_YEARS = 10     # use phase 2020..2029
KWH_TOTAL = 100.0  # total electricity over the use phase
DIRECT_CO2 = 5.0   # kg CO2 emitted directly by the foreground process
TRANSITIONS = (2025, 2035, 2045)
HORIZON = 100
BUNDLE = ("spec.json", "dynamic-lca.json", "horizon-sweep.json", "static-null.json", "validation-report.json",
          "dynamic-inventory.csv", "rf-curve.csv", "timex-lca-summary.csv", "horizon-sweep.csv", "lci-specification.csv")


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def load(name):
    return json.loads(locate(name).read_text())


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def r(x, n=10):
    return round(float(x), n)


def ef_at(year, points):
    """Analytical grid factor at `year` for background snapshots [(year, ef), ...] (linear in time)."""
    pts = sorted(points)
    if year <= pts[0][0]:
        return pts[0][1]
    for (y0, e0), (y1, e1) in zip(pts, pts[1:]):
        if y0 <= year <= y1:
            return e0 + (e1 - e0) * (year - y0) / (y1 - y0)
    return pts[-1][1]


def analytic_total(points, td_on):
    if not td_on:
        return DIRECT_CO2 + KWH_TOTAL * ef_at(2020, points)
    return DIRECT_CO2 + sum(KWH_TOTAL / USE_YEARS * ef_at(2020 + i, points) for i in range(USE_YEARS))


# ---------------------------------------------------------------- Brightway helpers
def new_project(tag):
    os.environ["BRIGHTWAY2_DIR"] = tempfile.mkdtemp(prefix="bw-" + tag + "-")  # isolated SQLite per branch
    import bw2data as bd
    bd.projects.set_current(tag)
    bd.Database("biosphere3").write({("biosphere3", "co2"): {
        "name": "Carbon dioxide, fossil", "categories": ("air",), "type": "emission",
        "CAS number": "000124-38-9", "unit": "kilogram"}})
    bd.Method(("GWP", "synthetic")).register()
    bd.Method(("GWP", "synthetic")).write([(("biosphere3", "co2"), 1.0)])
    return bd


def add_background(bd, name, year, ef):
    from bw_timex.database_metadata import set_database_metadata
    bd.Database(name).write({(name, "elec"): {
        "name": "electricity", "reference product": "electricity", "unit": "kWh", "location": "GLO",
        "exchanges": [{"input": (name, "elec"), "amount": 1, "type": "production"},
                      {"input": ("biosphere3", "co2"), "amount": ef, "type": "biosphere"}]}})
    set_database_metadata(name, representative_time=datetime(year, 1, 1))


def add_foreground(bd, name, supplier, td_on):
    import numpy as np
    from bw_temporalis import TemporalDistribution
    from bw_timex.database_metadata import set_database_metadata
    exchange = {"input": (supplier, "elec"), "amount": KWH_TOTAL, "type": "technosphere"}
    if td_on:
        exchange["temporal_distribution"] = TemporalDistribution(
            date=np.arange(0, USE_YEARS, dtype="timedelta64[Y]").astype("timedelta64[s]"),
            amount=np.full(USE_YEARS, 1.0 / USE_YEARS))
    bd.Database(name).write({(name, "prod"): {
        "name": "product", "reference product": "product", "unit": "unit", "location": "GLO",
        "exchanges": [{"input": (name, "prod"), "amount": 1, "type": "production"}, exchange,
                      {"input": ("biosphere3", "co2"), "amount": DIRECT_CO2, "type": "biosphere"}]}})
    set_database_metadata(name, representative_time="dynamic")
    return (name, "prod")


def static_score(bd, fg_key):
    import bw2calc as bc
    lca = bc.LCA({fg_key: 1}, ("GWP", "synthetic"))
    lca.lci()
    lca.lcia()
    return float(lca.score)


def timex(fg_key, rf=False):
    from bw_timex import TimexLCA
    t = TimexLCA({fg_key: 1}, ("GWP", "synthetic"), use_global_lci_cache=False)
    t.build_timeline(starting_datetime=START)
    t.lci()
    t.static_lcia()
    t.dynamic_lcia(metric="GWP", time_horizon=HORIZON)
    result = {"dynamic_score": float(t.dynamic_score), "timex_static_score": float(t.static_score)}
    inv = t.dynamic_inventory_df
    result["inventory"] = [[d.strftime("%Y-%m-%d"), float(a)] for d, a in
                           inv.groupby("date")["amount"].sum().sort_index().items()]
    result["inventory_total"] = float(inv["amount"].sum())
    if rf:
        t.dynamic_lcia(metric="radiative_forcing", time_horizon=HORIZON)
        df = t.characterized_inventory
        series = df.groupby("date")["amount"].sum().sort_index()
        result["rf"] = [[d.strftime("%Y-%m-%d"), float(a)] for d, a in series.items()]
        result["rf_sum_daily_samples_w_m2"] = float(series.sum())
    return result


def scenario(tag, points, td_on, rf=False):
    """Timex score for a decarbonisation path given as snapshots [(year, ef)]."""
    bd = new_project(tag)
    for year, ef in points:
        add_background(bd, f"bg{year}", year, ef)
    fg = add_foreground(bd, "fg", f"bg{points[0][0]}", td_on)
    out = timex(fg, rf)
    out["analytic_total"] = analytic_total(points, td_on)
    out["inventory_residual"] = abs(out["inventory_total"] - out["analytic_total"])
    return out, bd


# ---------------------------------------------------------------- activities
def generate():
    spec = {"seed_free": True, "synthetic": True, "start": "2020-01-01", "ef_high_kg_per_kwh": EF_HIGH,
            "ef_low_kg_per_kwh": EF_LOW, "use_years": USE_YEARS, "kwh_total": KWH_TOTAL,
            "direct_co2_kg": DIRECT_CO2, "transition_years": list(TRANSITIONS), "horizon_years": HORIZON,
            "bw_timex": "1.4.1", "metric": "GWP (CO2 = 1 kg CO2-eq per kg)"}
    dump("spec.json", spec)
    rows = [["foreground", "product", "direct CO2", DIRECT_CO2, "kg CO2", "t=0", "synthetic"],
            ["foreground", "product", "electricity", KWH_TOTAL, "kWh", f"uniform over {USE_YEARS} years", "synthetic"],
            ["background", "bg2020", "CO2 per kWh", EF_HIGH, "kg CO2/kWh", "2020 snapshot", "synthetic"],
            ["background", "bg2040", "CO2 per kWh", EF_LOW, "kg CO2/kWh", "2040 snapshot", "synthetic"]]
    for year in TRANSITIONS:
        rows.append(["background", f"sweep path {year}", "CO2 per kWh", f"{EF_HIGH}->{EF_LOW}",
                     "kg CO2/kWh", f"linear 2020..{year}, flat afterwards (snapshots 2020, {year}, 2050)", "synthetic"])
    write_csv("lci-specification.csv", ["layer", "dataset", "flow", "amount", "unit", "timing", "data"], rows)
    print("spec written")


def dynamic_lca():
    points = [(2020, EF_HIGH), (2040, EF_LOW)]
    res, _ = scenario("dyn", points, True, rf=True)
    for label, ef_year in (("static_2020", 2020), ("static_2040", 2040)):
        bd = new_project("st" + str(ef_year))
        add_background(bd, f"bg{ef_year}", ef_year, EF_HIGH if ef_year == 2020 else EF_LOW)
        res[label] = static_score(bd, add_foreground(bd, "fgs", f"bg{ef_year}", False))
    write_csv("dynamic-inventory.csv", ["date", "co2_kg"], [[d, r(a)] for d, a in res.pop("inventory")])
    write_csv("rf-curve.csv", ["date", "radiative_forcing_w_m2"], [[d, f"{a:.6e}"] for d, a in res.pop("rf")])
    dump("dynamic-lca.json", {k: (r(v) if isinstance(v, float) and k != "rf_sum_daily_samples_w_m2" else v) for k, v in res.items()})
    print("dynamic score", res["dynamic_score"], "static", res["static_2020"], res["static_2040"])


def horizon_sweep():
    rows = {}
    for year in TRANSITIONS:
        res, _ = scenario(f"sw{year}", [(2020, EF_HIGH), (year, EF_LOW), (2050, EF_LOW)], True)
        res.pop("inventory")
        rows[str(year)] = {k: r(v) for k, v in res.items()}
        print("transition", year, res["dynamic_score"])
    dump("horizon-sweep.json", rows)


def static_null():
    bd = new_project("null")
    add_background(bd, "bg2020", 2020, EF_HIGH)
    fg = add_foreground(bd, "fg", "bg2020", False)
    res = timex(fg)
    res.pop("inventory")
    res["static_score"] = static_score(bd, fg)
    res["analytic_total"] = analytic_total([(2020, EF_HIGH)], False)
    res["relative_difference"] = abs(res["dynamic_score"] - res["static_score"]) / max(abs(res["static_score"]), 1e-12)
    dump("static-null.json", {k: r(v) if isinstance(v, float) else v for k, v in res.items()})
    print("null", res["dynamic_score"], res["static_score"])


def aggregate():
    dyn, sweep, null = load("dynamic-lca.json"), load("horizon-sweep.json"), load("static-null.json")
    scores = [sweep[str(y)]["dynamic_score"] for y in TRANSITIONS]
    checks = {
        "1_dynamic_between_static_bounds": dyn["static_2040"] < dyn["dynamic_score"] < dyn["static_2020"],
        "2_monotonic_in_transition_year": scores[0] < scores[1] < scores[2],
        "3_static_null_equivalence": null["relative_difference"] <= 1e-6,
        "4_emission_conservation": dyn["inventory_residual"] <= 1e-6
        and all(sweep[str(y)]["inventory_residual"] <= 1e-6 for y in TRANSITIONS),
    }
    report = {"checks": checks, "dynamic_score": dyn["dynamic_score"], "static_2020": dyn["static_2020"],
              "static_2040": dyn["static_2040"], "sweep_scores": dict(zip(map(str, TRANSITIONS), scores)),
              "null_relative_difference": null["relative_difference"],
              "max_inventory_residual": max([dyn["inventory_residual"]] + [sweep[str(y)]["inventory_residual"] for y in TRANSITIONS]),
              "result_sha256": {n: sha256(locate(n)) for n in BUNDLE if n not in ("validation-report.json",)
                                and locate_ok(n)}}
    dump("validation-report.json", report)
    write_csv("timex-lca-summary.csv", ["case", "score_kg_co2_eq", "note"],
              [["static 2020 grid", dyn["static_2020"], "bw2calc"], ["static 2040 grid", dyn["static_2040"], "bw2calc"],
               ["dynamic 2020/2040", dyn["dynamic_score"], "TimexLCA"]]
              + [[f"transition {y}", s, "TimexLCA"] for y, s in zip(TRANSITIONS, scores)]
              + [["null TimexLCA", null["dynamic_score"], "zero offsets"], ["null static", null["static_score"], "bw2calc"]])
    write_csv("horizon-sweep.csv", ["transition_year", "score_kg_co2_eq", "analytic_kg_co2_eq", "inventory_residual"],
              [[y, sweep[str(y)]["dynamic_score"], sweep[str(y)]["analytic_total"], sweep[str(y)]["inventory_residual"]]
               for y in TRANSITIONS])
    print(json.dumps(checks))


def locate_ok(name):
    try:
        locate(name)
        return True
    except SystemExit:
        return False


def render():
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch
    dyn, sweep, null, rep = load("dynamic-lca.json"), load("horizon-sweep.json"), load("static-null.json"), load("validation-report.json")
    inv = list(csv.DictReader(open(locate("dynamic-inventory.csv"))))
    rf = list(csv.DictReader(open(locate("rf-curve.csv"))))

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    years = [int(x["date"][:4]) for x in inv]
    axes[0].bar(years, [float(x["co2_kg"]) for x in inv], color="#3b6ea8")
    axes[0].set(title="Time-explicit CO2 inventory (kg)", xlabel="year", ylabel="kg CO2")
    ry = [int(x["date"][:4]) for x in rf]
    axes[1].plot(ry, [float(x["radiative_forcing_w_m2"]) for x in rf], color="#b5442e")
    axes[1].set(title="Dynamic radiative forcing", xlabel="year", ylabel="W/m2")
    fig.tight_layout(); fig.savefig(OUT / "dynamic-emission-timeline.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 4))
    ys = [sweep[str(y)]["dynamic_score"] for y in TRANSITIONS]
    ax.bar([str(y) for y in TRANSITIONS], ys, color="#3b6ea8")
    ax.axhline(dyn["static_2020"], color="#b5442e", ls="--", label="static, 2020 grid")
    ax.axhline(dyn["static_2040"], color="#2e8b57", ls="--", label="static, 2040 grid")
    ax.set(title="Impact vs grid transition year", xlabel="transition year", ylabel="kg CO2-eq"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "horizon-sweep-comparison.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.5, 4))
    ax.bar(["TimexLCA (t=0)", "static bw2calc"], [null["dynamic_score"], null["static_score"]], color=["#3b6ea8", "#888"])
    ax.set(title=f"Static null: relative difference {null['relative_difference']:.1e}", ylabel="kg CO2-eq")
    fig.tight_layout(); fig.savefig(OUT / "static-null-equivalence.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 3.6)); ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(0, 4)
    boxes = [(0.2, 1.4, "Product\n(2020, 5 kg CO2 direct)", "#cfe2f3"), (3.6, 2.6, "Electricity 2020 grid\n0.8 kg CO2/kWh", "#f4cccc"),
             (3.6, 0.2, "Electricity 2040 grid\n0.1 kg CO2/kWh", "#d9ead3"), (7.2, 1.4, "Dynamic inventory\n+ radiative forcing", "#fff2cc")]
    for x, y, text, color in boxes:
        ax.add_patch(FancyBboxPatch((x, y), 2.5, 1.2, boxstyle="round,pad=0.05", fc=color, ec="k"))
        ax.text(x + 1.25, y + 0.6, text, ha="center", va="center", fontsize=9)
    for a, b in (((2.7, 2.0), (3.6, 3.1)), ((2.7, 2.0), (3.6, 0.8)), ((6.1, 3.1), (7.2, 2.2)), ((6.1, 0.8), (7.2, 1.8))):
        ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="->"))
    ax.text(1.5, 0.5, "100 kWh spread over 2020-2029\n(synthetic temporal distribution)", ha="center", fontsize=8)
    ax.set_title("Synthetic time-explicit product system")
    fig.savefig(OUT / "system-diagram.png", dpi=150, bbox_inches="tight"); plt.close(fig)

    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name)
            info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            with open(locate(name), "rb") as handle:
                bundle.addfile(info, handle)
    print("rendered; checks", rep["checks"])


if __name__ == "__main__":
    {"generate": generate, "dynamic-lca": dynamic_lca, "horizon-sweep": horizon_sweep,
     "static-null": static_null, "aggregate": aggregate, "render": render}[sys.argv[1]]()
