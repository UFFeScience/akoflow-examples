"""Seeded spectral graph benchmarks using PyGSP."""
from pathlib import Path
import csv
import json
import sys

import matplotlib.pyplot as plt
import numpy as np
from pygsp import filters, graphs

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEED = 42
BRANCHES = ("heat", "chebyshev", "denoise")


def write(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def sensor():
    g = graphs.Sensor(N=256, seed=SEED)
    g.compute_fourier_basis()
    return g


def stage():
    g = sensor()
    rng = np.random.default_rng(SEED)
    coeff = np.zeros(g.N)
    coeff[1:15] = rng.normal(size=14)
    clean = g.igft(coeff)
    noise = rng.normal(size=g.N)
    noisy = clean + noise * (np.linalg.norm(clean) / np.linalg.norm(noise)) * 10**(-5/20)
    impulse = np.zeros(g.N)
    impulse[np.argmin(np.linalg.norm(g.coords - 0.5, axis=1))] = 1
    np.savez(OUT / "signals.npz", clean=clean, noisy=noisy, impulse=impulse, coords=g.coords)
    write("manifest.json", {"seed": SEED, "vertices": g.N, "grid": [16, 16], "synthetic": True})


def heat():
    g = sensor()
    impulse = np.load(OUT / "signals.npz")["impulse"]
    scales = [1, 5, 20, 50]
    y = filters.Heat(g, scale=scales).filter(impulse, method="exact")
    energies = np.einsum("ij,ij->j", y, g.L @ y)
    parseval = abs(np.linalg.norm(g.gft(impulse)) / np.linalg.norm(impulse) - 1)
    np.savez(OUT / "heat.npz", values=y, coords=g.coords, scales=scales)
    write("heat.json", {"parseval_relative_error": parseval, "energy": energies.tolist()})


def chebyshev():
    g = graphs.Grid2d(16, 16)
    g.compute_fourier_basis()
    impulse = np.zeros(g.N)
    impulse[8 * 16 + 8] = 1
    orders = [5, 10, 20, 40]
    errors = {}
    for name, kernel in {"Heat": filters.Heat(g, scale=10), "MexicanHat": filters.MexicanHat(g)}.items():
        exact = kernel.filter(impulse, method="exact")
        errors[name] = [float(np.linalg.norm(kernel.filter(impulse, order=m) - exact)
                              / np.linalg.norm(exact)) for m in orders]
    write("chebyshev.json", {"order": orders, "relative_l2": errors})


def denoise():
    g = sensor()
    with np.load(OUT / "signals.npz") as data:
        clean, noisy = data["clean"], data["noisy"]
    cutoff = (g.e[14] + g.e[15]) / 2
    estimate = filters.Expwin(g, band_max=cutoff / g.lmax, slope=0.02).filter(noisy, method="exact")
    def rmse(x):
        return float(np.sqrt(np.mean((x - clean)**2)))
    before, after = rmse(noisy), rmse(estimate)
    np.savez(OUT / "denoise.npz", clean=clean, noisy=noisy, estimate=estimate, coords=g.coords,
             eigenvalues=g.e, spectral=np.abs(g.gft(np.stack([clean, noisy, estimate], axis=1)))**2)
    write("denoise.json", {"rmse_input": before, "rmse_output": after,
                          "rmse_reduction": 1 - after / before, "snr_gain_db": 20*np.log10(before/after)})


def read(name):
    return json.loads((OUT / f"{name}.json").read_text())


def report():
    h, c, d = map(read, BRANCHES)
    checks = {"parseval": h["parseval_relative_error"] <= 1e-12,
              "heat_monotonic": all(a > b for a, b in zip(h["energy"], h["energy"][1:])),
              "snr_gain": d["snr_gain_db"] >= 6, "rmse_reduction": d["rmse_reduction"] >= 0.5}
    for key, threshold in {"Heat": 1e-5, "MexicanHat": 1e-4}.items():
        series = c["relative_l2"][key]
        checks[f"{key}_monotonic"] = all(a >= b for a, b in zip(series, series[1:]))
        checks[f"{key}_final"] = series[-1] <= threshold
    write("validation.json", checks)
    write("results.json", dict(zip(BRANCHES, [h, c, d])))
    with (OUT / "convergence.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["order", *c["relative_l2"]])
        w.writerows(zip(c["order"], *c["relative_l2"].values()))


def render():
    with np.load(OUT / "heat.npz") as h:
        fig, axes = plt.subplots(1, 4, figsize=(12, 3), layout="constrained")
        for i, ax in enumerate(axes):
            im = ax.scatter(*h["coords"].T, c=h["values"][:, i], s=13,
                            vmin=0, vmax=h["values"].max(), cmap="inferno")
            ax.set(title=f"Heat scale {h['scales'][i]}", aspect="equal", xticks=[], yticks=[])
        fig.colorbar(im, ax=list(axes), label="Filtered impulse")
        fig.savefig(OUT / "heat.png", dpi=150)
        plt.close(fig)
    c = read("chebyshev")
    fig, ax = plt.subplots(layout="constrained")
    for name, errors in c["relative_l2"].items():
        ax.semilogy(c["order"], errors, "o-", label=name)
    ax.set(xlabel="Polynomial degree", ylabel="Relative L2 error")
    ax.legend()
    fig.savefig(OUT / "chebyshev.png", dpi=150)
    plt.close(fig)
    with np.load(OUT / "denoise.npz") as d:
        fig, axes = plt.subplots(1, 4, figsize=(13, 3), layout="constrained")
        keys = ["clean", "noisy", "estimate"]
        lim = max(np.max(np.abs(d[k])) for k in keys)
        for ax, key in zip(axes, keys):
            im = ax.scatter(*d["coords"].T, c=d[key], s=13, vmin=-lim, vmax=lim, cmap="coolwarm")
            ax.set(title=key.capitalize(), aspect="equal", xticks=[], yticks=[])
        fig.colorbar(im, ax=list(axes[:3]), label="Signal")
        for k, vals in zip(keys, d["spectral"].T):
            axes[3].semilogy(d["eigenvalues"], np.maximum(vals, 1e-18), label=k)
        axes[3].set(xlabel="Laplacian eigenvalue", ylabel="Mode energy")
        axes[3].legend()
        fig.savefig(OUT / "denoise.png", dpi=150)
        plt.close(fig)


if __name__ == "__main__":
    commands = {f.__name__: f for f in (stage, heat, chebyshev, denoise, report, render)}
    commands[sys.argv[1]]()
