"""AutoPDEx 2D Poisson study: mesh convergence, diffusivity sweep and zero-source null (synthetic data only)."""
import csv, glob, hashlib, json, os, sys, tarfile, time
import numpy as np
import jax
import jax.numpy as jnp
import flax
from autopdex import seeder, geometry, solver, utility, models, spaces, mesher

jax.config.update("jax_enable_x64", True)
OUT = "outputs"
os.makedirs(OUT, exist_ok=True)
NS = [8, 16, 32]
KAPPAS = [0.5, 1.0, 2.0, 4.0]
N_SWEEP = 16
PTS = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
GAUSS = np.array([-np.sqrt(3 / 5), 0.0, np.sqrt(3 / 5)]); GW = np.array([5 / 9, 8 / 9, 5 / 9])


def locate(name):
    p = os.path.join(OUT, name)
    if os.path.exists(p):
        return p
    hits = glob.glob(os.path.join("inputs", "**", name), recursive=True)
    if hits:
        return hits[0]
    raise SystemExit("Missing input " + name)


def exact(x, y):
    return np.sin(np.pi * x) * np.sin(np.pi * y)


def solve(n, kappa, source_scale):
    """Q1 finite elements; -kappa lap u = source_scale*2 pi^2 sin sin; homogeneous Dirichlet. Returns coords, elems, u."""
    coords, elems = mesher.structured_mesh((n, n), PTS, "quad")
    nc = {"phi": coords}; cn = {"phi": elems}
    sdf = lambda x: geometry.psdf_polygon(x, PTS)
    dn = geometry.in_sdfs(nc["phi"], sdf)
    dd = {"phi": dn}
    dc = utility.dict_zeros_like(dd, dtype=jnp.float64)

    def integrand(x_int, ansatz, settings, static_settings, elem_number, set):
        x = ansatz["physical coor"](x_int)
        phi_fun = ansatz["phi"]
        phi = phi_fun(x_int)
        dphi = jax.jacrev(phi_fun)(x_int)
        f = source_scale * 2.0 * jnp.pi ** 2 * jnp.sin(jnp.pi * x[0]) * jnp.sin(jnp.pi * x[1])
        return 0.5 * kappa * dphi @ dphi - f * phi

    pot = models.mixed_reference_domain_potential(integrand, {"phi": spaces.fem_iso_line_quad_brick},
                                                  *seeder.gauss_legendre_nd(dimension=2, order=3), "phi")
    ss = flax.core.FrozenDict({"assembling mode": ("user potential",), "solution structure": ("nodal imposition",),
                               "model": (pot,), "solver type": "newton", "solver backend": "scipy",
                               "solver": "lapack", "verbose": 0})
    st = {"connectivity": (cn,), "dirichlet dofs": dd, "node coordinates": nc, "dirichlet conditions": dc}
    dofs = solver.solver(utility.dict_zeros_like(dd, dtype=jnp.float64), st, ss)[0]
    return np.asarray(coords), np.asarray(elems), np.asarray(dofs["phi"]).reshape(-1)


def l2_error(coords, elems, u):
    """Discrete L2 error against sin*sin with 3x3 Gauss on bilinear elements (element nodes in counter-clockwise order)."""
    err2 = 0.0
    for xi, wx in zip(GAUSS, GW):
        for eta, wy in zip(GAUSS, GW):
            N = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
            dN = 0.25 * np.array([[-(1 - eta), -(1 - xi)], [(1 - eta), -(1 + xi)], [(1 + eta), (1 + xi)], [-(1 + eta), (1 - xi)]])
            X = coords[elems]
            xp = X[:, :, 0] @ N; yp = X[:, :, 1] @ N
            J = np.einsum("enk,nl->ekl", X, dN)
            det = np.abs(J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0])
            uh = u[elems] @ N
            err2 += np.sum(wx * wy * det * (uh - exact(xp, yp)) ** 2)
    return float(np.sqrt(err2))


