"""Cont2SAS mesh and cell weights with an explicit NumPy scattering backend."""
import json
import sys
from pathlib import Path
import numpy as np
from lib import struct_gen, scatt_cal

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
ELEMENT = {"type": "lagrangian", "order": 1}
CONTRAST = 1e-6

def generate(radius, dx, contrast=CONTRAST):
    n = int(np.ceil(radius / dx) * 2 + 4)
    length = n * dx
    nodes, cells, links, _ = struct_gen.node_cell_gen_3d(length, length, length, n, n, n, ELEMENT)
    nodes -= length / 2
    cells -= length / 2
    rho = contrast * (np.einsum("ij,ij->i", nodes, nodes) <= radius**2)
    weights = scatt_cal.pseudo_b_cal(nodes, cells, rho, links, dx**3, ELEMENT)
    return n, weights.reshape((n, n, n))

def spectrum(grid, dx, q):
    n = grid.shape[0]
    x = dx * (np.arange(n) - (n-1)/2)
    # Fibonacci directions, equal weights on the sphere.
    k = np.arange(96)
    z = 1 - (2*k+1)/len(k)
    az = np.pi*(3-np.sqrt(5))*k
    u = np.stack((np.sqrt(1-z*z)*np.cos(az), np.sqrt(1-z*z)*np.sin(az), z), axis=1)
    result = np.zeros(len(q))
    for direction in u:
        a,b,c = (np.exp(1j*q[:,None]*x[None,:]*v) for v in direction)
        amplitude = np.einsum("qi,ijk,qj,qk->q", a, grid, b, c, optimize="greedy")
        result += abs(amplitude)**2
    return result / len(u)

def analyze(grid, radius, dx, q):
    intensity = spectrum(grid, dx, q)
    x = q * radius
    exact = (3*(np.sin(x)-x*np.cos(x))/x**3)**2
    i0 = float(grid.sum()**2)
    normalized = intensity/i0
    use = (q <= .12) & (exact >= 1e-3)
    rmse = np.sqrt(np.mean((np.log10(np.maximum(normalized[use],1e-16)) - np.log10(exact[use]))**2))
    guinier = q*radius <= .65
    rg = np.sqrt(-3*np.polyfit(q[guinier]**2, np.log(intensity[guinier]), 1)[0])
    rg_exact = np.sqrt(.6)*radius
    return intensity, exact, dict(radius=radius, spacing=dx, i0=i0, rmse=float(rmse),
                                 rg=float(rg), rg_exact=float(rg_exact),
                                 rg_relative_error=float(abs(rg/rg_exact-1)),
                                 sigma_effective=integrated(q,intensity))

def integrated(q, intensity, wavelength=5.0):
    # Finite Q window, unit efficiency and full azimuth.
    return float(2*np.pi*(wavelength/(2*np.pi))**2*np.trapezoid(q*intensity,q))

