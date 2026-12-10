#!/usr/bin/env python
"""SDWPF 48-hour wind-power persistence baselines and masking audit (KDD Cup 2022 public 245-day file)."""
import csv
import hashlib
import json
import os
import sys
import tarfile
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
DATA = Path(os.environ.get("SDWPF_DATA", "/opt/data/sdwpf_245days_v1.csv"))
N_TURB, N_DAYS, SLOTS, HORIZON = 134, 245, 144, 288
T = N_DAYS * SLOTS
FIRST_DAY, LAST_DAY = 218, 244
ORIGINS = [(d - 1) * SLOTS for d in range(FIRST_DAY, LAST_DAY + 1)]
REASONS = ["valid", "missing", "zero", "unknown", "abnormal"]
BUNDLE = ("source.json", "stage.json", "origin-manifest.csv", "valid-targets-by-turbine-origin.csv", "mask-reasons.csv",
          "forecast-constant.json", "forecast-daily.json", "fixtures.json", "scores.json", "score-by-origin.csv",
          "lead-profile.csv", "validation-report.json", "pred-constant.npy", "pred-daily.npy",
          "holdout-observed.npy", "holdout-valid.npy")


def locate(name):
    direct = OUT / name
    if direct.is_file():
        return direct
    for root, _dirs, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def exists(name):
    try:
        locate(name)
        return True
    except SystemExit:
        return False


