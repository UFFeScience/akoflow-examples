"""Measure signal and control diagnostics on generated strain."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from gwpy.timeseries import TimeSeries
from scipy.signal import welch

out = Path("outputs")
with np.load(out / "strain.npz") as archive:
    signal, noise, template = (archive[k] for k in ("signal", "noise", "template"))
    fs = int(archive["fs"])
t = np.arange(len(noise)) / fs
control = TimeSeries(noise, sample_rate=fs)


def save(name, metrics, fig):
    fig.savefig(out / f"{name}.png", dpi=140, bbox_inches="tight")
    (out / f"{name}.json").write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n")


def whiten():
    asd = control.asd(4, 2, method="median")
    background = ((t < 6) | (t > 10)) & (t > 2) & (t < 14)
    fig, axes = plt.subplots(2, 1, figsize=(9, 6), layout="constrained")
    axes[0].loglog(asd.frequencies.value[1:], asd.value[1:])
    axes[0].set(xlabel="Frequency (Hz)", ylabel="ASD (synthetic units / √Hz)")
    stats = {}
    for name, values in (("injection", signal), ("control", noise)):
        white = TimeSeries(values, sample_rate=fs).whiten(asd=asd).bandpass(30, 350).value
        peak = np.argmax(np.where((t > 2) & (t < 14), np.abs(white), 0))
        stats[name] = dict(peak_time_s=float(t[peak]), peak=float(abs(white[peak])),
                           band_limited_background_std=float(white[background].std()))
        axes[1].plot(t, white, label=name, linewidth=0.7, alpha=0.8)
    axes[1].set(xlim=(6, 9), xlabel="Time (s)", ylabel="Whitened, 30–350 Hz")
    axes[1].legend()
    save("whitening", stats, fig)


def qtransform():
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained")
    stats = {}
    for ax, (name, values) in zip(axes, (("injection", signal), ("control", noise))):
        ts = TimeSeries(values, sample_rate=fs)
        result = ts.q_transform(frange=(30, 350), qrange=(4, 32), outseg=(6, 10),
                                gps=8, search=4, whiten=True, logf=True)
        energy = np.asarray(result.value)
        row, col = np.unravel_index(energy.argmax(), energy.shape)
        time, frequency = result.times.value, result.frequencies.value
        stats[name] = dict(peak_energy=float(energy[row, col]), time_s=float(time[row]),
                           frequency_hz=float(frequency[col]))
        artist = ax.pcolormesh(time, frequency, energy.T, vmin=0, vmax=25,
                               shading="auto", cmap="magma")
        ax.set(title=name.title(), xlabel="Time (s)", ylabel="Frequency (Hz)", yscale="log")
    fig.colorbar(artist, ax=axes, label="Normalized Q-transform energy")
    save("qtransform", stats, fig)


def matched():
    freq, psd = welch(noise, fs=fs, nperseg=fs*4, noverlap=fs*2)
    exact = np.fft.rfftfreq(len(noise), 1/fs)
    valid = (exact >= 30) & (exact <= 350)
    weight = np.zeros_like(exact)
    weight[valid] = 1 / np.interp(exact[valid], freq, psd)
    h = np.fft.rfft(template)
    norm = np.sqrt(4 / (fs * len(noise)) * np.sum(np.abs(h)**2 * weight))
    fig, ax = plt.subplots(figsize=(9, 4), layout="constrained")
    stats = {}
    display_time = t - 8
    for name, values in (("injection", signal), ("control", noise)):
        z = np.fft.fftshift(np.fft.irfft(np.fft.rfft(values) * np.conj(h) * weight))
        snr = 2 / fs * z / norm
        index = np.argmax(np.abs(snr))
        stats[name] = dict(peak_snr=float(abs(snr[index])), lag_s=float(display_time[index]),
                           template_peak_time_s=float(8+display_time[index]))
        ax.plot(display_time, snr, label=name, linewidth=0.8)
    ax.set(xlim=(-2, 2), xlabel="Lag relative to injection (s)", ylabel="Matched-filter SNR")
    ax.legend()
    save("matched-filter", stats, fig)


{"whitening": whiten, "qtransform": qtransform, "matched": matched}[sys.argv[1]]()