def dump(name, obj):
    (OUT/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")

if __name__ == "__main__":
    step = sys.argv[1]
    if step == "prepare":
        q = np.linspace(.005,.2,100)
        dump("design.json",dict(q=q.tolist(), radii=[25,50,75], spacings=[2,4,8], contrast=CONTRAST))
        for radius in (25,50,75):
            for dx in (2,4,8):
                _, grid = generate(radius,dx)
                np.savez_compressed(OUT/f"sphere-{radius}-{dx}.npz",weights=grid)
        _, grid = generate(25,8,0)
        np.savez_compressed(OUT/"uniform.npz",weights=grid)
    else:
        import csv

        def artifact(name):
            local = OUT / name
            if local.exists():
                return local
            matches = sorted(Path("inputs").rglob(name))
            if len(matches) != 1:
                raise ValueError(f"Expected one {name}, got {matches}")
            return matches[0]

        def gridfile(name):
            with np.load(artifact(name)) as data:
                return data["weights"]

        def read(name):
            return json.loads(artifact(name).read_text())

        q = np.asarray(read("design.json")["q"])
        if step == "baseline":
            grid = gridfile("sphere-50-2.npz")
            intensity, exact, row = analyze(grid, 50, 2, q)
            np.savetxt(OUT/"baseline_iq.csv",np.c_[q,intensity,exact,intensity/row["i0"]],
                       delimiter=",",header="q,intensity_a2,analytical_normalized,calculated_normalized",comments="")
            dump("baseline.json",row)
        elif step == "sweep":
            rows = [analyze(gridfile(f"sphere-{r}-{dx}.npz"),r,dx,q)[2]
                    for r in (25,50,75) for dx in (2,4,8)]
            with (OUT/"sweep_convergence.csv").open("w",newline="") as f:
                writer = csv.DictWriter(f,fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
        elif step == "null":
            intensity = spectrum(gridfile("uniform.npz"),8,q)
            dump("null_control.json",dict(max_intensity=float(np.max(abs(intensity))),
                                          sigma_effective=integrated(q,intensity)))
            np.savetxt(OUT/"null_iq.csv",np.c_[q,intensity],delimiter=",",header="q,intensity_a2",comments="")
        elif step == "report":
            baseline = read("baseline.json")
            null = read("null_control.json")
            with artifact("sweep_convergence.csv").open() as f:
                rows = [{k:float(v) for k,v in row.items()} for row in csv.DictReader(f)]
            by_radius = {r:sorted((x for x in rows if x["radius"]==r),key=lambda x:x["spacing"])
                         for r in (25,50,75)}
            convergence = {r:bool(np.all(np.diff([x["rmse"] for x in group])>=0))
                           for r,group in by_radius.items()}
            i0 = np.array([group[0]["i0"] for group in by_radius.values()])
            r6 = (np.array([25,50,75])/50)**6
            scaling = float(np.max(abs(i0/i0[1]/r6-1)))
            checks = dict(log_rmse=baseline["rmse"]<=.05,guinier=baseline["rg_relative_error"]<=.03,
                          nine_finite=len(rows)==9 and all(np.isfinite(list(row.values())).all() for row in rows),
                          monotonic=all(convergence.values()),forward_scaling=scaling<=.05,
                          null=max(null.values())<=1e-12)
            dump("validation.json",dict(checks=checks,baseline=baseline,null=null,
                                        convergence=convergence,forward_scaling_max_error=scaling))
        elif step == "render":
            import matplotlib.pyplot as plt

            grid = gridfile("sphere-50-2.npz")
            fig, ax = plt.subplots(figsize=(6,5),layout="constrained")
            img = ax.imshow(grid[:,:,grid.shape[2]//2].T/8*1e6,origin="lower",
                            extent=[-grid.shape[0],grid.shape[0]]*2,cmap="viridis")
            fig.colorbar(img,ax=ax,label="Contrast (10⁻⁶ Å⁻²)")
            ax.set(xlabel="x (Å)",ylabel="y (Å)",title="Input • homogeneous sphere, central slice")
            fig.savefig(OUT/"input.png",dpi=145)
            plt.close(fig)
            curve = np.genfromtxt(artifact("baseline_iq.csv"),delimiter=",",names=True)
            fig, axes = plt.subplots(2,1,sharex=True,figsize=(7,6),layout="constrained")
            axes[0].semilogy(q,curve["analytical_normalized"],label="Analytical sphere",lw=2)
            axes[0].semilogy(q,curve["calculated_normalized"],label="Cont2SAS mesh + NumPy",ls="--")
            axes[0].set(ylabel="I(Q) / I(0)",title="50 Å sphere • form factor")
            axes[0].legend()
            axes[1].plot(q,curve["calculated_normalized"]-curve["analytical_normalized"])
            axes[1].set(xlabel="Q (Å⁻¹)",ylabel="Signed residual")
            fig.savefig(OUT/"baseline.png",dpi=145)
            plt.close(fig)
            sweep = np.genfromtxt(artifact("sweep_convergence.csv"),delimiter=",",names=True)
            fig, axes = plt.subplots(1,3,figsize=(12,3.6),layout="constrained")
            for r in (25,50,75):
                data = sweep[sweep["radius"]==r]
                axes[0].plot(data["spacing"],data["rmse"],"o-",label=f"{r} Å")
            axes[0].legend()
            axes[0].set(xlabel="Voxel spacing (Å)",ylabel="Log RMSE",title="Resolution sweep")
            fine = sweep[sweep["spacing"]==2]
            axes[1].loglog(fine["radius"],fine["i0"],"o",label="Computed")
            axes[1].loglog(fine["radius"],fine["i0"][1]*(fine["radius"]/50)**6,"--",label="R⁶")
            axes[1].legend()
            axes[1].set(xlabel="Radius (Å)",ylabel="I(0) (Å²)",title="Forward scattering")
            null = np.genfromtxt(artifact("null_iq.csv"),delimiter=",",names=True)
            axes[2].plot(q,null["intensity_a2"])
            axes[2].set(xlabel="Q (Å⁻¹)",ylabel="Intensity (Å²)",title="Zero-contrast control",ylim=(-1e-12,1e-12))
            fig.savefig(OUT/"sweep.png",dpi=145)
            plt.close(fig)
        else:
            raise ValueError(step)