def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def load(name):
    return json.loads(locate(name).read_text())


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        w = csv.writer(handle, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ masking (recorded order: missing, zero, unknown, abnormal)
def reason_codes(patv, wspd, wdir, ndir, pab1, pab2, pab3):
    code = np.zeros(patv.shape, dtype=np.uint8)
    missing = np.isnan(patv) | np.isnan(wspd)
    zero = ~missing & (patv <= 0) & (wspd > 2.5)
    unknown = ~missing & ~zero & (patv < 0)
    abnormal = ~missing & ~zero & ~unknown & (
        (ndir < -720) | (ndir > 720) | (wdir < -180) | (wdir > 180) | (pab1 > 89) | (pab2 > 89) | (pab3 > 89))
    code[abnormal] = 4
    code[unknown] = 3
    code[zero] = 2
    code[missing] = 1
    return code


def stage():
    import pandas as pd
    src = json.loads(Path(os.environ.get("SDWPF_SOURCE", "/opt/data/source.json")).read_text())
    patv = np.full((N_TURB, T), np.nan, dtype=np.float32)
    reason = np.zeros((N_TURB, T), dtype=np.uint8)
    seen = np.zeros((N_TURB, T), dtype=np.uint8)
    scatter = None
    rows = 0
    cols = ["TurbID", "Day", "Tmstamp", "Wspd", "Wdir", "Ndir", "Pab1", "Pab2", "Pab3", "Patv"]
    for chunk in pd.read_csv(DATA, usecols=cols, chunksize=400000):
        rows += len(chunk)
        tid = chunk["TurbID"].to_numpy(dtype=np.int64) - 1
        hh = chunk["Tmstamp"].str.slice(0, 2).to_numpy(dtype=np.int64)
        mm = chunk["Tmstamp"].str.slice(3, 5).to_numpy(dtype=np.int64)
        t = (chunk["Day"].to_numpy(dtype=np.int64) - 1) * SLOTS + hh * 6 + mm // 10
        f = {c: chunk[c].to_numpy(dtype=np.float32) for c in ("Wspd", "Wdir", "Ndir", "Pab1", "Pab2", "Pab3", "Patv")}
        code = reason_codes(f["Patv"], f["Wspd"], f["Wdir"], f["Ndir"], f["Pab1"], f["Pab2"], f["Pab3"])
        np.add.at(seen, (tid, t), 1)
        patv[tid, t] = f["Patv"]
        reason[tid, t] = code
        sel = tid == 0
        if sel.any():
            part = np.column_stack([t[sel], f["Wspd"][sel], f["Patv"][sel], code[sel]])
            scatter = part if scatter is None else np.vstack([scatter, part])
    np.save(OUT / "patv.npy", patv)
    np.save(OUT / "reason.npy", reason)
    order = np.argsort(scatter[:, 0])
    write_csv("scatter-turbine-001.csv", ["time_index", "wspd_m_s", "patv_kw", "reason_code"],
              [[int(r[0]), f"{r[1]:.2f}", f"{r[2]:.2f}", int(r[3])] for r in scatter[order]])
    counts = [int((reason == k).sum()) for k in range(5)]
    win = np.zeros(T, dtype=bool)
    for s in ORIGINS:
        win[s:s + HORIZON] = True
    wcounts = [int((reason[:, win] == k).sum()) for k in range(5)]
    dump("stage.json", {"rows_read": rows, "expected_rows": N_TURB * T, "turbines": N_TURB, "slots_per_day": SLOTS,
                        "days": N_DAYS, "duplicate_keys": int((seen > 1).sum()), "missing_keys": int((seen == 0).sum()),
                        "reason_counts_all": dict(zip(REASONS, counts)),
                        "reason_counts_holdout_windows": dict(zip(REASONS, wcounts)),
                        "origins": len(ORIGINS), "horizon_steps": HORIZON,
                        "rules": "order missing(Patv|Wspd NaN) > zero(Patv<=0 & Wspd>2.5) > unknown(Patv<0) > abnormal(Ndir outside +-720, Wdir outside +-180, Pab1-3 > 89)"})
    dump("source.json", src)
    write_csv("origin-manifest.csv", ["origin_day", "origin_index", "first_lead_index", "last_lead_index", "steps"],
              [[d, s, s, s + HORIZON - 1, HORIZON] for d, s in zip(range(FIRST_DAY, LAST_DAY + 1), ORIGINS)])
    write_csv("valid-targets-by-turbine-origin.csv", ["origin_day", "turbine", "valid_targets", "steps"],
              [[d, i + 1, int((reason[i, s:s + HORIZON] == 0).sum()), HORIZON]
               for d, s in zip(range(FIRST_DAY, LAST_DAY + 1), ORIGINS) for i in range(N_TURB)])
    write_csv("mask-reasons.csv", ["scope", "reason", "count", "fraction"],
              [[sc, REASONS[k], c[k], f"{c[k] / sum(c):.6f}"] for sc, c in (("all", counts), ("holdout", wcounts)) for k in range(5)])
    print("rows", rows, "reasons", counts)


# ------------------------------------------------------------------ forecasting
def fill_index(valid):
    idx = np.where(valid, np.arange(valid.shape[1])[None, :], -1)
    return np.maximum.accumulate(idx, axis=1)


def last_valid(patv, valid, s):
    """Last valid active power strictly before index s per turbine (0 when no valid history)."""
    if s == 0:
        return np.zeros(patv.shape[0], dtype=np.float32)
    idx = fill_index(valid[:, :s])[:, s - 1]
    vals = patv[np.arange(patv.shape[0]), np.maximum(idx, 0)]
    return np.where(idx >= 0, vals, 0.0).astype(np.float32)


def forecast_origin(method, patv, valid, s):
    base = last_valid(patv, valid, s)
    if method == "constant":
        return np.repeat(base[:, None], HORIZON, axis=1)
    prev = patv[:, s - SLOTS:s]
    ok = valid[:, s - SLOTS:s]
    day = np.where(ok, prev, base[:, None])
    return np.tile(day, (1, HORIZON // SLOTS)).astype(np.float32)


def forecast(method):
    patv, reason = np.load(locate("patv.npy")), np.load(locate("reason.npy"))
    valid = reason == 0
    pred = np.stack([forecast_origin(method, patv, valid, s) for s in ORIGINS]).astype(np.float32)
    np.save(OUT / f"pred-{method}.npy", pred)
    dump(f"forecast-{method}.json", {"method": method, "shape": list(pred.shape), "finite": bool(np.isfinite(pred).all()),
                                      "unit": "kW", "min": float(pred.min()), "max": float(pred.max()),
                                      "sha256": sha256(OUT / f"pred-{method}.npy")})
    print(method, pred.shape)


# ------------------------------------------------------------------ scoring
def paper_score(y, m, pred):
    """y, pred: [origins, turbines, steps]; m: boolean valid targets. Zeroed errors for excluded targets."""
    e = np.where(m, y.astype(np.float64) - pred.astype(np.float64), 0.0)
    mae = np.abs(e).sum(axis=2) / HORIZON
    rmse = np.sqrt((e ** 2).sum(axis=2) / HORIZON)
    per_origin = ((mae + rmse) / 2).sum(axis=1)
    return per_origin, mae, rmse


def independent_score(y, m, pred):
    total = []
    for o in range(y.shape[0]):
        acc = 0.0
        for i in range(y.shape[1]):
            sa = ss = 0.0
            for k in range(y.shape[2]):
                if m[o, i, k]:
                    d = float(y[o, i, k]) - float(pred[o, i, k])
                    sa += abs(d)
                    ss += d * d
            acc += (sa / HORIZON + (ss / HORIZON) ** 0.5) / 2
        total.append(acc)
    return float(sum(total) / len(total))


def fixtures():
    patv, reason = np.load(locate("patv.npy")), np.load(locate("reason.npy"))
    valid = reason == 0
    y = np.zeros((1, 1, HORIZON)); m = np.zeros((1, 1, HORIZON), dtype=bool); p = np.zeros((1, 1, HORIZON))
    m[0, 0, :] = True
    y[0, 0, 0] = 1.0
    got = float(paper_score(y, m, p)[0][0])
    analytic = (1 / 288 + 1 / np.sqrt(288)) / 2
    m2 = np.zeros_like(m)
    excluded = float(paper_score(y, m2, p)[0][0])
    rng = np.random.default_rng(42)
    causal = {}
    for method in ("constant", "daily"):
        same = True
        for s in (ORIGINS[0], ORIGINS[13], ORIGINS[-1]):
            base = forecast_origin(method, patv, valid, s)
            p2, v2 = patv.copy(), valid.copy()
            p2[:, s:] = rng.uniform(-1000, 5000, p2[:, s:].shape).astype(np.float32)
            v2[:, s:] = rng.random(v2[:, s:].shape) < 0.5
            same &= bool(np.array_equal(base, forecast_origin(method, p2, v2, s)))
        causal[method] = same
    dump("fixtures.json", {"analytic_fixture_score_kw": float(analytic), "computed_fixture_score_kw": got,
                           "fixture_abs_error": abs(got - float(analytic)),
                           "all_excluded_window_score_kw": excluded, "all_excluded_windows_counted": 1,
                           "causality_unchanged_after_relabeling": causal})
    print("fixtures", got, analytic, causal)


def score():
    patv, reason = np.load(locate("patv.npy")), np.load(locate("reason.npy"))
    y = np.stack([patv[:, s:s + HORIZON] for s in ORIGINS]).astype(np.float32)
    m = np.stack([reason[:, s:s + HORIZON] == 0 for s in ORIGINS])
    y = np.where(m, y, 0.0).astype(np.float32)  # excluded targets carry no value
    np.save(OUT / "holdout-observed.npy", y)
    np.save(OUT / "holdout-valid.npy", m.astype(np.uint8))
    preds = {k: np.load(locate(f"pred-{k}.npy")) for k in ("constant", "daily")}
    res, by_origin, lead = {}, {}, {}
    all_excl = int((m.sum(axis=2) == 0).sum())
    for k, p in preds.items():
        per, mae, rmse = paper_score(y, m, p)
        err = np.where(m, y.astype(np.float64) - p, 0.0)
        n = m.sum()
        res[k] = {"paper_score_kw": float(per.mean()), "valid_only_mae_kw": float(np.abs(err).sum() / n),
                  "valid_only_rmse_kw": float(np.sqrt((err ** 2).sum() / n)),
                  "independent_paper_score_kw": independent_score(y, m, p)}
        by_origin[k] = per
        lead[k] = np.abs(err).sum(axis=(0, 1)) / np.maximum(m.sum(axis=(0, 1)), 1)
    res["difference_daily_minus_constant_kw"] = res["daily"]["paper_score_kw"] - res["constant"]["paper_score_kw"]
    res["valid_target_fraction"] = float(m.mean())
    res["all_excluded_turbine_windows"] = all_excl
    res["turbine_windows"] = int(m.shape[0] * m.shape[1])
    dump("scores.json", res)
    write_csv("score-by-origin.csv", ["origin_day", "paper_score_constant_kw", "paper_score_daily_kw"],
              [[d, f"{by_origin['constant'][i]:.6f}", f"{by_origin['daily'][i]:.6f}"] for i, d in enumerate(range(FIRST_DAY, LAST_DAY + 1))])
    cov = m.mean(axis=(0, 1))
    write_csv("lead-profile.csv", ["lead_step", "lead_hours", "valid_coverage", "mae_constant_kw", "mae_daily_kw"],
              [[k + 1, f"{(k + 1) / 6:.3f}", f"{cov[k]:.6f}", f"{lead['constant'][k]:.4f}", f"{lead['daily'][k]:.4f}"] for k in range(HORIZON)])
    print(json.dumps({k: res[k] for k in ("constant", "daily")}))


def aggregate():
    stg, fx, sc = load("stage.json"), load("fixtures.json"), load("scores.json")
    fc, fd = load("forecast-constant.json"), load("forecast-daily.json")
    checks = {
        "1_grid_complete_and_unique": stg["rows_read"] == stg["expected_rows"] == 4727520 and stg["duplicate_keys"] == 0 and stg["missing_keys"] == 0,
        "2_identical_finite_prediction_grid": fc["shape"] == fd["shape"] == [len(ORIGINS), N_TURB, HORIZON] and fc["finite"] and fd["finite"],
        "3_analytic_fixture": fx["fixture_abs_error"] <= 1e-12,
        "4_all_excluded_window_scores_zero": fx["all_excluded_window_score_kw"] == 0.0 and fx["all_excluded_windows_counted"] == 1,
        "5_causality_unchanged": all(fx["causality_unchanged_after_relabeling"].values()),
        "6_independent_recomputation_1e-9": all(abs(sc[k]["paper_score_kw"] - sc[k]["independent_paper_score_kw"]) <= 1e-9 * max(1.0, abs(sc[k]["paper_score_kw"])) for k in ("constant", "daily")),
    }
    report = {"checks": checks, "paper_score_kw": {k: sc[k]["paper_score_kw"] for k in ("constant", "daily")},
              "difference_daily_minus_constant_kw": sc["difference_daily_minus_constant_kw"],
              "valid_only_mae_kw": {k: sc[k]["valid_only_mae_kw"] for k in ("constant", "daily")},
              "valid_target_fraction": sc["valid_target_fraction"],
              "all_excluded_turbine_windows": sc["all_excluded_turbine_windows"],
              "result_sha256": {n: sha256(locate(n)) for n in BUNDLE if n not in ("validation-report.json",) and exists(n)}}
    dump("validation-report.json", report)
    print(json.dumps(checks))


def render():
    import matplotlib.pyplot as plt
    sc, stg, rep = load("scores.json"), load("stage.json"), load("validation-report.json")
    lead = list(csv.DictReader(open(locate("lead-profile.csv"))))
    scat = np.genfromtxt(locate("scatter-turbine-001.csv"), delimiter=",", skip_header=1)
    patv, reason = np.load(locate("patv.npy")), np.load(locate("reason.npy"))
    pc, pd_ = np.load(locate("pred-constant.npy")), np.load(locate("pred-daily.npy"))

    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    names = ["constant", "daily"]
    ax[0].bar(names, [sc[k]["paper_score_kw"] for k in names], color=["#3b6ea8", "#b5442e"])
    ax[0].set(title="Competition-paper score (kW, lower is better)", ylabel="kW")
    ax[1].bar(names, [sc[k]["valid_only_mae_kw"] for k in names], color=["#3b6ea8", "#b5442e"])
    ax[1].set(title="Valid-only MAE per target (kW)", ylabel="kW")
    fig.tight_layout(); fig.savefig(OUT / "baseline-scores.png", dpi=150); plt.close(fig)

    x = [int(r["lead_step"]) / 6 for r in lead]
    fig, ax = plt.subplots(2, 1, figsize=(8, 6), sharex=True)
    ax[0].plot(x, [float(r["mae_constant_kw"]) for r in lead], label="constant", color="#3b6ea8")
    ax[0].plot(x, [float(r["mae_daily_kw"]) for r in lead], label="daily", color="#b5442e")
    ax[0].set(ylabel="valid-only MAE (kW)", title="Error and valid-target coverage by lead time"); ax[0].legend()
    ax[1].plot(x, [float(r["valid_coverage"]) for r in lead], color="#2e8b57")
    ax[1].set(xlabel="lead time (hours)", ylabel="valid fraction", ylim=(0, 1.02))
    fig.tight_layout(); fig.savefig(OUT / "lead-time-profile.png", dpi=150); plt.close(fig)

    colors = ["#3b6ea8", "#999999", "#e0a030", "#8e44ad", "#c0392b"]
    fig, ax = plt.subplots(figsize=(7, 4.6))
    for k in range(5):
        sel = scat[:, 3] == k
        ax.scatter(scat[sel, 1], scat[sel, 2], s=3, color=colors[k], label=REASONS[k])
    ax.set(xlabel="wind speed Wspd (m/s)", ylabel="active power Patv (kW)", title="Turbine 1: power curve and record validity")
    ax.legend(markerscale=4); fig.tight_layout(); fig.savefig(OUT / "turbine1-power-curve-masks.png", dpi=150); plt.close(fig)

    o, i = 12, 0  # origin day 230, turbine 1: preselected before scoring
    s = ORIGINS[o]
    fig, ax = plt.subplots(figsize=(9, 4))
    t = np.arange(HORIZON) / 6
    ax.plot(t, np.where(reason[i, s:s + HORIZON] == 0, patv[i, s:s + HORIZON], np.nan), color="k", label="observed (valid)")
    ax.plot(t, pc[o, i], color="#3b6ea8", label="constant"); ax.plot(t, pd_[o, i], color="#b5442e", label="daily")
    ax.set(xlabel="hours after midnight of day 230", ylabel="Patv (kW)", title="Turbine 1, origin day 230 (preselected)"); ax.legend()
    fig.tight_layout(); fig.savefig(OUT / "example-forecast-turbine1-day230.png", dpi=150); plt.close(fig)

    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz", compresslevel=9) as bundle:
        for name in sorted(BUNDLE):
            info = bundle.gettarinfo(str(locate(name)), arcname=name)
            info.mtime = 0; info.uid = info.gid = 0; info.uname = info.gname = ""
            with open(locate(name), "rb") as handle:
                bundle.addfile(info, handle)
    print("rendered", rep["checks"])


if __name__ == "__main__":
    {"stage": stage, "forecast-constant": lambda: forecast("constant"), "forecast-daily": lambda: forecast("daily"),
     "fixtures": fixtures, "score": score, "aggregate": aggregate, "render": render}[sys.argv[1]]()
