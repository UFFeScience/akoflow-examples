"""Pastas multi-aquifer monitoring-network analysis (Seppe well field), issue #806.

Subcommands: prepare-image-inputs, stage, calibrate, compare, gallery.
Scientific activities run offline; data are fetched and SHA-256-checked at image build.
"""
import argparse
import hashlib
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
import os
FROZEN = Path(os.environ.get("FROZEN_INPUT", "/opt/frozen-input"))
TMIN, TMAX = "1970", "2017-09"
N_SHARDS = 4
REF_WELL = "B49F0232_5"
RAW = "https://raw.githubusercontent.com/pastas/pastas/{commit}/{base}/{path}"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def manifest():
    return json.loads(Path(__file__).with_name("data_manifest.json").read_text())


def cmd_prepare_image_inputs(args):
    import urllib.request
    man = manifest()
    out = Path(args.output)
    for rel, digest in man["files"].items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(RAW.format(commit=man["commit"], base=man["base"], path=rel.replace(" ", "%20")), target)
        if sha256(target) != digest:
            raise SystemExit(f"SHA-256 mismatch for {rel}")
    print(f"Verified {len(man['files'])} files")


def cmd_stage(args):
    man = manifest()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    for rel, digest in man["files"].items():
        if sha256(Path(args.input) / rel) != digest:
            raise SystemExit(f"SHA-256 mismatch for {rel}")
    heads = sorted(p.stem for p in (Path(args.input) / "data/heads").glob("*.csv"))
    if len(heads) != 44:
        raise SystemExit(f"Expected 44 head series, found {len(heads)}")
    shards = [heads[i * 11:(i + 1) * 11] for i in range(N_SHARDS)]
    (out / "shards.json").write_text(json.dumps({"shards": shards, "tmin": TMIN, "tmax": TMAX}, indent=1) + "\n")
    (out / "staged-manifest.json").write_text(json.dumps({
        "repository": man["repository"], "tag": man["tag"], "commit": man["commit"],
        "headSeries": len(heads), "filesVerified": len(man["files"]), "shards": [len(s) for s in shards]}, indent=1) + "\n")
    print("Staged 44 piezometers in 4 shards of 11")


def load_inputs():
    import pastas as ps
    ps.set_log_level("ERROR")
    d = FROZEN / "data"
    rain = pd.read_csv(d / "rain.csv", parse_dates=True, index_col=0).squeeze()
    evap = pd.read_csv(d / "evap.csv", parse_dates=True, index_col=0).squeeze()
    well = pd.read_csv(d / "well.csv", parse_dates=True, index_col=0).squeeze()
    return ps, rain, evap, well


