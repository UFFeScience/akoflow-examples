"""wfdb-python format fidelity and QRS detector benchmark on seeded synthetic ECG records.

Subcommands: generate, xqrs, gqrs, roundtrip, aggregate, validate. Outputs go to ./outputs,
dependency outputs are read from ./inputs (or ./outputs when produced by the same activity).
"""
import csv
import hashlib
import json
import math
import os
import sys
import tarfile
from pathlib import Path

import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
FS = 360
DURATION = 120
GAIN = 200.0  # ADC units per mV
SEED = 20261210
TOL_MS = 150
SKIP_S = 10.0  # detector learning period excluded from scoring (declared before running)
NOISE = {"clean": 0.01, "moderate": 0.08, "high": 0.20}  # SD of white noise in mV
RECORDS = [("rec01", "clean"), ("rec02", "clean"), ("rec03", "clean"), ("rec04", "moderate"),
           ("rec05", "moderate"), ("rec06", "high"), ("rec07", "high"), ("rec08", "high")]
FORMATS = ("16", "212", "24")


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as handle:
        w = csv.writer(handle, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def read_csv(name):
    with open(locate(name), newline="") as handle:
        return list(csv.DictReader(handle))


def write_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def gauss(t, mu, sd, amp):
    return amp * np.exp(-0.5 * ((t - mu) / sd) ** 2)


def beat_template(t):
    """Gaussian P, Q, R, S and T waves (mV) around the R peak at t = 0 (seconds)."""
    return (gauss(t, -0.20, 0.025, 0.15) + gauss(t, -0.030, 0.010, -0.12) + gauss(t, 0.0, 0.011, 1.10)
            + gauss(t, 0.030, 0.011, -0.25) + gauss(t, 0.28, 0.045, 0.30))


def record_dir():
    d = OUT / "records"
    d.mkdir(exist_ok=True)
    return d


def generate():
    import wfdb
    rng = np.random.default_rng(SEED)
    n = FS * DURATION
    t = np.arange(n) / FS
    rows = []
    digests = []
    for idx, (name, level) in enumerate(RECORDS):
        rr = rng.normal(60.0 / 72.0, 0.02, size=int(DURATION * 72 / 60) + 8)
        peaks_t = 1.0 + np.cumsum(rr)
        peaks = np.unique(np.round(peaks_t * FS).astype(int))
        peaks = peaks[(peaks > int(0.6 * FS)) & (peaks < n - int(0.6 * FS))]
        sig = np.zeros((n, 2))
        for p in peaks:
            lo, hi = max(0, p - int(0.5 * FS)), min(n, p + int(0.6 * FS))
            tt = (np.arange(lo, hi) - p) / FS
            b = beat_template(tt)
            sig[lo:hi, 0] += b
            sig[lo:hi, 1] += 0.6 * b
        sd = NOISE[level]
        wander = 0.10 * np.sin(2 * np.pi * 0.3 * t + rng.uniform(0, 2 * np.pi))
        sig[:, 0] += wander + rng.normal(0, sd, n)
        sig[:, 1] += 0.7 * wander + rng.normal(0, sd, n)
        d_sig = np.round(sig * GAIN).astype(np.int32)
        wfdb.wrsamp(name, fs=FS, units=["mV", "mV"], sig_name=["MLII", "V1"], d_signal=d_sig, fmt=["16", "16"],
                    adc_gain=[GAIN, GAIN], baseline=[0, 0], write_dir=str(record_dir()))
        wfdb.wrann(name, "atr", peaks, symbol=["N"] * len(peaks), write_dir=str(record_dir()))
        digests.append(hashlib.sha256(d_sig.tobytes()).hexdigest())
        rows.append([name, level, sd, len(peaks), f"{60.0 * (len(peaks) - 1) / ((peaks[-1] - peaks[0]) / FS):.4f}", digests[-1]])
    write_csv("records.csv", ["record", "noise_level", "noise_sd_mv", "n_beats", "true_mean_hr_bpm", "digital_signal_sha256"], rows)
    write_json("generator.json", {"seed": SEED, "fs": FS, "duration_s": DURATION, "gain_adc_per_mv": GAIN,
                                  "noise_sd_mv": NOISE, "records": [r[0] for r in RECORDS], "base_rate_bpm": 72, "rr_sd_s": 0.02,
                                  "aggregate_sha256": hashlib.sha256("".join(digests).encode()).hexdigest()})
    # tiny files are re-read by later activities through ./inputs
    tar_records()


def tar_records():
    with tarfile.open(OUT / "records.tar", "w") as tar:
        for p in sorted(record_dir().iterdir()):
            info = tar.gettarinfo(str(p), arcname="records/" + p.name)
            info.mtime = 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            with open(p, "rb") as handle:
                tar.addfile(info, handle)


def load_records():
    import wfdb
    work = Path("work-records")
    work.mkdir(exist_ok=True)
    with tarfile.open(locate("records.tar")) as tar:
        tar.extractall(work)
    out = {}
    for name, level in RECORDS:
        rec = wfdb.rdrecord(str(work / "records" / name), physical=False)
        ann = wfdb.rdann(str(work / "records" / name), "atr")
        out[name] = (level, rec, ann.sample.astype(int))
    return out


def detect(kind):
    import wfdb
    from wfdb import processing
    rows = []
    det = {}
    for name, (level, rec, ref) in load_records().items():
        d = rec.d_signal[:, 0]
        p = rec.p_signal[:, 0] if rec.p_signal is not None else d / GAIN
        if kind == "xqrs":
            x = processing.XQRS(signal=d / GAIN, fs=FS)
            x.detect(verbose=False)
            found = np.asarray(x.qrs_inds, dtype=int)
        else:
            found = np.asarray(processing.gqrs_detect(signal=None, fs=FS, digital_signal=d, adc_gain=GAIN, adc_zero=0), dtype=int)
        det[name] = found
        rows.append([name, level, len(ref), len(found), ",".join(map(str, found))])
    write_csv(f"detections-{kind}.csv", ["record", "noise_level", "n_ref", "n_detected", "detected_samples"], rows)


def roundtrip():
    import wfdb
    work = Path("work-rt")
    work.mkdir(exist_ok=True)
    rows = []
    for name, (level, rec, ref) in load_records().items():
        d = rec.d_signal.astype(np.int32)
        for fmt in FORMATS:
            tag = f"{name}_f{fmt}"
            wfdb.wrsamp(tag, fs=FS, units=["mV", "mV"], sig_name=["MLII", "V1"], d_signal=d, fmt=[fmt, fmt],
                        adc_gain=[GAIN, GAIN], baseline=[0, 0], write_dir=str(work))
            back = wfdb.rdrecord(str(work / tag), physical=False).d_signal.astype(np.int64)
            diff = np.abs(back - d.astype(np.int64))
            phys = wfdb.rdrecord(str(work / tag)).p_signal
            perr = float(np.max(np.abs(phys - d / GAIN)))
            size = (work / f"{tag}.dat").stat().st_size
            rows.append([name, fmt, int(diff.max()), int((diff > 0).sum()), f"{perr:.9f}", f"{1.0 / GAIN:.9f}", size])
        # annotation read-back through a fresh write/read cycle
        wfdb.wrann(name + "_rb", "atr", ref, symbol=["N"] * len(ref), write_dir=str(work))
        n_back = len(wfdb.rdann(str(work / (name + "_rb")), "atr").sample)
        rows.append([name, "annotation", n_back - len(ref), 0, "", "", 0])
    write_csv("format-roundtrip.csv", ["record", "format", "max_abs_adc_error", "n_samples_differing", "max_physical_error_mv",
                                       "one_quantization_step_mv", "dat_bytes"], rows)


def score_rows():
    from wfdb import processing
    recs = load_records()
    out = []
    for kind in ("xqrs", "gqrs"):
        det = {r["record"]: [int(x) for x in r["detected_samples"].split(",") if x] for r in read_csv(f"detections-{kind}.csv")}
        for name, (level, rec, ref) in recs.items():
            found = np.asarray(det[name], dtype=int)
            lo = int(SKIP_S * FS)
            ref_s, found_s = ref[ref >= lo], found[found >= lo]
            cmp = processing.compare_annotations(ref_s, found_s, int(round(TOL_MS / 1000 * FS)))
            tp, fp, fn = int(cmp.tp), int(cmp.fp), int(cmp.fn)
            sens = tp / (tp + fn) if tp + fn else 0.0
            ppv = tp / (tp + fp) if tp + fp else 0.0
            f1 = 2 * sens * ppv / (sens + ppv) if sens + ppv else 0.0
            hr = lambda a: 60.0 * (len(a) - 1) / ((a[-1] - a[0]) / FS) if len(a) > 1 else float("nan")
            out.append([kind, name, level, len(ref_s), len(found_s), tp, fp, fn, f"{sens:.6f}", f"{ppv:.6f}", f"{f1:.6f}",
                        f"{hr(found_s):.4f}", f"{hr(ref_s):.4f}", f"{abs(hr(found_s) - hr(ref_s)):.4f}"])
    return out


SCORE_HEADER = ["detector", "record", "noise_level", "n_reference", "n_detected", "tp", "fp", "fn", "sensitivity",
                "positive_predictivity", "f1", "mean_hr_detected_bpm", "mean_hr_true_bpm", "hr_abs_error_bpm"]


def aggregate():
    import matplotlib.pyplot as plt
    rows = score_rows()
    write_csv("detector-scores.csv", SCORE_HEADER, rows)
    levels = list(NOISE)
    summary = []
    for kind in ("xqrs", "gqrs"):
        for level in levels:
            sel = [r for r in rows if r[0] == kind and r[2] == level]
            tp, fp, fn = (sum(int(r[i]) for r in sel) for i in (5, 6, 7))
            sens = tp / (tp + fn)
            ppv = tp / (tp + fp) if tp + fp else 0.0
            f1 = 2 * sens * ppv / (sens + ppv) if sens + ppv else 0.0
            summary.append([kind, level, len(sel), tp, fp, fn, f"{sens:.6f}", f"{ppv:.6f}", f"{f1:.6f}"])
    write_csv("detector-summary-by-noise.csv", ["detector", "noise_level", "n_records", "tp", "fp", "fn", "sensitivity",
                                                 "positive_predictivity", "f1"], summary)
    rt = read_csv("format-roundtrip.csv")
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
    for kind, color in (("xqrs", "#4477aa"), ("gqrs", "#ee6677")):
        ax[0].plot(levels, [float(r[8]) for r in summary if r[0] == kind], "o-", color=color, label=kind.upper())
    ax[0].set_ylim(0, 1.05)
    ax[0].set_xlabel("noise level (SD 0.01 / 0.08 / 0.20 mV)")
    ax[0].set_ylabel("F1 (150 ms tolerance)")
    ax[0].set_title("Detection F1 vs noise")
    ax[0].legend()
    # detection overlay, record rec06 (high noise), 8 s window
    recs = load_records()
    level, rec, ref = recs["rec06"]
    sig = rec.d_signal[:, 0] / GAIN
    lo, hi = 60 * FS, 68 * FS
    tt = np.arange(lo, hi) / FS
    ax[1].plot(tt, sig[lo:hi], color="#999999", lw=0.8)
    ax[1].plot(ref[(ref >= lo) & (ref < hi)] / FS, [sig[i] for i in ref[(ref >= lo) & (ref < hi)]], "ko", ms=4, label="reference")
    for kind, color, dy in (("xqrs", "#4477aa", 0.15), ("gqrs", "#ee6677", 0.30)):
        det = [int(x) for r in read_csv(f"detections-{kind}.csv") if r["record"] == "rec06" for x in r["detected_samples"].split(",") if x]
        pts = [i for i in det if lo <= i < hi]
        ax[1].plot([i / FS for i in pts], [sig[i] + dy for i in pts], "v", color=color, ms=5, label=kind.upper())
    ax[1].set_xlabel("time (s)")
    ax[1].set_ylabel("channel 0 (mV)")
    ax[1].set_title("rec06 (high noise): reference vs detections")
    ax[1].legend(loc="upper right", fontsize=7)
    for fmt, color in zip(FORMATS, ("#228833", "#ccbb44", "#aa3377")):
        e = [float(r["max_physical_error_mv"]) * 1000 for r in rt if r["format"] == fmt]
        ax[2].plot(range(len(e)), e, "s-", color=color, label=f"format {fmt}")
    ax[2].axhline(1000.0 / GAIN, color="k", ls="--", lw=0.8, label="1 quantization step")
    ax[2].set_xlabel("record index")
    ax[2].set_ylabel("max physical error (microvolt)")
    ax[2].set_title("Round-trip amplitude error")
    ax[2].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(OUT / "wfdb-benchmark-overview.png", dpi=150)


def validate():
    rt = read_csv("format-roundtrip.csv")
    sc = read_csv("detector-scores.csv")
    rec_rows = read_csv("records.csv")
    checks = []

    def add(cid, text, ok, detail):
        checks.append({"id": cid, "criterion": text, "passed": bool(ok), "observed": detail})

    e16 = max(int(r["max_abs_adc_error"]) for r in rt if r["format"] == "16")
    e24 = max(int(r["max_abs_adc_error"]) for r in rt if r["format"] == "24")
    e212 = max(int(r["max_abs_adc_error"]) for r in rt if r["format"] == "212")
    pmax = {f: max(float(r["max_physical_error_mv"]) for r in rt if r["format"] == f) for f in FORMATS}
    step = 1.0 / GAIN
    add("C1", "format 16 and 24 bit-exact, 212 within 1 ADC unit, physical error below one quantization step",
        e16 == 0 and e24 == 0 and e212 <= 1 and all(v < step for v in pmax.values()),
        f"max ADC error 16={e16}, 212={e212}, 24={e24}; max physical error mV {pmax}; step {step} mV")

    def tot(kind, levels):
        sel = [r for r in sc if r["detector"] == kind and r["noise_level"] in levels]
        tp, fp, fn = (sum(int(r[k]) for r in sel) for k in ("tp", "fp", "fn"))
        return tp / (tp + fn), tp / (tp + fp) if tp + fp else 0.0
    clean = {k: tot(k, ("clean",)) for k in ("xqrs", "gqrs")}
    high = {k: tot(k, ("high",)) for k in ("xqrs", "gqrs")}
    add("C2a", "both detectors sensitivity and PPV >= 0.98 on clean records",
        all(min(v) >= 0.98 for v in clean.values()), f"clean (sens, ppv): {clean}")
    add("C2b", "at least one detector sensitivity and PPV >= 0.90 on the highest noise level",
        any(min(v) >= 0.90 for v in high.values()), f"high noise (sens, ppv): {high}")
    hr_err = {k: max(float(r["hr_abs_error_bpm"]) for r in sc if r["detector"] == k and r["noise_level"] == "clean") for k in ("xqrs", "gqrs")}
    add("C3", "mean heart rate within 1.0 bpm of truth on clean records", all(v <= 1.0 for v in hr_err.values()),
        f"max |HR error| bpm on clean records: {hr_err}")
    ann = [int(r["max_abs_adc_error"]) for r in rt if r["format"] == "annotation"]
    add("C4", "annotation file read back with exactly the written number of beats", len(ann) == len(RECORDS) and all(v == 0 for v in ann),
        f"beat-count differences per record: {ann}")
    files = ["records.csv", "generator.json", "format-roundtrip.csv", "detector-scores.csv", "detector-summary-by-noise.csv",
             "wfdb-benchmark-overview.png", "detections-xqrs.csv", "detections-gqrs.csv"]
    finite = all(math.isfinite(float(r[k])) for r in sc for k in ("sensitivity", "positive_predictivity", "f1", "mean_hr_detected_bpm", "mean_hr_true_bpm"))
    sizes = {f: locate(f).stat().st_size for f in files}
    add("C5", "all outputs non-empty and free of NaN/Inf", finite and all(v > 0 for v in sizes.values()), f"{len(files)} files non-empty, finite={finite}")
    write_json("validation-report.json", {"checks": checks, "all_passed": all(c["passed"] for c in checks),
                                         "verified_wfdb_version": __import__("wfdb").__version__})
    for f in files:
        (OUT / f).write_bytes(locate(f).read_bytes())
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as tar:  # replaced below with deterministic gzip
        pass
    import gzip, io
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        for f in files + ["validation-report.json"]:
            data = (OUT / f).read_bytes()
            info = tarfile.TarInfo(f)
            info.size, info.mtime, info.uid, info.gid = len(data), 0, 0, 0
            tar.addfile(info, io.BytesIO(data))
    with open(OUT / "results-bundle.tar.gz", "wb") as handle:
        with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0) as gz:
            gz.write(raw.getvalue())
    print(json.dumps({c["id"]: c["passed"] for c in checks}))


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"generate": generate, "xqrs": lambda: detect("xqrs"), "gqrs": lambda: detect("gqrs"), "roundtrip": roundtrip,
     "aggregate": aggregate, "validate": validate}[cmd]()
