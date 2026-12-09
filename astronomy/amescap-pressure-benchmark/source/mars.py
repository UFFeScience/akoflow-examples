"""Analytical hybrid-pressure interpolation benchmark using AmesCAP kernels."""
from pathlib import Path
import csv
import json
import sys

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from netCDF4 import Dataset
import numpy as np
from amescap.FV3_utils import fms_press_calc, vinterp

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
LAT = np.linspace(-87.5, 87.5, 36)
LON = np.arange(0., 360., 5.)
TIME = np.arange(12)
SEASONS = {0: (10, 5), 90: (13, 7), 270: (19, 9)}
TARGET = np.array([610., 300., 100., 30., 10.])
B = np.geomspace(.004, 1, 25)
A = 3 * (1 - B)
NC = OUT / "synthetic-mgcm.nc"


def reference(p, season, *, zonal=False):
    meridional, lapse = SEASONS[season]
    lat = np.deg2rad(LAT)[None, None, :, None]
    lon = np.deg2rad(LON)[None, None, None, :]
    phase = TIME[None, :, None, None] * (2*np.pi/len(TIME))
    lp = np.log(p / 100)
    wave = 0 if zonal else (4 + .4 * lp) * np.cos(2*lon + phase) * np.cos(lat)
    return 205 + lapse * lp + .35 * lp**2 + meridional * np.cos(lat)**2 + 2 * np.cos(phase) + wave


def write_json(name, data):
    (OUT/name).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def write_csv(name, headers, data):
    with (OUT/name).open("w", newline="") as f:
        out = csv.writer(f)
        out.writerow(headers)
        out.writerows(data)


def stage():
    with Dataset(NC, "w") as ds:
        for dim, size in (("regime",4),("time",12),("pfull",24),("phalf",25),("lat",36),("lon",72)):
            ds.createDimension(dim, size)
        for name, dim, vector, unit in (
            ("time","time",TIME,"sol"), ("lat","lat",LAT,"degrees_north"), ("lon","lon",LON,"degrees_east"),
            ("ak","phalf",A,"Pa"), ("bk","phalf",B,"1"), ("pfull","pfull", fms_press_calc(700., A, B).ravel(),"Pa"),
            ("areo","regime",[0,90,270,-1],"degree")):
            v = ds.createVariable(name,"f8",(dim,))
            v[:] = vector
            v.units = unit
        ds.title = "Synthetic NASA Ames MGCM-style pressure-coordinate test, not observational data"
        ps = ds.createVariable("ps","f4",("regime","time","lat","lon"),zlib=True)
        temp = ds.createVariable("temp","f4",("regime","time","pfull","lat","lon"),zlib=True)
        wind = ds.createVariable("ucomp","f4",("regime","time","pfull","lat","lon"),zlib=True)
        ps.units, temp.units, wind.units = "Pa", "K", "m s-1"
        ps0 = (730 + 19*np.cos(np.deg2rad(LAT))[None,:,None]
               + 12*np.cos(np.deg2rad(LON))[None,None,:] + 5*np.sin(TIME[:,None,None]))
        for i, season in enumerate((*SEASONS,None)):
            surface = ps0 + 7*i
            pressure = fms_press_calc(surface, A, B)
            ps[i] = surface
            temp[i] = (reference(pressure,season) if season is not None else np.full_like(pressure,210)).transpose(1,0,2,3)
            wind[i] = (np.broadcast_to(12*np.sin(np.deg2rad(LAT))[None,None,:,None], pressure.shape)
                       if season is not None else np.zeros_like(pressure)).transpose(1,0,2,3)
        sample = np.asarray(temp[0,0,-1])
        surface = np.asarray(ps[0,0])
    write_json("input.json", {"latitude":36,"longitude":72,"native_levels":24,"sols_per_regime":12,
                             "solar_longitudes":list(SEASONS),"control":"210 K, 0 m/s"})
    fig, axs = plt.subplots(2, 1, figsize=(8, 6), layout="constrained")
    for ax, field, label, cmap in zip(axs,[sample,surface],["Lowest native-level temperature (K)","Surface pressure (Pa)"],["inferno","viridis"]):
        im = ax.pcolormesh(LON,LAT,field,cmap=cmap,shading="auto")
        fig.colorbar(im,ax=ax,label=label)
        ax.set(ylabel="Latitude (°)",xlabel="Longitude (°)")
    fig.suptitle("Synthetic MGCM input • Lₛ = 0°, sol 0")
    fig.savefig(OUT/"input.png",dpi=130)


def project(regime, targets, fields=("temp",)):
    with Dataset(NC) as ds:
        ps = np.asarray(ds["ps"][regime],dtype=float)
        p = fms_press_calc(ps,np.asarray(ds["ak"][:]),np.asarray(ds["bk"][:]))
        return [vinterp(np.asarray(ds[f][regime],dtype=float).transpose(1,0,2,3),p,targets) for f in fields]