def cmd_calibrate(args):
    ps, rain, evap, well = load_inputs()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    shards = json.loads((Path(args.input) / "shards.json").read_text())["shards"]
    names = shards[args.shard]
    rows, annual, decomp = [], [], None
    for name in names:
        head = pd.read_csv(FROZEN / "data/heads" / f"{name}.csv", parse_dates=True, index_col=0).squeeze()
        head.name = name
        ml = ps.Model(head, name=name)
        ps.RechargeModel(ml, rain, evap, rfunc=ps.Gamma(), name="recharge")
        ps.StressModel(ml, well / 1e6, rfunc=ps.Hantush(), name="well", settings="well", up=False)
        ps.ArNoiseModel(ml)
        ps.solver.Lmfit(ml)
        ml.solve(tmin=TMIN, tmax=TMAX, report=False)
        gain, stderr = ml.parameters.loc["well_A", ["optimal", "stderr"]]
        if stderr is None or not np.isfinite(stderr):
            stderr = 10.0
        first_gain, first_stderr = float(gain), float(stderr)
        dropped = bool(1.96 * stderr > -gain)
        if dropped:
            ml.del_stressmodel("well")
            ml.solve(tmin=TMIN, tmax=TMAX, report=False)
        kept = "well" in ml.stressmodels
        steady = float(first_gain * well.loc["2007":].mean() / 1e6) if kept else None
        steady_se = float(first_stderr * well.loc["2007":].mean() / 1e6) if kept else None
        rows.append({"well": name, "pumpingDropped": dropped, "wellA": first_gain, "wellAStderr": first_stderr,
                     "steadyDrawdown": steady, "steadyDrawdownStderr": steady_se,
                     "evp": float(ml.stats.evp()), "rmse": float(ml.stats.rmse()),
                     "nObs": int(len(ml.observations())), "solverOk": bool(np.isfinite(ml.stats.evp()))})
        if kept:
            c = ml.get_contribution("well")
            ann = c.groupby(c.index.year).mean()
            annual += [{"well": name, "year": int(y), "drawdown": float(v)} for y, v in ann.items()]
        if name == REF_WELL:
            sim = ml.simulate(tmin=TMIN, tmax=TMAX)
            df = pd.DataFrame({"simulated": sim})
            df["recharge"] = ml.get_contribution("recharge", tmin=TMIN, tmax=TMAX)
            if kept:
                df["well"] = ml.get_contribution("well", tmin=TMIN, tmax=TMAX)
            df["observed"] = ml.observations().reindex(df.index)
            df.index.name = "date"
            df.to_csv(out / f"decomposition_{name}.csv", float_format="%.6g")
        print(name, "dropped" if dropped else f"well_A={first_gain:.4g}", f"EVP={ml.stats.evp():.1f}")
    (out / f"calibrate_shard{args.shard}.json").write_text(json.dumps({"shard": args.shard, "wells": rows}, indent=1) + "\n")
    pd.DataFrame(annual).to_csv(out / f"annual_drawdown_shard{args.shard}.csv", index=False, float_format="%.6g")


def load_params(directory):
    rows = []
    for k in range(N_SHARDS):
        p = Path(directory) / f"calibrate_shard{k}.json"
        if not p.exists():
            raise SystemExit(f"missing {p.name}")
        rows += json.loads(p.read_text())["wells"]
    return pd.DataFrame(rows).set_index("well")


def timml_curves(x):
    out = {}
    try:
        from timml import ModelMaq, Well
        z = [9, -25, -83, -115, -190]
        kv = np.array([1e-3, 5e-3])
        D1, D2 = z[0] - z[1], z[2] - z[3]
        c1, c2 = D1 / kv, D2 / kv
        kh1 = np.array([1.0, 2.5])
        mlm = ModelMaq(kaq=[kh1.mean(), 35], z=z, c=[c1.max(), c2.mean()], topboundary="semi", hstar=0)
        Well(mlm, 0, 0, 34791, layers=1)
        mlm.solve()
        out["live"] = np.asarray(mlm.headalongline(x, 0))
    except Exception as exc:  # pragma: no cover
        out["liveError"] = str(exc)[:200]
    out["shipped"] = np.loadtxt(FROZEN / "head_timml.out")
    return out