def wcsv(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(header); w.writerows(rows)


def prepare():
    cfg = {"library": "autopdex==1.2.0", "element": "Q1 (bilinear quadrilateral; quad structured mesh)", "domain": "[0,1]^2",
           "exact_solution": "sin(pi x) sin(pi y)", "source": "2 pi^2 sin(pi x) sin(pi y) (times kappa for the convergence run)",
           "mesh_sizes": NS, "kappas": KAPPAS, "sweep_n": N_SWEEP, "jax_enable_x64": True, "quadrature": "Gauss-Legendre order 3 per direction",
           "jax": jax.__version__, "numpy": np.__version__}
    with open(os.path.join(OUT, "config.json"), "w") as h:
        json.dump(cfg, h, indent=2, sort_keys=True)
    # mesh summary (deterministic)
    rows = []
    for n in NS:
        c, e = mesher.structured_mesh((n, n), PTS, "quad")
        rows.append([n, len(c), len(e), 1.0 / n])
    wcsv("meshes.csv", ["n_per_side", "nodes", "elements", "h"], rows)


def convergence():
    rows = []; errs = []
    for n in NS:
        t0 = time.time(); c, e, u = solve(n, 1.0, 1.0); t = time.time() - t0
        err = l2_error(c, e, u); errs.append(err)
        rows.append([n, 1.0 / n, err, np.max(np.abs(u)), t])
        if n == max(NS):
            np.savetxt(os.path.join(OUT, "solution_N32.csv"), np.column_stack([c, u, np.abs(u - exact(c[:, 0], c[:, 1]))]),
                       delimiter=",", header="x,y,u_h,abs_error", comments="")
    out = []
    for i, r in enumerate(rows):
        p = np.log2(errs[i - 1] / errs[i]) if i else "not applicable"
        out.append(r[:3] + [p] + r[3:])
    wcsv("mesh_convergence.csv", ["n_per_side", "h", "l2_error", "order_vs_previous", "max_abs_u", "solve_seconds_incl_jit"], out)


def sweep():
    rows = []
    for k in KAPPAS:  # fixed physical source f = 2 pi^2 sin sin for every kappa
        c, e, u = solve(N_SWEEP, k, 1.0)
        m = float(np.max(np.abs(u)))
        rows.append([k, m, k * m])
    ref = rows[1][2]
    wcsv("diffusivity_sweep.csv", ["kappa", "max_abs_u", "kappa_times_max_abs_u", "rel_dev_from_kappa1"],
         [r + [abs(r[2] - ref) / ref] for r in rows])


def nullcontrol():
    # source_scale=0 -> f = 0
    c, e, u = solve(N_SWEEP, 1.0, 0.0)
    with open(os.path.join(OUT, "null_control.json"), "w") as h:
        json.dump({"n": N_SWEEP, "kappa": 1.0, "max_abs_u": float(np.max(np.abs(u))), "nodes": int(len(u))}, h, indent=2)


def aggregate():
    conv = list(csv.DictReader(open(locate("mesh_convergence.csv"))))
    sw = list(csv.DictReader(open(locate("diffusivity_sweep.csv"))))
    nl = json.load(open(locate("null_control.json")))
    e = [float(r["l2_error"]) for r in conv]
    p = float(np.log2(e[1] / e[2]))
    dev = max(float(r["rel_dev_from_kappa1"]) for r in sw)
    # also spread: (max-min)/mean of kappa*||u||inf
    vals = [float(r["kappa_times_max_abs_u"]) for r in sw]
    spread = (max(vals) - min(vals)) / (sum(vals) / len(vals))
    crit = {
        "C1a_monotone_error_decrease": {"pass": bool(e[2] < e[1] < e[0]), "observed": e},
        "C1b_order_16_to_32_in_[1.85,2.15]": {"pass": bool(1.85 <= p <= 2.15), "observed": p},
        "C2_kappa_scaling_rel_dev_<=1e-8": {"pass": bool(max(dev, spread) <= 1e-8), "observed_max_dev_from_kappa1": dev, "observed_relative_spread": spread},
        "C3_null_max_abs_u_<=1e-12": {"pass": bool(nl["max_abs_u"] <= 1e-12), "observed": nl["max_abs_u"]},
    }
    rep = {"criteria": crit, "all_pass": all(v["pass"] for v in crit.values()), "order_8_to_16": float(np.log2(e[0] / e[1]))}
    with open(os.path.join(OUT, "validation_report.json"), "w") as h:
        json.dump(rep, h, indent=2, sort_keys=True)
    rows = [[k, v["pass"]] for k, v in crit.items()]
    wcsv("metrics_summary.csv", ["criterion", "pass"], rows)


def render():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    conv = list(csv.DictReader(open(locate("mesh_convergence.csv"))))
    sw = list(csv.DictReader(open(locate("diffusivity_sweep.csv"))))
    sol = np.genfromtxt(locate("solution_N32.csv"), delimiter=",", names=True)
    n = int(round(np.sqrt(len(sol))))
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.6))
    for a, key, title in ((ax[0], "u_h", "u_h (N=32)"), (ax[1], "abs_error", "|u_h - u*| (N=32)")):
        im = a.tricontourf(sol["x"], sol["y"], sol[key], 30, cmap="viridis"); fig.colorbar(im, ax=a); a.set_title(title); a.set_aspect("equal")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "poisson_solution_N32.png"), dpi=130); plt.close(fig)
    h = np.array([float(r["h"]) for r in conv]); e = np.array([float(r["l2_error"]) for r in conv])
    fig, a = plt.subplots(figsize=(5.5, 4.6))
    a.loglog(h, e, "o-", label="L2 error"); a.loglog(h, e[0] * (h / h[0]) ** 2, "k--", label="O(h^2) reference")
    a.set_xlabel("h = 1/N"); a.set_ylabel("L2 error"); a.legend(); a.set_title("Mesh convergence"); a.grid(True, which="both", alpha=.3)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "mesh_convergence.png"), dpi=130); plt.close(fig)
    k = np.array([float(r["kappa"]) for r in sw]); m = np.array([float(r["max_abs_u"]) for r in sw])
    fig, a = plt.subplots(figsize=(5.5, 4.6))
    a.loglog(k, m, "o-", label="||u_kappa||_inf"); a.loglog(k, m[1] / k * k[1], "k--", label="1/kappa")
    a.set_xlabel("kappa"); a.set_ylabel("peak solution"); a.legend(); a.set_title("Inverse diffusivity scaling (N=16)")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "diffusivity_scaling.png"), dpi=130); plt.close(fig)
    files = ["config.json", "meshes.csv", "mesh_convergence.csv", "diffusivity_sweep.csv", "null_control.json", "solution_N32.csv",
             "metrics_summary.csv", "validation_report.json", "poisson_solution_N32.png", "mesh_convergence.png", "diffusivity_scaling.png"]
    tmp = os.path.join(OUT, "bundle"); os.makedirs(tmp, exist_ok=True)
    import shutil
    for f in files:
        p = os.path.join(OUT, f) if os.path.exists(os.path.join(OUT, f)) else locate(f)
        shutil.copy(p, os.path.join(tmp, f))
    with tarfile.open(os.path.join(OUT, "results-bundle.tar.gz"), "w:gz") as t:
        for f in files:
            t.add(os.path.join(tmp, f), arcname=f)


if __name__ == "__main__":
    {"prepare": prepare, "convergence": convergence, "sweep": sweep, "null-control": nullcontrol, "aggregate": aggregate, "render": render}[sys.argv[1]]()
