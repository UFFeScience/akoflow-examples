"""Deterministic transform benchmarks with known synthetic references."""
import csv
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pywt

out = Path("outputs")
out.mkdir(exist_ok=True)


def save(name, value):
    (out / f"{name}.json").write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def figure(fig, name):
    fig.savefig(out / f"{name}.png", dpi=140)
    plt.close(fig)


def inputs():
    rng = np.random.default_rng(20261209)
    t = np.linspace(0, 1, 4096, endpoint=False)
    clean = 0.4*np.sin(2*np.pi*3*t) + 0.9*(t > .22) - 1.5*(t > .64)
    clean += 1.3*np.exp(-((t-.46)/.023)**2) - .8*np.exp(-((t-.78)/.045)**2)
    noise = rng.normal(size=t.size)
    noise /= np.linalg.norm(noise)
    tc = np.arange(1024)/512
    chirp = np.cos(2*np.pi*(5*tc+10*tc**2))
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    phantom = .42*(x*x/.66**2+y*y/.88**2 < 1) + .2*np.exp(-((x+.18)**2+(y-.33)**2)/.035)
    phantom += .28*(((x-.24)/.17)**2+((y+.25)/.30)**2 < 1)
    phantom -= .22*(((x+.21)/.16)**2+((y+.13)/.32)**2 < 1)
    phantom += .065*np.cos(80*x)*(x*x+y*y < .19)
    np.savez_compressed(out/"inputs.npz", clean=clean, t=t, noise=noise, tc=tc, chirp=chirp, phantom=phantom)
    fig, ax = plt.subplots(1, 3, figsize=(12, 3.4), layout="constrained")
    ax[0].plot(t, clean); ax[0].set(title="Clean transient", xlabel="Time (s)")
    ax[1].plot(tc, chirp, lw=.7); ax[1].set(title="5–45 Hz chirp", xlabel="Time (s)")
    ax[2].imshow(phantom, cmap="gray", vmin=0, vmax=1); ax[2].set_title("Synthetic phantom"); ax[2].axis("off")
    figure(fig, "inputs")
    save("manifest", dict(seed=20261209, synthetic=True, transient_samples=4096, chirp_samples=1024, chirp_sample_rate=512, phantom_shape=[256,256]))


def dwt(data):
    x, t, n = (data[k] for k in ("clean", "t", "noise"))
    rows = []
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.6), layout="constrained")
    a.plot(t, x, c="black", label="Clean", lw=1)
    for i, wave in enumerate(("db4", "sym6", "coif3")):
        mode = "periodization"
        c = pywt.wavedec(x, wave, mode=mode, level=5)
        reconstructed = pywt.waverec(c, wave, mode=mode)
        row = dict(wavelet=wave, reconstruction_error=float(np.max(np.abs(x-reconstructed))),
                   parseval_relative_error=float(abs(sum(np.dot(k,k) for k in c)/np.dot(x,x)-1)), trials=[])
        for snr in (5, 10, 20):
            noisy = x+n*np.linalg.norm(x)*10**(-snr/20)
            c = pywt.wavedec(noisy, wave, mode=mode, level=5)
            threshold = np.median(np.abs(c[-1]))/.67448975*np.sqrt(2*np.log(x.size))
            trial = {"input_snr_db":snr}
            for kind in ("soft", "hard"):
                result = pywt.waverec([c[0], *(pywt.threshold(w, threshold, kind) for w in c[1:])], wave, mode=mode)
                trial[kind+"_gain_db"] = float(20*np.log10(np.linalg.norm(x)/np.linalg.norm(x-result))-snr)
                if i==0 and snr==5 and kind=="soft":
                    a.plot(t, noisy, alpha=.25, lw=.6, label="5 dB input")
                    a.plot(t, result, label="db4 soft")
            row["trials"].append(trial)
        rows.append(row)
        b.bar(np.arange(3)+.23*(i-1), [q["soft_gain_db"] for q in row["trials"]], width=.23, label=wave)
    a.set(title="Transient denoising", xlabel="Time (s)"); a.legend()
    b.axhline(3, color="gray", ls=":"); b.set(xticks=range(3), xticklabels=[5,10,20], xlabel="Input SNR (dB)", ylabel="Soft-threshold gain (dB)"); b.legend()
    save("dwt", rows); figure(fig, "dwt")