def compare(regime, targets):
    season = list(SEASONS)[regime]
    z = project(regime,targets)[0].mean(axis=-1)
    ref = np.broadcast_to(reference(targets[:,None,None,None],season,zonal=True)[...,0],z.shape)
    e = z-ref
    if not np.isfinite(e).all():
        raise ValueError(f"Unexpected off-domain or invalid grid points at season {season}")
    return z, ref, float(np.sqrt(np.mean(e**2))), float(np.max(np.abs(e)))


def baseline():
    z, ref, rmse, worst = compare(0,TARGET)
    write_json("baseline.json", {"rmse_K":rmse,"max_error_K":worst,"valid_points":z.size,"nan_points":0})
    write_csv("baseline-zonal.csv",["pressure_Pa","latitude_deg","temperature_K","reference_K"],
              ((p,lat,a,b) for p,az,bz in zip(TARGET,z.mean(axis=1),ref.mean(axis=1)) for lat,a,b in zip(LAT,az,bz)))


def sweep():
    rows=[]
    for i, season in enumerate(SEASONS):
        for n in (5,10,20):
            targets=np.geomspace(10.,610.,n)
            z, _, rmse, worst=compare(i,targets)
            profile=z.mean(axis=(0,1))
            rows.append((season,n,rmse,worst,np.ptp(profile)))
    write_csv("sweep.csv",["solar_longitude_deg","levels","rmse_K","max_error_K","meridional_contrast_K"],rows)


def null():
    t,u=project(3,TARGET,("temp","ucomp"))
    write_json("null.json",{"max_temp_error_K":float(np.max(np.abs(t-210))),"max_wind_error_m_s":float(np.max(np.abs(u))),
                           "grid_points":t.size})


def report():
    b=json.loads((OUT/"baseline.json").read_text())
    n=json.loads((OUT/"null.json").read_text())
    c=np.genfromtxt(OUT/"sweep.csv",delimiter=",",names=True)
    rmse=c["rmse_K"].reshape(3,3)
    contrast=c["meridional_contrast_K"].reshape(3,3)
    checks={
        "analytic_baseline":b["rmse_K"]<=.5 and b["max_error_K"]<=1.5 and b["nan_points"]==0,
        "all_nine_sweep_cells":len(c)==9 and bool(np.isfinite(rmse).all()),
        "refinement_within_0p1_K":bool((rmse[:,1:]<=rmse[:,[0]]+.1).all()),
        "greater_meridional_contrast_at_270_deg":bool((contrast[2]>contrast[0]).all()),
        "isothermal_and_zero_wind":n["max_temp_error_K"]<=1e-6 and n["max_wind_error_m_s"]<=1e-12,
    }
    write_json("validation.json",{"checks":checks,"baseline":b,"null":n,"sweep_max_rmse_K":float(rmse.max()),
                                 "coarse_meridional_contrast_K":dict(zip(SEASONS,contrast[:,0].tolist()))})


def render():
    d=np.genfromtxt(OUT/"baseline-zonal.csv",delimiter=",",names=True)
    p=d["pressure_Pa"].reshape(5,36)[:,0]
    t=d["temperature_K"].reshape(5,36)
    e=t-d["reference_K"].reshape(5,36)
    fig,axs=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    for ax,f,title,cmap in zip(axs,[t,e],["Zonal mean (K)","Error relative to analytic profile (K)"],["inferno","viridis"]):
        im=ax.pcolormesh(LAT,p,f,shading="auto",cmap=cmap)
        ax.set(yscale="log",xlabel="Latitude (°)",ylabel="Pressure (Pa)",title=title)
        ax.invert_yaxis()
        fig.colorbar(im,ax=ax)
    fig.savefig(OUT/"pressure.png",dpi=140)
    plt.close(fig)
    levels=np.geomspace(10.,610.,20)
    panels=[project(i,levels)[0].mean(axis=(-1,1)) for i in range(3)]
    fig,ax=plt.subplots(figsize=(6.5,4.2),layout="constrained")
    im=ax.pcolormesh(LAT,levels,panels[0],shading="auto",cmap="inferno",
                     vmin=min(float(x.min()) for x in panels),vmax=max(float(x.max()) for x in panels))
    ax.set(yscale="log",xlabel="Latitude (°)",ylabel="Pressure (Pa)")
    ax.invert_yaxis()
    fig.colorbar(im,ax=ax,label="Zonal mean temperature (K)")
    def update(i):
        im.set_array(panels[i].ravel())
        ax.set_title(f"Synthetic Mars atmosphere • Lₛ = {list(SEASONS)[i]}°")
        return (im,)
    FuncAnimation(fig,update,frames=3,interval=1200).save(OUT/"seasons.gif",writer=PillowWriter(fps=1))


if __name__=="__main__":
    {"stage":stage,"baseline":baseline,"sweep":sweep,"null":null,"report":report,"render":render}[sys.argv[1]]()
