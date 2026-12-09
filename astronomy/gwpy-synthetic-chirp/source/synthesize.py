"""Generate the reproducible strain and matched noise control."""
from pathlib import Path

import numpy as np
from scipy.signal import chirp

fs = 2048
n = fs * 16
time = np.arange(n) / fs
rng = np.random.default_rng(42)
frequency = np.fft.rfftfreq(n, 1 / fs)
shape = np.sqrt(1 + (30 / np.maximum(frequency, 2)) ** 4 + (frequency / 350) ** 2)
spectrum = np.fft.rfft(rng.standard_normal(n)) * shape
spectrum[0] = 0
noise = np.fft.irfft(spectrum, n)
# An increasing envelope places the loudest part of the chirp near 8 s.
template = np.zeros(n)
mask = (time >= 6.75) & (time < 8.05)
u = (time[mask] - 6.75) / 1.30
envelope = u ** 3 * np.minimum(1.0, (1.0 - u) / 0.07)
template[mask] = envelope * chirp(time[mask] - 6.75, f0=40, t1=1.30, f1=220,
                                  method="quadratic")
# Scale the injection using the RMS in the chirp band.
band = (frequency >= 40) & (frequency <= 220)
band_noise = np.fft.irfft(spectrum * band, n)
template *= 6 * band_noise.std() / np.max(np.abs(template))
out = Path("outputs")
out.mkdir(exist_ok=True)
np.savez_compressed(out / "strain.npz", signal=noise + template, noise=noise,
                    template=template, fs=fs)
