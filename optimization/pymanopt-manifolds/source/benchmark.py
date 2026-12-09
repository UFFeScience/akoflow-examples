"""CPU manifold benchmarks against independent closed-form solutions."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
from scipy.linalg import eigh, svd
from pymanopt import Problem, function
from pymanopt.manifolds import Sphere, Stiefel, SymmetricPositiveDefinite
from pymanopt.optimizers import ConjugateGradient, SteepestDescent, TrustRegions

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
BRANCHES = ("sphere", "stiefel", "spd")


def write(name, value):
    (OUT / f"{name}.json").write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def read(name):
    return json.loads((OUT / f"{name}.json").read_text())


def orth(rng, n, m):
    return np.linalg.qr(rng.normal(size=(n, m)))[0]


def stage():
    rng = np.random.default_rng(42)
    q = orth(rng, 64, 64)
    a = (q * np.r_[np.linspace(0.1, 4.6, 63), 5]) @ q.T
    w, v = eigh(a)
    b = rng.normal(size=(48, 6))
    u, _, vt = svd(b, full_matrices=False)
    q = orth(rng, 16, 16)
    z = rng.uniform(.5, 10, (12, 16))
    points = (q[None] * z[:, None]) @ q.T
    mean = (q * np.exp(np.log(z).mean(axis=0))) @ q.T
    x = rng.normal(size=64)
    np.savez(OUT / "problems.npz", a=a, w=w[-1], v=v[:, -1], x=x/np.linalg.norm(x),
             b=b, svd=u@vt, st0=orth(rng, 48, 6), points=points, mean=mean)
    write("manifest", {"seed": 42, "sphere_dimension": 64, "stiefel_shape": [48, 6],
                       "spd_shape": [12, 16, 16], "spd_commuting": True})


def solve(m, cost, grad, x, methods, optimal, egrad=True, hess=None):
    output, histories = {}, {}
    for cls in methods:
        history = []
        @function.numpy(m)
        def gradient(point):
            g = grad(point)
            rg = m.euclidean_to_riemannian_gradient(point, g) if egrad else g
            history.append([float(m.norm(point, rg)), abs(float(cost(point) - optimal))])
            return g
        kwargs = {("euclidean_gradient" if egrad else "riemannian_gradient"): gradient}
        if hess:
            kwargs["euclidean_hessian"] = function.numpy(m)(hess)
        p = Problem(m, function.numpy(m)(cost), **kwargs)
        r = cls(verbosity=0, min_gradient_norm=1e-9, max_iterations=750).run(p, initial_point=x.copy())
        output[cls.__name__] = (r.point, dict(iterations=r.iterations, seconds=r.time,
                                              gradient_norm=r.gradient_norm, cost=r.cost,
                                              stopping_criterion=r.stopping_criterion))
        histories[cls.__name__] = history
    return output, histories


def sphere():
    with np.load(OUT / "problems.npz") as d:
        a,w,v,x = (d[key] for key in ("a","w","v","x"))
    result, trace = solve(Sphere(64), lambda x: -x@a@x, lambda x: -2*a@x,
                          x, (TrustRegions, SteepestDescent), -w, hess=lambda x,u: -2*a@u)
    metrics = {}
    for name,(x,r) in result.items():
        metrics[name] = dict(r, eigenvalue_error=abs((-r["cost"]-w)/w),
                             norm_error=abs(np.linalg.norm(x)-1), alignment_error=abs(1-abs(x@v)))
    write("sphere", dict(metrics=metrics, trace=trace))


def stiefel():
    with np.load(OUT / "problems.npz") as d:
        b,exact,x = (d[key] for key in ("b","svd","st0"))
    def cost(x):
        return -np.sum(b*x)
    result, trace = solve(Stiefel(48,6), cost, lambda x: -b, x, (TrustRegions,),
                          cost(exact), hess=lambda x,u: np.zeros_like(u))
    x,r = result["TrustRegions"]
    write("stiefel", dict(metrics={"TrustRegions": dict(r, objective_gap=abs(cost(x)-cost(exact)),
          orthogonality_error=np.linalg.norm(x.T@x-np.eye(6)))}, trace=trace))


def spd():
    with np.load(OUT / "problems.npz") as d:
        points,exact = d["points"], d["mean"]
    m = SymmetricPositiveDefinite(16)
    def cost(x):
        return float(.5*np.mean([m.dist(x,p)**2 for p in points]))
    def grad(x):
        return -np.mean([m.log(x,p) for p in points], axis=0)
    result, trace = solve(m, cost, grad, np.eye(16), (ConjugateGradient,), cost(exact), egrad=False)
    x,r = result["ConjugateGradient"]
    write("spd", dict(metrics={"ConjugateGradient": dict(r, minimum_eigenvalue=np.linalg.eigvalsh(x)[0],
          symmetry_error=np.linalg.norm(x-x.T), relative_error=np.linalg.norm(x-exact)/np.linalg.norm(exact))},
          trace=trace))


def report():
    runs = {name: read(name)["metrics"] for name in BRANCHES}
    a,b,c = (runs[k] for k in BRANCHES)
    checks = {}
    for key,r in a.items():
        for field,limit in (("eigenvalue_error",1e-10),("norm_error",1e-12),("alignment_error",1e-10)):
            checks[f"sphere_{key}_{field}"] = r[field] <= limit
    checks["sphere_fewer_iterations"] = a["TrustRegions"]["iterations"] < a["SteepestDescent"]["iterations"]
    r = b["TrustRegions"]
    checks.update(stiefel_orthogonality=r["orthogonality_error"] <= 1e-10,
                  stiefel_objective=r["objective_gap"] <= 1e-8)
    r = c["ConjugateGradient"]
    checks.update(spd_positive=r["minimum_eigenvalue"] > 0, spd_symmetry=r["symmetry_error"] <= 1e-12,
                  spd_error=r["relative_error"] <= 1e-6, spd_gradient=r["gradient_norm"] <= 1e-6)
    write("results", runs)
    write("validation", checks)
    with (OUT/"convergence.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["manifold","solver","evaluation","gradient_norm","objective_gap"])
        for name in BRANCHES:
            for solver,trace in read(name)["trace"].items():
                writer.writerows((name,solver,i,*values) for i,values in enumerate(trace,1))


def render():
    fig, axes = plt.subplots(2,3,figsize=(11,6),layout="constrained")
    for j,name in enumerate(BRANCHES):
        for solver, trace in read(name)["trace"].items():
            for i in range(2):
                axes[i,j].semilogy(np.maximum(np.array(trace)[:,i],1e-17), "o-", ms=2, label=solver)
        axes[0,j].set_title(name.capitalize())
        axes[0,j].legend()
        axes[1,j].set_xlabel("Gradient evaluation (zero-based)")
    axes[0,0].set_ylabel("Riemannian gradient norm")
    axes[1,0].set_ylabel("Absolute objective gap")
    fig.savefig(OUT/"manifolds.png",dpi=150)
    plt.close(fig)
    metrics = read("sphere")["metrics"]
    fig, axes = plt.subplots(1,2,figsize=(8,3.5),layout="constrained")
    for ax,field,label in zip(axes,("iterations","seconds"),("Solver iterations","Solver wall time (s)")):
        ax.bar(list(metrics),[m[field] for m in metrics.values()],color=["#33658a","#db7b2b"])
        ax.set_ylabel(label)
    fig.savefig(OUT/"sphere-solvers.png",dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    {f.__name__: f for f in (stage,sphere,stiefel,spd,report,render)}[sys.argv[1]]()