def cwt(data):
    t, signal = data["tc"], data["chirp"]
    f = np.arange(3, 61, .25)
    wave = "cmor1.5-1.0"
    scales = pywt.central_frequency(wave)*512/f
    z, f = pywt.cwt(signal, scales, wave, sampling_period=1/512, method="fft")
    power = np.abs(z)**2/scales[:,None]
    ridge = f[np.argmax(power, axis=0)]
    truth = 5+20*t
    interior = (t >= .25)&(t <= 1.75)
    error = float(np.median(np.abs(ridge[interior]-truth[interior])))
    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    im = ax.pcolormesh(t, f, power, shading="auto", cmap="magma")
    ax.plot(t, truth, c="white", ls="--", label="Analytic frequency")
    ax.plot(t, ridge, c="cyan", lw=.85, label="Detected ridge")
    ax.axvspan(0,.25, alpha=.18, color="gray"); ax.axvspan(1.75,2, alpha=.18, color="gray")
    ax.set(xlabel="Time (s)", ylabel="Frequency (Hz)", title="Morlet CWT of synthetic chirp"); ax.legend()
    fig.colorbar(im, label="Scale-normalized power")
    save("cwt", dict(interior_median_error_hz=error)); figure(fig, "cwt")


def compression(data):
    x = data["phantom"]
    c = pywt.wavedec2(x, "db4", mode="periodization", level=4)
    a, slices = pywt.coeffs_to_array(c)
    ix = np.argsort(-np.abs(a.ravel()), kind="stable")
    fig, axes = plt.subplots(1, 5, figsize=(12, 3), layout="constrained")
    axes[0].imshow(x, cmap="gray", vmin=0, vmax=1); axes[0].set_title("Original")
    rows = []
    for ax, portion in zip(axes[1:], (.02,.05,.10,.25)):
        keep = ix[:round(a.size*portion)]
        selected = np.zeros(a.size); selected[keep] = a.ravel()[keep]
        coefficients = pywt.array_to_coeffs(selected.reshape(a.shape), slices, output_format="wavedec2")
        image = pywt.waverec2(coefficients, "db4", mode="periodization")
        psnr = float(-10*np.log10(np.mean((image-x)**2)))
        rows.append(dict(fraction=portion, energy_retained=float(np.sum(selected**2)/np.sum(a**2)), psnr_db=psnr))
        ax.imshow(image, cmap="gray", vmin=0, vmax=1); ax.set_title(f"{portion:.0%} · {psnr:.1f} dB")
    for ax in axes: ax.axis("off")
    save("compression",rows); figure(fig,"compression")


def report():
    d, c, p = [json.loads((out/f"{n}.json").read_text()) for n in ("dwt","cwt","compression")]
    checks = dict(
        reconstruction=all(x["reconstruction_error"]<=1e-12 for x in d),
        parseval=all(x["parseval_relative_error"]<=1e-12 for x in d),
        denoising=all(t["soft_gain_db"]>=3 for x in d for t in x["trials"] if t["input_snr_db"] in (5,10)),
        ridge=c["interior_median_error_hz"]<=1.5,
        compaction=p[2]["energy_retained"]>=.95,
        psnr_monotonic=all(x["psnr_db"]<y["psnr_db"] for x,y in zip(p,p[1:])),
    )
    save("validation",checks)
    with (out/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f); w.writerow(["check","passes"]);w.writerows(checks.items())
    print(json.dumps(checks))


mode=sys.argv[1]
if mode=="inputs": inputs()
elif mode=="report": report()
else:
    with np.load(out/"inputs.npz") as data:
        {"dwt":dwt, "cwt":cwt, "compression":compression}[mode](data)
