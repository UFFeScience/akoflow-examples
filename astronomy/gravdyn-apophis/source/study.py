"""Static gravity of the published Apophis mesh and an ideal spherical control."""
from pathlib import Path
import csv
import json
import shutil
import sys

import numpy as np
import trimesh
from gravdyn.constants import GRAVITATIONAL_CONSTANT as G
from gravdyn.generate_layered_mascons import generate_layered_mascons
from gravdyn.pot_functions import batched_pot_mascon, batched_werner_potential, pot_point_mass
from gravdyn.prepare_polyhedral_model import prepare_werner_model
from gravdyn.shape_verification import shape_verification

OUT = Path("outputs")
GEOM = Path("geometry-" + sys.argv[1])
MASS = 5.3e10
DENSITY = 1.75
RADII = (1.5, 2, 3, 5, 8, 10)

def source(name):
    local = OUT / name
    if local.is_file():
        return local
    paths = list(Path("inputs").rglob(name))
    if len(paths) != 1:
        raise FileNotFoundError(f"Expected one {name}, found {paths}")
    return paths[0]

def json_out(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")

def csv_out(name, rows):
    with (OUT / name).open("w", newline="") as handle:
        w = csv.DictWriter(handle,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def write_mesh(mesh, directory):
    directory.mkdir(parents=True, exist_ok=True)
    np.savetxt(directory / "modified_v.dat", mesh.vertices)
    np.savetxt(directory / "modified_f.dat", mesh.faces, fmt="%d")

def prepare():
    dest = GEOM / "Apophis"
    dest.mkdir(parents=True,exist_ok=True)
    for f in ("shape_v.dat","shape_f.dat"):
        shutil.copyfile(Path("/app") / f,dest / f)
    # GravDyn's km^3 conversion expects g/cm^3 numerically.
    shape_verification("Apophis",MASS,DENSITY,str(GEOM),"shape_v.dat","shape_f.dat")
    mesh = trimesh.Trimesh(vertices=np.loadtxt(dest/"modified_v.dat"),
                           faces=np.loadtxt(dest/"modified_f.dat",dtype=int),process=False)
    radius = (3*mesh.volume/(4*np.pi))**(1/3)
    inertia = mesh.moment_inertia
    np.savez(OUT/"mesh.npz",vertices=mesh.vertices,faces=mesh.faces,radius=radius)
    json_out("mesh.json",dict(vertices=len(mesh.vertices),faces=len(mesh.faces),radius_km=radius,
                              rescaled_mass_kg=mesh.volume*DENSITY*1e12,
                              relative_com=float(np.linalg.norm(mesh.center_mass)/radius),
                              relative_off_diagonal=float(np.max(np.abs(inertia-np.diag(np.diag(inertia))))/np.max(np.diag(inertia))),
                              origin="safwanaljbaae/GravDyn@8cbb8e221d16a7df6112a7c9b5cd6e503f2b3fc7"))
    for f in ("shape_projection.png","shape_verification.log"):
        if (dest/f).is_file():
            shutil.copyfile(dest/f,OUT/f)

def mesh_data():
    with np.load(source("mesh.npz")) as z:
        mesh = trimesh.Trimesh(vertices=z["vertices"],faces=z["faces"],process=False)
        return mesh, float(z["radius"])

def points(radius, ratios=RADII):
    theta = np.arange(12)*np.pi/6
    vec = np.column_stack([np.cos(theta),np.sin(theta),np.zeros_like(theta)])
    return (radius*np.asarray(ratios)[:,None,None]*vec[None,:,:]).reshape(-1,3)

def werner(name, mesh, p, mu):
    write_mesh(mesh, GEOM/name)
    model = prepare_werner_model(name,base_dir=str(GEOM),verbose=False)
    u,a = batched_werner_potential(p,mu,model,batch_size=12)
    return np.asarray(u), np.linalg.norm(a,axis=-1)

def mascons(name, p, densities, output="layered_mascons.csv"):
    # Suppress redundant upstream plots; the numeric model is unchanged.
    from unittest.mock import patch
    with patch("gravdyn.generate_layered_mascons.plot_layers_by_density"), patch(
         "gravdyn.generate_layered_mascons.plot_layer_intersections"):
        frame = generate_layered_mascons(str(GEOM),name,MASS,densities,output_csv=output)
    u,a = batched_pot_mascon(p,{k:frame[k].to_numpy() for k in ("x","y","z","mu")},batch_size=12)
    return np.asarray(u), np.linalg.norm(a,axis=-1), float(frame["mass"].sum())

def canonical():
    mesh,r = mesh_data()
    p = points(r)
    pm,a = pot_point_mass(G*MASS,p)
    pm,ap = np.asarray(pm),np.linalg.norm(a,axis=-1)
    w,aw = werner("Apophis",mesh,p,G*MASS)
    m,am,_ = mascons("Apophis",p,[DENSITY]*5)
    inside = mesh.contains(p)
    csv_out("field.csv",[dict(radius_ratio=RADII[i//12],azimuth_deg=(i%12)*30,
                             outside=not bool(inside[i]),werner_u_km2_s2=w[i],
                             mascon_u_km2_s2=m[i],point_u_km2_s2=pm[i],
                             werner_a_km_s2=aw[i],mascon_a_km_s2=am[i],point_a_km_s2=ap[i])
                        for i in range(len(p))])

def sweep():
    mesh,r = mesh_data()
    probe = points(r,(2,))
    w,aw = werner("Apophis",mesh,probe,G*MASS)
    rows = []
    for n in (1,3,5):
        profiles = {"uniform":np.full(n,DENSITY),
                    "dense_core":DENSITY*(np.linspace(1.4,.6,n) if n>1 else np.ones(1)),
                    "dense_crust":DENSITY*(np.linspace(.6,1.4,n) if n>1 else np.ones(1))}
        for name,d in profiles.items():
            u,a,mass = mascons("Apophis",probe,d,output=f"mascons-{n}-{name}.csv")
            rows.append(dict(layers=n,profile=name,mass_kg=mass,mass_rel_error=abs(mass-MASS)/MASS,
                             mean_potential_rel_error=float(np.mean(np.abs((u-w)/w))),
                             mean_acceleration_rel_error=float(np.mean(np.abs((a-aw)/aw)))))
    csv_out("sweep.csv",rows)

def control():
    mesh = trimesh.creation.icosphere(subdivisions=3,radius=1.0)
    radii = np.array([1.5,2.5,5,10])
    p = np.column_stack((radii,np.zeros((len(radii),2))))
    w,aw = werner("Sphere",mesh,p,G*MASS)
    pm,a = pot_point_mass(G*MASS,p)
    analytic_u = G*MASS/radii
    analytic_a = G*MASS/radii**2
    ap = np.linalg.norm(a,axis=-1)
    csv_out("sphere.csv",[dict(radius_ratio=r,werner_u_rel_error=abs(w[i]/analytic_u[i]-1),
                               werner_a_rel_error=abs(aw[i]/analytic_a[i]-1),
                               point_u_rel_error=abs(float(pm[i])/analytic_u[i]-1),
                               point_a_rel_error=abs(ap[i]/analytic_a[i]-1))
                         for i,r in enumerate(radii)])

def read_csv(name):
    with source(name).open(newline="") as f:
        return list(csv.DictReader(f))

def errors(rows, model, kind):
    units = {"u":"km2_s2","a":"km_s2"}[kind]
    return np.array([abs(float(row[f"{model}_{kind}_{units}"])/float(row[f"werner_{kind}_{units}"])-1) for row in rows])

def report():
    mesh = json.loads(source("mesh.json").read_text())
    field,s,n = [read_csv(f) for f in ("field.csv","sweep.csv","sphere.csv")]
    part = [[row for row in field if float(row["radius_ratio"]) == r] for r in RADII]
    pm = [errors(rows,"point","u") for rows in part]
    mc = [errors(rows,"mascon","u") for rows in part]
    uniform = [float(x["mean_potential_rel_error"]) for x in s if x["profile"] == "uniform"]
    checks = dict(mesh_center_and_axes=mesh["relative_com"]<=1e-9 and mesh["relative_off_diagonal"]<=1e-8,
                  exterior_finite=len(field)==72 and all(row["outside"]=="True" and
                      all(np.isfinite(float(v)) for k,v in row.items() if k!="outside") for row in field),
                  far_point_mass=np.mean(pm[-1])<np.mean(pm[0]) and np.max(pm[-1])<=.005,
                  homogeneous_mascon_monotonic=np.all(np.diff([m.mean() for m in mc])<=0) and
                    max(np.max(m) for m in mc[2:])<=.01,
                  mass_conservation=len(s)==9 and all(float(x["mass_rel_error"])<=1e-12 for x in s),
                  uniform_layer_refinement=uniform[-1]<=uniform[0]+1e-4,
                  sphere_newton=all(max(float(row["point_u_rel_error"]),float(row["point_a_rel_error"]))<=1e-12 for row in n),
                  sphere_werner=float(n[0]["werner_u_rel_error"])<=.02 and float(n[2]["werner_u_rel_error"])<=.005)
    checks = {k:bool(v) for k,v in checks.items()}
    json_out("validation.json",dict(checks=checks,passed=sum(checks.values()),total=len(checks),
                                      point_mass_mean_near=float(pm[0].mean()),
                                      point_mass_max_far=float(pm[-1].max()),
                                      uniform_errors_at_2r=uniform))

def render():
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection
    mesh,r = mesh_data()
    fig,ax = plt.subplots(1,2,figsize=(10,4.8),layout="constrained")
    for a, axes, title in zip(ax,[(0,1),(0,2)],["Equatorial view","Meridional view"]):
        tris = mesh.vertices[mesh.faces][:,:,list(axes)]
        a.add_collection(PolyCollection(tris,facecolor="#bfd4df",edgecolor="#32546c",linewidth=.22))
        a.autoscale()
        a.set(aspect="equal",xlabel="Principal axis 1 (km)",ylabel=f"Principal axis {axes[-1]+1} (km)",title=title)
    fig.suptitle("Apophis input mesh after centering and rescaling")
    fig.savefig(OUT/"mesh.png",dpi=145)
    plt.close(fig)

    field,s,n = [read_csv(f) for f in ("field.csv","sweep.csv","sphere.csv")]
    fig,ax = plt.subplots(1,2,figsize=(10,4.4),layout="constrained")
    for a,kind,title in zip(ax,["u","a"],["Potential","Acceleration magnitude"]):
        for model,color in zip(("point","mascon"),("#b65b2d","#157f83")):
            curves = [errors([q for q in field if float(q["radius_ratio"])==ratio],model,kind) for ratio in RADII]
            a.semilogy(RADII,[100*x.mean() for x in curves],"o-",color=color,label=model)
            a.fill_between(RADII,[max(1e-9,100*x.min()) for x in curves],[100*x.max() for x in curves],color=color,alpha=.14)
        a.set(title=title,xlabel="Radius / equivalent radius",ylabel="Relative error vs. Werner (%)")
        a.grid(alpha=.2)
        a.legend()
    fig.savefig(OUT/"radial.png",dpi=145)
    plt.close(fig)

    fig,ax = plt.subplots(1,2,figsize=(10,4.4),layout="constrained")
    for prof in ("uniform","dense_core","dense_crust"):
        subset=[q for q in s if q["profile"]==prof]
        ax[0].plot([int(q["layers"]) for q in subset],[100*float(q["mean_potential_rel_error"]) for q in subset],"o-",label=prof)
    ax[0].set(title="Layered mascons at 2 equivalent radii",xlabel="Radial layers",ylabel="Mean potential discrepancy (%)",xticks=[1,3,5])
    ax[0].legend()
    for mode in ("u","a"):
        ax[1].semilogy([float(q["radius_ratio"]) for q in n],
            [max(1e-14,100*float(q[f"werner_{mode}_rel_error"])) for q in n],"o-",
            label="Potential" if mode=="u" else "Acceleration")
    ax[1].set(title="Spherical control vs. Newton",xlabel="Radius / sphere radius",ylabel="Relative error (%)")
    ax[1].legend()
    fig.savefig(OUT/"layered-sphere.png",dpi=145)
    plt.close(fig)

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    {"prepare":prepare,"canonical":canonical,"sweep":sweep,"control":control,"report":report,"render":render}[sys.argv[1]]()