def cmd_compare(args):
    from scipy.stats import spearmanr
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    p = load_params(args.input)
    meta = pd.read_csv(FROZEN / "data/metadata_heads.csv", index_col=0)
    dist = pd.read_csv(FROZEN / "data/distances.csv", index_col=0)["Seppe"]
    p["z"] = meta["z"]
    p["distance"] = dist
    p["aquifer"] = np.where(p["z"] < 96, "aquifer1", np.where(p["z"] < 186, "aquifer2", "deep"))
    xs = np.linspace(100, 5000, 100)
    tc = timml_curves(xs)
    for key in ("live", "shipped"):
        if key in tc:
            p[f"timmlL1_{key}"] = np.interp(p["distance"], xs, tc[key][0])
            p[f"timmlL2_{key}"] = np.interp(p["distance"], xs, tc[key][1])
    p.reset_index().to_csv(out / "well_summary_44.csv", index=False, float_format="%.8g")
    pd.DataFrame({"x_m": xs, **{f"timml_{k}_L{i+1}": tc[k][i] for k in ("live", "shipped") if k in tc for i in range(2)}}).to_csv(
        out / "timml_radial_curves.csv", index=False, float_format="%.8g")
    kept = p[~p["pumpingDropped"]]
    a2 = kept[kept["aquifer"] == "aquifer2"]
    a1 = kept[kept["aquifer"] == "aquifer1"]
    near2 = a2[a2["distance"] <= 1500]
    near1 = a1[a1["distance"] <= 1500]
    rho = float(spearmanr(a2["distance"], a2["steadyDrawdown"]).statistic) if len(a2) > 2 else None
    ref = p.loc[REF_WELL]
    mad = {k: float(np.mean(np.abs(a2["steadyDrawdown"] - a2[f"timmlL2_{k}"]))) for k in ("live", "shipped") if f"timmlL2_{k}" in a2}
    checks = {
        "all44Calibrated": bool(len(p) == 44 and p["solverOk"].all()),
        "refWellWellAnegative": bool(ref["wellA"] < 0),
        "refWellPumpingSignificant": bool(1.96 * ref["wellAStderr"] <= -ref["wellA"]),
        "refWellEVPAbove70": bool(ref["evp"] > 70),
        "aquifer2Within1500mMeanBelowMinus1m": bool(len(near2) > 0 and near2["steadyDrawdown"].mean() < -1.0),
        "aquifer2StrongerThanAquifer1Within1500m": bool(len(near2) > 0 and (len(near1) == 0 or near2["steadyDrawdown"].mean() < near1["steadyDrawdown"].mean())),
        "aquifer2SpearmanPositive": bool(rho is not None and rho > 0),
        "aquifer2MADvsTimMLL2Below1m": bool(mad and all(v < 1.0 for v in mad.values())),
    }
    report = {"checks": checks, "allPassed": all(checks.values()),
              "counts": {"wells": int(len(p)), "pumpingDropped": int(p["pumpingDropped"].sum()),
                         "aquifer1": int((p["aquifer"] == "aquifer1").sum()), "aquifer2": int((p["aquifer"] == "aquifer2").sum()),
                         "deep": int((p["aquifer"] == "deep").sum()), "aquifer2Retained": int(len(a2)), "aquifer1Retained": int(len(a1))},
              "values": {"spearmanAquifer2": rho, "madVsTimMLL2": mad,
                         "meanDrawdownAquifer2Within1500m": float(near2["steadyDrawdown"].mean()) if len(near2) else None,
                         "meanDrawdownAquifer1Within1500m": float(near1["steadyDrawdown"].mean()) if len(near1) else None,
                         "refWell": {"wellA": float(ref["wellA"]), "stderr": float(ref["wellAStderr"]), "evp": float(ref["evp"])}},
              "timmlLiveError": tc.get("liveError")}
    (out / "validation_report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, indent=1))


def cmd_gallery(args):
    import io
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    ind = Path(args.input)
    p = pd.read_csv(ind / "well_summary_44.csv", index_col=0)
    tcv = pd.read_csv(ind / "timml_radial_curves.csv")
    d = FROZEN / "data"
    well = pd.read_csv(d / "well.csv", parse_dates=True, index_col=0).squeeze()
    meta = pd.read_csv(d / "metadata_heads.csv", index_col=0)
    seppe = pd.read_csv(d / "metadata_stresses.csv", index_col=0).loc["Seppe"]
    kept = p[~p["pumpingDropped"]]
    sh, aq = kept[kept.aquifer == "aquifer1"], kept[kept.aquifer == "aquifer2"]
    tkey = "live" if "timml_live_L1" in tcv else "shipped"
    # Figure 5
    fig, ax = plt.subplots(figsize=(8.5, 5.3), dpi=150)
    ax.grid(zorder=-10)
    for sub, c, m, lab in ((sh, "C0", "^", "aquifer 1 (z < 96 m)"), (aq, "C1", "s", "aquifer 2 (96 < z < 186 m)")):
        ax.errorbar(sub.distance, sub.steadyDrawdown, yerr=1.96 * sub.steadyDrawdownStderr, linestyle="", elinewidth=2, color=c, capsize=4)
        ax.scatter(sub.distance, sub.steadyDrawdown, marker=m, s=70, color=c, label=lab, zorder=3)
    ax.plot(tcv.x_m, tcv[f"timml_{tkey}_L1"], "--", color="C0", label="TimML L1")
    ax.plot(tcv.x_m, tcv[f"timml_{tkey}_L2"], "--", color="C1", label="TimML L2")
    ax.set_xlim(0, 4501)
    ax.set_xlabel("Radial distance from the centre of the well field (m)")
    ax.set_ylabel("Steady drawdown (m)")
    ax.set_title("Pumping drawdown per piezometer (TFN models) vs two-layer TimML", fontweight="bold")
    ax.legend(loc=4)
    fig.tight_layout()
    fig.savefig(out / "seppe_radial_drawdown.png")
    plt.close(fig)
    # Figure 6
    dec = pd.read_csv(ind / f"decomposition_{REF_WELL}.csv", parse_dates=True, index_col=0).loc["1985":]
    fig, axs = plt.subplots(3, 1, figsize=(8.5, 8), dpi=150, sharex=True, gridspec_kw={"height_ratios": [2, 1.4, 1.2]})
    axs[0].plot(dec.observed, ".", ms=3, color="k", label="observed")
    axs[0].plot(dec.simulated, color="C0", lw=1, label="simulated (Pastas TFN)")
    axs[0].set_ylabel("Head (m)")
    axs[0].legend(loc="upper right", fontsize=8)
    axs[0].set_title(f"{REF_WELL}: head decomposition (recharge vs pumping)", fontweight="bold")
    axs[1].plot(dec.recharge, color="C2", lw=1, label="recharge")
    if "well" in dec:
        axs[1].plot(dec.well, color="C3", lw=1, label="pumping well")
    axs[1].set_ylabel("Contribution (m)")
    axs[1].legend(loc="upper right", fontsize=8)
    axs[2].plot(well.loc["1985":], color="k")
    axs[2].set_ylabel("Pumping rate\n(m³/day)")
    axs[2].set_xlabel("Year")
    for a in axs:
        a.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out / "seppe_B49F0232_5_decomposition.png")
    plt.close(fig)
    # Pumping history + EVP overview
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.2), dpi=150)
    axs[0].plot(well, color="k")
    axs[0].set_xlim(pd.Timestamp("1951"), pd.Timestamp("2018"))
    axs[0].set_title("Seppe well-field pumping rate", fontweight="bold")
    axs[0].set_ylabel("m³/day")
    axs[0].grid(alpha=0.25)
    col = np.where(p.aquifer == "aquifer1", "C0", np.where(p.aquifer == "aquifer2", "C1", "C7"))
    axs[1].scatter(p.distance, p.evp, c=col, s=40)
    axs[1].set_title("Explained variance (EVP) per piezometer (grey: deep screens)", fontweight="bold")
    axs[1].set_xlabel("Distance from Seppe (m)")
    axs[1].set_ylabel("EVP (%)")
    axs[1].grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out / "seppe_pumping_and_evp.png")
    plt.close(fig)
    # GIF: drawdown evolution 1970-2017
    ann = pd.concat([pd.read_csv(f) for f in sorted(ind.glob("annual_drawdown_shard*.csv"))])
    piv = ann.pivot(index="year", columns="well", values="drawdown")
    vmin = float(np.nanmin(piv.values))
    years = [y for y in range(1970, 2018) if y in piv.index]
    xs, ys = meta.x, meta.y
    wmean = well.groupby(well.index.year).mean()
    frames = []
    for yr in years:
        fig = plt.figure(figsize=(11, 5.2), dpi=80)
        gs = fig.add_gridspec(2, 2, width_ratios=[1.15, 1], height_ratios=[3, 1.3])
        a1 = fig.add_subplot(gs[:, 0])
        a2 = fig.add_subplot(gs[0, 1])
        a3 = fig.add_subplot(gs[1, 1])
        a1.scatter(xs, ys, s=18, color="#d1d5db")
        wells = piv.columns
        sc = a1.scatter(xs.reindex(wells), ys.reindex(wells), c=piv.loc[yr], cmap="RdBu", vmin=vmin, vmax=-vmin, s=90, edgecolor="k", lw=0.5)
        a1.scatter([seppe.x], [seppe.y], marker="*", s=260, color="gold", edgecolor="k", label="Seppe well field")
        a1.set_aspect("equal")
        a1.set_title(f"Pumping drawdown contribution, {yr}", fontweight="bold")
        a1.set_xlabel("x (m, RD)")
        a1.set_ylabel("y (m, RD)")
        a1.legend(loc="lower left", fontsize=8)
        cb = fig.colorbar(sc, ax=a1, fraction=0.04)
        cb.set_label("Head contribution (m)")
        dd = p.loc[wells].distance
        a2.scatter(dd, piv.loc[yr], c=np.where(p.loc[wells].aquifer == "aquifer1", "C0", "C1"), s=35)
        a2.plot(tcv.x_m, tcv[f"timml_{tkey}_L2"], "--", color="C1", lw=1)
        a2.set_ylim(vmin * 1.05, 0.5)
        a2.set_xlim(0, 4500)
        a2.set_xlabel("Distance from Seppe (m)")
        a2.set_ylabel("Drawdown (m)")
        a2.grid(alpha=0.25)
        a2.set_title("Radial profile (dashed: TimML L2 steady)", fontsize=9)
        a3.plot(wmean.index, wmean.values, color="k")
        a3.axvline(yr, color="C3")
        a3.set_xlim(1951, 2018)
        a3.set_ylabel("m³/day")
        a3.set_title("Seppe pumping (annual mean)", fontsize=9)
        a3.grid(alpha=0.25)
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        buf.seek(0)
        frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE))
    frames[0].save(out / "seppe_drawdown_evolution.gif", save_all=True, append_images=frames[1:],
                   duration=[350] * (len(frames) - 1) + [1800], loop=0, optimize=True)
    import lmfit, matplotlib as mpl, numba, pastas, scipy
    outputs = {q.name: {"sha256": sha256(q), "sizeBytes": q.stat().st_size} for q in sorted(out.iterdir()) if q.is_file() and q.name != "provenance.json"}
    prov = {"workflow": "pastas-seppe-monitoring-network", "issue": "UFFeScience/akoflow-community-explorer#806",
            "software": {"python": sys.version.split()[0], "pastas": pastas.__version__, "lmfit": lmfit.__version__,
                         "numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__,
                         "numba": numba.__version__, "matplotlib": mpl.__version__},
            "data": {k: v for k, v in manifest().items() if k != "files"}, "outputs": outputs}
    (out / "provenance.json").write_text(json.dumps(prov, indent=1) + "\n")
    print("Gallery done:", ", ".join(outputs))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="command", required=True)
    a = sub.add_parser("prepare-image-inputs"); a.add_argument("--output", required=True)
    for n in ("stage", "compare", "gallery", "calibrate"):
        s = sub.add_parser(n); s.add_argument("--input", required=True); s.add_argument("--output", required=True)
        if n == "calibrate":
            s.add_argument("--shard", type=int, required=True)
    args = ap.parse_args()
    {"prepare-image-inputs": cmd_prepare_image_inputs, "stage": cmd_stage, "calibrate": cmd_calibrate,
     "compare": cmd_compare, "gallery": cmd_gallery}[args.command](args)


if __name__ == "__main__":
    main()
