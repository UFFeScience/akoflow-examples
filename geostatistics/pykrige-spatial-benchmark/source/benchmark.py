"""Synthetic kriging benchmark with independently runnable branches."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from pykrige.ok import OrdinaryKriging
from pykrige.ok3d import OrdinaryKriging3D
from pykrige.uk import UniversalKriging

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
GRID = np.linspace(0, 10, 50)
ZGRID = np.linspace(0, 10, 15)


def field(name, p):
    x, y = p[:2]
    if name == "ordinary":
        return np.sin(x / 2) * np.cos(y / 2)
    if name == "drift":
        return 2*x - 1.5*y + 5 + 0.15*np.sin(x)*np.cos(y)
    if name == "anisotropy":
        th = np.deg2rad(35)
        u, v = np.cos(th)*x + np.sin(th)*y, -np.sin(th)*x + np.cos(th)*y
        return np.sin(u/3)*np.cos(v)
    return np.sin(x/2) + np.cos(y/2) + 0.7*np.sin(p[2]/2)


def stage():
    rng = np.random.default_rng(42)
    data = {}
    for name, dim, n in [("ordinary", 2, 150), ("drift", 2, 150),
                         ("anisotropy", 2, 180), ("volume", 3, 200)]:
        p = rng.uniform(0, 10, (dim, n))
        data.update({name: p, name+"_values": field(name, p),
                     name+"_folds": rng.permutation(n) % 5})
    np.savez_compressed(OUT/"dataset.npz", **data)


def stats(y, pred):
    err = pred-y
    return dict(rmse=float(np.sqrt(np.mean(err**2))), mae=float(np.mean(abs(err))),
                r2=float(1-np.sum(err**2)/np.sum((y-y.mean())**2)), bias=float(err.mean()))


def branch(name):
    source = np.load(OUT/"dataset.npz")
    p, y, folds = (source[name+k] for k in ("", "_values", "_folds"))
    variants = {
        "ordinary": [(v, OrdinaryKriging, {}) for v in ("spherical", "exponential", "gaussian")],
        "drift": [("ordinary", OrdinaryKriging, {}), ("universal", UniversalKriging, {"drift_terms": ["regional_linear"]})],
        "anisotropy": [("isotropic", OrdinaryKriging, {}), ("anisotropic", OrdinaryKriging, {"anisotropy_scaling": 3, "anisotropy_angle": 35})],
        "volume": [("ordinary_3d", OrdinaryKriging3D, {})],
    }[name]
    arrays, metrics = {}, {}
    for label, cls, kw in variants:
        model = label if name == "ordinary" else "spherical"
        settings = dict(variogram_model=model, pseudo_inv=True, **kw)
        if label == "spherical" and name == "ordinary":
            settings["variogram_parameters"] = {"sill": float(y.var()), "range": 4., "nugget": 0.}
        pred = np.empty_like(y)
        for fold in range(5):
            train = folds != fold
            fit = cls(*p[:, train], y[train], **settings)
            pred[~train] = fit.execute("points", *p[:, ~train])[0]
        fit = cls(*p, y, **settings)
        nodes = [ZGRID]*3 if name == "volume" else [GRID]*2
        grid, var = map(np.asarray, fit.execute("grid", *nodes))
        observed, observed_var = fit.execute("points", *p)
        arrays.update({label: grid, label+"_variance": var, label+"_cv": pred})
        metrics[label] = dict(stats(y, pred), variance_min=float(var.min()),
                              finite=bool(np.isfinite(grid).all() and np.isfinite(var).all()),
                              exact_error=float(np.max(abs(observed-y))),
                              sample_variance_abs=float(np.max(abs(observed_var))))
    np.savez_compressed(OUT/(name+".npz"), **arrays)
    (OUT/(name+".json")).write_text(json.dumps(metrics, indent=2, allow_nan=False))


def render():
    data = np.load(OUT/"dataset.npz")
    names = ("ordinary", "drift", "anisotropy", "volume")
    m = {n: json.loads((OUT/(n+".json")).read_text()) for n in names}
    ok, uk = (m["drift"][k] for k in ("ordinary", "universal"))
    ref = m["ordinary"]["spherical"]
    checks = dict(
        exactness=ref["exact_error"] <= 1e-8 and ref["sample_variance_abs"] <= 1e-8
        and ref["variance_min"] >= -1e-12,
        drift_gain=uk["rmse"] <= .8*ok["rmse"],
        drift_bias=abs(uk["bias"]) <= .05*np.std(data["drift_values"]),
        anisotropy=m["anisotropy"]["anisotropic"]["rmse"] < m["anisotropy"]["isotropic"]["rmse"],
        volume_r2=m["volume"]["ordinary_3d"]["r2"] >= .85,
        volume_variance=m["volume"]["ordinary_3d"]["variance_min"] >= -1e-12
        and m["volume"]["ordinary_3d"]["finite"],
    )
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.5), layout="constrained")
    xx, yy = np.meshgrid(GRID, GRID)
    result = np.load(OUT/"ordinary.npz")
    for ax, arr, title in zip(axes, [field("ordinary", (xx, yy)), result["spherical"],
                                     result["spherical_variance"]],
                              ["Known field + samples", "Spherical kriging", "Kriging variance"]):
        artist = ax.imshow(arr, extent=[0, 10, 0, 10], origin="lower", cmap="viridis")
        ax.set_title(title)
        fig.colorbar(artist, ax=ax, shrink=.75)
    axes[0].scatter(*data["ordinary"], color="white", s=4, alpha=.7)
    fig.savefig(OUT/"field.png", dpi=150)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), layout="constrained")
    for ax, group in zip(axes, ("ordinary", "drift")):
        for label, scores in m[group].items():
            fit = np.load(OUT/(group+".npz"))[label+"_cv"]
            ax.scatter(data[group+"_values"], fit, s=9, alpha=.55,
                       label=f"{label} · RMSE {scores['rmse']:.3f}")
        lo, hi = np.min(data[group+"_values"]), np.max(data[group+"_values"])
        ax.plot([lo, hi], [lo, hi], color="black", lw=1)
        ax.set(xlabel="Known value", ylabel="Held-out prediction", title=group.title())
        ax.legend(fontsize=8)
    fig.savefig(OUT/"cross-validation.png", dpi=150)
    plt.close(fig)
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.5), layout="constrained")
    aniso = np.load(OUT/"anisotropy.npz")
    volume = np.load(OUT/"volume.npz")
    for ax, arr, title in zip(axes, [aniso["isotropic"]-field("anisotropy", (xx, yy)),
                                     aniso["anisotropic"]-field("anisotropy", (xx, yy)),
                                     volume["ordinary_3d"][7]],
                              ["Isotropic residual", "Anisotropic residual", "3D estimate at z=5"]):
        kw = dict(cmap="coolwarm", vmin=-1, vmax=1) if "residual" in title else dict(cmap="viridis")
        fig.colorbar(ax.imshow(arr, origin="lower", extent=[0, 10, 0, 10], **kw), ax=ax, shrink=.75)
        ax.set_title(title)
    fig.savefig(OUT/"anisotropy-volume.png", dpi=150)
    (OUT/"validation.json").write_text(json.dumps(dict(checks={k:bool(v) for k,v in checks.items()},
                                                       metrics=m), indent=2))


step = sys.argv[1]
if step == "stage":
    stage()
elif step == "render":
    render()
else:
    branch(step)
