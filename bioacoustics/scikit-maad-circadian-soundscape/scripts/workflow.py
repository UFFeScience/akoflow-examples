"""scikit-maad 24-hour circadian soundscape indices (issue #803).

Subcommands: prepare-image-inputs, stage, extract, assemble, gallery.
The scientific activities run offline; WAVs are downloaded and hash-checked at image build.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import sys
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")

TAG = "v1.5.2"
BASE = f"https://raw.githubusercontent.com/scikit-maad/scikit-maad/{TAG}/data/indices/"
FROZEN = Path(os.environ.get("FROZEN_INPUT", "/opt/frozen-input"))
INDICES_SHA = "16ab61703ba740abd748c245dbe540468bc2f28b8471b2e66122dadd131ac313"
SAMPLE_SHA = {
    "S4A03895_20190522_000000.wav": "7e3c77c51dbecdcde6f97b5231be8165bb78a39ea659311bd348b77952bdb165",
    "S4A03895_20190522_060000.wav": "e1f81510633fea1dc38dec862eaed9565065a84f89fb6424829df6f8b3f706aa",
    "S4A03895_20190522_120000.wav": "04db91b1d7defba7170586fd0bfc2c62ffba8581328e11060864173dbd67e336",
    "S4A03895_20190522_180000.wav": "255b605abdb81a189e9be4f6991f16e4e8500af3cba7157475b03770ad56b268",
    "S4A03895_20190522_234500.wav": "53f0edb71cd9c5966d85b7abe9a753b6ed4d2b9e629535bef24bec91f455e13a",
}
WAV_BYTES = 440044
N_FILES, N_BLOCKS = 96, 8
GAIN, SENS = 26 + 16, -35
CORE = ["ACI", "NDSI", "BI", "ADI", "AEI", "Hf", "LEQt"]
DIEL = ["Hf", "AEI", "NDSI", "ACI", "TFSD", "nROI"]
PER_BIN = ["KURTt_per_bin", "EVNspCount_per_bin", "MEANt_per_bin"]


def names():
    t0 = dt.datetime(2019, 5, 22)
    return [(t0 + dt.timedelta(minutes=15 * i)).strftime("S4A03895_20190522_%H%M%S.wav") for i in range(N_FILES)]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def cmd_prepare(args):
    import urllib.request
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for n in names() + ["indices.csv"]:
        urllib.request.urlretrieve(BASE + n, out / n)
        got = sha256(out / n)
        if n == "indices.csv" and got != INDICES_SHA:
            raise SystemExit("indices.csv hash mismatch")
        if n in SAMPLE_SHA and got != SAMPLE_SHA[n]:
            raise SystemExit(f"{n} hash mismatch")
        if n.endswith(".wav") and (out / n).stat().st_size != WAV_BYTES:
            raise SystemExit(f"{n} unexpected size")
        manifest[n] = {"sha256": got, "sizeBytes": (out / n).stat().st_size}
    (out / "inputs_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Downloaded", len(manifest), "files")


def cmd_stage(args):
    src, out = Path(args.input), Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((src / "inputs_manifest.json").read_text())
    ns = names()
    for n in ns + ["indices.csv"]:
        if sha256(src / n) != manifest[n]["sha256"]:
            raise SystemExit(f"hash changed for {n}")
    blocks = []
    for b in range(N_BLOCKS):
        files = ns[b * 12:(b + 1) * 12]
        blocks.append({"block": b, "start": files[0][-10:-4], "end": files[-1][-10:-4], "files": files})
    (out / "blocks.json").write_text(json.dumps(blocks, indent=2) + "\n")
    (out / "staged-manifest.json").write_text(json.dumps({
        "wavFiles": N_FILES, "blocks": N_BLOCKS, "filesPerBlock": 12, "wavBytesEach": WAV_BYTES,
        "indicesCsvSha256": INDICES_SHA, "issueSampleHashesVerified": len(SAMPLE_SHA),
        "sha256": {n: manifest[n]["sha256"] for n in ns}}, indent=2) + "\n")
    print("Staged", N_FILES, "WAVs in", N_BLOCKS, "blocks")


def process(path):
    import pandas as pd
    from maad import features, sound
    wave, fs = sound.load(filename=str(path), channel="left", detrend=True, verbose=False)
    a = features.all_temporal_alpha_indices(s=wave, fs=fs, gain=GAIN, sensibility=SENS, dB_threshold=3,
                                            rejectDuration=0.01, verbose=False, display=False)
    S, tn, fn, _ = sound.spectrogram(x=wave, fs=fs, window="hann", nperseg=1024, noverlap=512,
                                     verbose=False, display=False, savefig=None)
    b, pb = features.all_spectral_alpha_indices(Sxx_power=S, tn=tn, fn=fn, flim_low=[0, 1500],
                                                flim_mid=[1500, 8000], flim_hi=[8000, 20000], gain=GAIN,
                                                sensitivity=SENS, verbose=False, R_compatible="soundecology",
                                                mask_param1=6, mask_param2=0.5, display=False)
    return pd.concat([a, b], axis=1), pb


def cmd_extract(args):
    import pandas as pd
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    blk = json.loads((Path(args.input) / "blocks.json").read_text())[args.block]
    rows, arrays = [], {}
    for n in blk["files"]:
        sc, pb = process(FROZEN / n)
        sc.insert(0, "file", n)
        sc.insert(0, "Date", dt.datetime.strptime(n[9:24], "%Y%m%d_%H%M%S").isoformat(sep=" "))
        rows.append(sc)
        for c in pb.columns:
            arrays.setdefault(c, []).append(np.asarray(pb[c].iloc[0], dtype=float))
    df = pd.concat(rows, ignore_index=True)
    df.to_csv(out / f"scalar_block_{args.block}.csv", index=False, float_format="%.10g")
    np.savez(out / f"perbin_block_{args.block}.npz", files=np.array(blk["files"]),
             **{k: np.vstack(v) for k, v in arrays.items()})
    print(f"block {args.block}: {len(df)} files, {df.shape[1]} scalar columns")


def parse_reference(path):
    rows = list(csv.DictReader(open(path)))
    vals = [r for r in rows if r.get("ACI", "") != ""]
    ren = {"ROItotal": "nROI", "ROIcover": "aROI"}
    return [{ren.get(k, k): v for k, v in r.items()} for r in vals]


def cmd_assemble(args):
    import pandas as pd
    out, src = Path(args.output), Path(args.input)
    out.mkdir(parents=True, exist_ok=True)
    df = pd.concat([pd.read_csv(src / f"scalar_block_{b}.csv") for b in range(N_BLOCKS)], ignore_index=True)
    df = df.sort_values("Date").reset_index(drop=True)
    df.to_csv(out / "scalar_indices_24h.csv", index=False, float_format="%.10g")
    pb = [np.load(src / f"perbin_block_{b}.npz") for b in range(N_BLOCKS)]
    merged = {k: np.vstack([p[k] for p in pb]) for k in pb[0].files if k != "files"}
    merged["files"] = np.concatenate([p["files"] for p in pb])
    np.savez(out / "per_bin_indices_24h.npz", **merged)
    hour = np.array([int(f[-10:-8]) + int(f[-8:-6]) / 60 for f in df["file"]])
    core_cols = ["ACI", "NDSI", "BI", "ADI", "AEI", "Hf", "TFSD", "LEQt", "SNRt"]
    finite = bool(np.isfinite(df[core_cols].to_numpy(float)).all())
    ref = pd.DataFrame(parse_reference(FROZEN / "indices.csv"))
    comp = []
    for c in [c for c in df.columns if c in ref.columns and c not in ("Date", "file")]:
        x, y = df[c].to_numpy(float), pd.to_numeric(ref[c], errors="coerce").to_numpy(float)
        sx, sy = np.std(x), np.std(y)
        r = float(np.corrcoef(x, y)[0, 1]) if sx > 0 and sy > 0 else None
        rel = np.abs(x - y) / np.maximum(np.abs(y), 1e-12)
        comp.append({"index": c, "pearsonR": r, "medianRelativeError": float(np.nanmedian(rel)),
                     "maxAbsDiff": float(np.nanmax(np.abs(x - y))),
                     "medianSignedDiff": float(np.nanmedian(x - y)),
                     "agrees": bool(r is not None and r > 0.999 and np.nanmedian(rel) < 1e-3)})
    with open(out / "reference_comparison.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(comp[0].keys()))
        w.writeheader()
        w.writerows(comp)
    byc = {c["index"]: c for c in comp}
    dawn, night = (hour >= 5) & (hour < 9), hour < 3
    med = lambda c, m: float(np.median(df[c].to_numpy(float)[m]))
    mean = lambda c, m: float(np.mean(df[c].to_numpy(float)[m]))
    eco = {"dawnWindow": "05:00-08:45", "nightWindow": "00:00-02:45",
           "NDSImedianDawn": med("NDSI", dawn), "NDSImedianNight": med("NDSI", night),
           "nROImeanDawn": mean("nROI", dawn), "nROImeanNight": mean("nROI", night),
           "BioEnergyMeanDawn": mean("BioEnergy", dawn), "BioEnergyMeanNight": mean("BioEnergy", night),
           "ACIMeanDawn": mean("ACI", dawn), "ACIMeanNight": mean("ACI", night),
           "BIMeanDawn": mean("BI", dawn), "BIMeanNight": mean("BI", night)}
    checks = {
        "all96RecordingsProcessed": len(df) == N_FILES,
        "timestamps00_00_to_23_45": bool(np.allclose(np.sort(hour), np.arange(N_FILES) * 0.25)),
        "noNaNInfInCoreIndices": finite,
        "dawnHigherBioEnergy_ACI_nROI_NDSI_than_night": bool(
            eco["BioEnergyMeanDawn"] > eco["BioEnergyMeanNight"] and eco["ACIMeanDawn"] > eco["ACIMeanNight"]
            and eco["nROImeanDawn"] > eco["nROImeanNight"] and mean("NDSI", dawn) > mean("NDSI", night)),
        "dawnMedianNDSI_above_0.2": eco["NDSImedianDawn"] > 0.2,
        "dawnMeanNROI_at_least_2x_night": eco["nROImeanDawn"] >= 2 * eco["nROImeanNight"],
    }
    core = {c: {"pearsonR": byc[c]["pearsonR"], "medianRelativeError": byc[c]["medianRelativeError"],
                "medianSignedDiff": byc[c]["medianSignedDiff"], "agrees": byc[c]["agrees"]} for c in CORE if c in byc}
    report = {"checks": checks, "ecologicalDiel": eco, "coreAgreementWithReference": core,
              "coreAgreementAllPassed": all(v["agrees"] for v in core.values()),
              "indicesAgreeingWithReference": [c["index"] for c in comp if c["agrees"]],
              "indicesDisagreeingWithReference": [c["index"] for c in comp if not c["agrees"]],
              "note": "The reference indices.csv was generated with an earlier scikit-maad release (ROItotal/ROIcover columns, different NDSI/BI/ADI/AEI/TFSD results and a constant +6.02 dB LEQ offset); only columns present in both tables are compared, matched by chronological order of the value rows."}
    (out / "validation_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(checks, indent=2))
    print("core agreement:", {k: v["agrees"] for k, v in core.items()})


def cmd_gallery(args):
    import io
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    from PIL import Image
    out, src = Path(args.output), Path(args.input)
    out.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(src / "scalar_indices_24h.csv")
    pb = np.load(src / "per_bin_indices_24h.npz")
    hour = np.array([int(f[-10:-8]) + int(f[-8:-6]) / 60 for f in df["file"]])
    # 1. Diel curves.
    fig, axs = plt.subplots(3, 2, figsize=(11, 8), dpi=150, sharex=True)
    for ax, c in zip(axs.ravel(), DIEL):
        v = df[c].to_numpy(float)
        v = (v - v.min()) / (np.ptp(v) or 1)
        ax.plot(hour, v, "o-", ms=3, lw=1.2, color="#1d4ed8")
        ax.axvspan(5, 9, color="#fde68a", alpha=0.45)
        ax.set_title(c, fontweight="bold")
        ax.set_xlim(0, 24)
        ax.grid(alpha=0.25)
    for ax in axs[-1]:
        ax.set_xlabel("Hour of day (2019-05-22)")
    fig.suptitle("24-hour diel profile of normalized acoustic indices (shaded: 05:00-09:00)", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(out / "diel_index_curves.png")
    plt.close(fig)
    # 2. Correlation heatmap of scalar indices.
    cols = [c for c in df.columns if c not in ("Date", "file") and df[c].std() > 0]
    corr = df[cols].corr().to_numpy()
    fig, ax = plt.subplots(figsize=(9, 8), dpi=150)
    im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels(cols, rotation=90, fontsize=5)
    ax.set_yticks(range(len(cols)))
    ax.set_yticklabels(cols, fontsize=5)
    fig.colorbar(im, ax=ax, shrink=0.8, label="Pearson r")
    ax.set_title("Correlation map of the 24-hour scalar indices", fontweight="bold")
    fig.tight_layout()
    fig.savefig(out / "index_correlation_map.png")
    plt.close(fig)
    # 3. False-color spectrogram (R=KURTt, G=EVNspCount, B=MEANt per bin).
    freqs = pb["frequencies"][0]
    chans = []
    for k in PER_BIN:
        m = pb[k]
        lo, hi = np.percentile(m, 1), np.percentile(m, 99)
        chans.append(np.clip((m - lo) / ((hi - lo) or 1), 0, 1))
    rgb = np.stack(chans, axis=-1).transpose(1, 0, 2)
    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    ax.imshow(rgb, origin="lower", aspect="auto", extent=[0, 24, freqs[0] / 1000, freqs[-1] / 1000], interpolation="nearest")
    ax.set_xlabel("Hour of day (2019-05-22)")
    ax.set_ylabel("Frequency (kHz)")
    ax.set_title("False-color spectrogram: R = KURTt, G = EVNspCount, B = MEANt (per bin)", fontweight="bold")
    fig.tight_layout()
    fig.savefig(out / "false_color_spectrogram.png")
    plt.close(fig)
    # 4. GIF: cursor sweeping the false-color spectrogram with the evolving diel curves.
    lts = pb["LTS"]
    frames = []
    nrm = {c: (df[c].to_numpy(float) - df[c].min()) / (np.ptp(df[c].to_numpy(float)) or 1) for c in ("BI", "nROI", "ACI")}
    for i in range(0, len(df), 2):
        f2 = plt.figure(figsize=(9.5, 5.6), dpi=80)
        g = f2.add_gridspec(2, 2, width_ratios=[2.2, 1])
        a0 = f2.add_subplot(g[0, 0])
        a0.imshow(rgb, origin="lower", aspect="auto", extent=[0, 24, freqs[0] / 1000, freqs[-1] / 1000])
        a0.axvline(hour[i], color="white", lw=2)
        a0.set_ylabel("kHz")
        a0.set_title(f"Soundscape at {int(hour[i]):02d}:{int(round((hour[i] % 1) * 60)):02d}", fontweight="bold")
        a1 = f2.add_subplot(g[1, 0], sharex=a0)
        for c, col in (("BI", "#dc2626"), ("nROI", "#047857"), ("ACI", "#1d4ed8")):
            a1.plot(hour[:i + 1], nrm[c][:i + 1], color=col, label=c)
        a1.set_xlim(0, 24)
        a1.set_ylim(0, 1.05)
        a1.set_xlabel("Hour")
        a1.legend(fontsize=7, loc="upper right")
        a2 = f2.add_subplot(g[:, 1])
        a2.plot(lts[i], freqs / 1000, color="#111827", lw=1)
        a2.set_ylim(0, freqs[-1] / 1000)
        a2.set_xlabel("Mean spectrum")
        a2.set_ylabel("kHz")
        f2.tight_layout()
        buf = io.BytesIO()
        f2.savefig(buf, format="png")
        plt.close(f2)
        buf.seek(0)
        frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE))
    frames[0].save(out / "circadian_soundscape.gif", save_all=True, append_images=frames[1:],
                   duration=[300] * (len(frames) - 1) + [1500], loop=0, optimize=True)
    outputs = {p.name: {"sha256": sha256(p), "sizeBytes": p.stat().st_size}
               for p in sorted(out.iterdir()) if p.is_file() and p.name != "provenance.json"}
    import maad, matplotlib as mpl, pandas, scipy, skimage, sklearn
    prov = {"workflow": "scikit-maad-circadian-soundscape", "issue": "UFFeScience/akoflow-community-explorer#803",
            "software": {"python": sys.version.split()[0], "scikit-maad": maad.__version__, "numpy": np.__version__,
                         "scipy": scipy.__version__, "pandas": pandas.__version__, "scikit-image": skimage.__version__,
                         "scikit-learn": sklearn.__version__, "matplotlib": mpl.__version__},
            "parameters": {"sensitivityDBV": SENS, "gainDB": GAIN, "dB_threshold": 3, "rejectDuration": 0.01,
                           "spectrogram": "hann nperseg=1024 noverlap=512", "flim_low": [0, 1500],
                           "flim_mid": [1500, 8000], "flim_hi": [8000, 20000], "R_compatible": "soundecology",
                           "mask_param1": 6, "mask_param2": 0.5},
            "data": {"repository": "scikit-maad/scikit-maad", "tag": TAG, "path": "data/indices"},
            "outputs": outputs}
    (out / "provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    print("Gallery:", ", ".join(outputs))


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("prepare-image-inputs"); a.add_argument("--output", required=True)
    for n in ("stage", "assemble", "gallery"):
        s = sub.add_parser(n); s.add_argument("--input", required=True); s.add_argument("--output", required=True)
    s = sub.add_parser("extract"); s.add_argument("--input", required=True); s.add_argument("--output", required=True)
    s.add_argument("--block", type=int, required=True, choices=range(N_BLOCKS))
    args = p.parse_args()
    {"prepare-image-inputs": cmd_prepare, "stage": cmd_stage, "extract": cmd_extract,
     "assemble": cmd_assemble, "gallery": cmd_gallery}[args.command](args)


if __name__ == "__main__":
    main()
