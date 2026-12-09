"""TEOS-10 diagnostics on idealized South Atlantic CTD profiles."""
import json
import sys
from pathlib import Path

import gsw
import matplotlib.pyplot as plt
import numpy as np

out=Path("outputs");out.mkdir(exist_ok=True)
labels=("Santos west","Santos east","Southern Ocean")
lon=np.array([-42.,-41.,-40.])
lat=np.array([-24.,-24.,-65.])
pref=2000.


def save(n,d):
    (out/f"{n}.json").write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")


def table(n,d,header):
    np.savetxt(out/f"{n}.csv",d,delimiter=",",header=header,comments="")


def fig(f,n):
    f.savefig(out/f"{n}.png",dpi=145)
    plt.close(f)


def stage():
    p=np.arange(0.,4001.,20.)
    t0=1.5+21*np.exp(-p/390)+2.5*np.exp(-p/1400)
    t=np.column_stack([t0,t0-2.4*np.exp(-p/480),1.2-.9*np.exp(-p/650)])
    sp0=34.68+.62*np.exp(-p/1300)
    sp=np.column_stack([sp0,sp0+.035*np.exp(-p/700),33.85+.91*(1-np.exp(-p/980))])
    np.savez_compressed(out/"profiles.npz",p=p,t=t,sp=sp)
    save("manifest",dict(synthetic=True,pressure_levels=len(p),stations=[dict(name=n,lon=x,lat=y) for n,x,y in zip(labels,lon,lat)],reference_dbar=pref))
    f,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained",sharey=True)
    for i,label in enumerate(labels):
        axes[0].plot(t[:,i],p,label=label)
        axes[1].plot(sp[:,i],p,label=label)
    axes[0].set(xlabel="In-situ temperature (°C)",ylabel="Pressure (dbar)");axes[0].invert_yaxis()
    axes[1].set_xlabel("Practical salinity");axes[1].legend()
    fig(f,"inputs")


def convert(d):
    p=d["p"];t=d["t"];sp=d["sp"]
    sa=gsw.SA_from_SP(sp,p[:,None],lon,lat)
    ct=gsw.CT_from_t(sa,t,p[:,None])
    assert np.isfinite(sa).all() and np.isfinite(ct).all()
    return p,t,sp,sa,ct


def thermo(d):
    p,t,sp,sa,ct=convert(d)
    ps=p[:,None]
    returned_sp=gsw.SP_from_SA(sa,ps,lon,lat)
    returned_t=gsw.t_from_CT(sa,ct,ps)
    rho=gsw.rho(sa,ct,ps);sound=gsw.sound_speed(sa,ct,ps);sigma=gsw.sigma0(sa,ct)
    assert np.isfinite(rho).all() and np.isfinite(sound).all()
    save("thermo",dict(sp_max_error=float(np.max(abs(sp-returned_sp))),t_max_error=float(np.max(abs(t-returned_t))),
         strictly_increasing_density=bool(np.all(np.diff(rho,axis=0)>0)),min_sound=float(sound.min()),max_sound=float(sound.max())))
    table("thermo",np.vstack([np.c_[np.full(len(p),i),p,sa[:,i],ct[:,i],rho[:,i],sigma[:,i],sound[:,i]] for i in range(3)]),
          "station_id,pressure_dbar,SA_g_kg,CT_degc,density_kg_m3,sigma0,sound_m_s")
    f,ax=plt.subplots(figsize=(7,4.5),layout="constrained")
    sal,temp=np.meshgrid(np.linspace(sa.min()-.1,sa.max()+.1,80),np.linspace(ct.min()-1,ct.max()+1,100))
    cc=ax.contour(sal,temp,gsw.sigma0(sal,temp),colors=".65",linewidths=.7)
    ax.clabel(cc,fontsize=7)
    for i,label in enumerate(labels):ax.plot(sa[:,i],ct[:,i],label=label)
    ax.set(xlabel="Absolute Salinity (g/kg)",ylabel="Conservative Temperature (°C)",title="Temperature–salinity diagram with σ₀ contours")
    ax.legend();fig(f,"thermo")


def stability(d):
    p,_,_,sa,ct=convert(d)
    n2,mid=gsw.Nsquared(sa,ct,p[:,None],lat=lat,axis=0)
    turn,_,_=gsw.Turner_Rsubrho(sa,ct,p[:,None],axis=0)
    assert np.isfinite(n2).all() and np.isfinite(turn).all()
    peaks=np.max(n2,axis=0)
    save("stability",dict(min_n2=float(n2.min()),west_peak=float(peaks[0]),polar_peak=float(peaks[2]),west_polar_ratio=float(peaks[0]/peaks[2])))
    table("stability",np.vstack([np.c_[np.full(len(mid),i),mid[:,i],n2[:,i],turn[:,i]] for i in range(3)]),
          "station_id,pressure_dbar,N_squared_s_2,turner_degrees")
    f,axes=plt.subplots(1,2,figsize=(9,4.5),layout="constrained",sharey=True)
    for i,label in enumerate(labels):
        axes[0].plot(n2[:,i]*1e5,mid[:,i],label=label);axes[1].plot(turn[:,i],mid[:,i],label=label)
    axes[0].set(xlabel="N² (10⁻⁵ s⁻²)",ylabel="Pressure (dbar)");axes[0].invert_yaxis()
    axes[1].set_xlabel("Turner angle (degrees)");axes[1].legend()
    fig(f,"stability")


def geostrophy(d):
    p,_,_,sa,ct=convert(d)
    height=gsw.geo_strf_dyn_height(sa[:,:2],ct[:,:2],p,p_ref=pref,axis=0)
    v,_,_=gsw.geostrophic_velocity(height,lon[:2],lat[:2],axis=0)
    v=v[:,0]
    assert np.isfinite(v).all()
    i=int(np.where(p==pref)[0][0])
    # Eastward section, positive velocity is to the left (north). At surface
    # a warmer, less dense west station gives higher dynamic height there.
    expected=np.sign((ct[0,1]-ct[0,0])/gsw.f(lat[0]))
    save("geostrophy",dict(ref_height_max=float(np.max(abs(height[i]))),ref_velocity=float(v[i]),
          surface_velocity=float(v[0]),temperature_difference_east_west=float(ct[0,1]-ct[0,0]),sign_agreement=bool(np.sign(v[0])==expected)))
    table("geostrophy",np.c_[p,height,v],"pressure_dbar,dynamic_height_west,dynamic_height_east,relative_velocity_m_s")
    f,axes=plt.subplots(1,2,figsize=(9,4.5),layout="constrained",sharey=True)
    for j,name in enumerate(labels[:2]):axes[0].plot(height[:,j],p,label=name)
    axes[1].plot(v,p);axes[1].axvline(0,c=".5",ls=":")
    for ax in axes:ax.axhline(pref,c=".5",ls=":")
    axes[0].set(xlabel="Dynamic height anomaly (m²/s²)",ylabel="Pressure (dbar)");axes[0].invert_yaxis();axes[0].legend()
    axes[1].set_xlabel("Relative velocity northward (m/s)")
    fig(f,"geostrophy")


def report():
    d={n:json.loads((out/f"{n}.json").read_text()) for n in ("thermo","stability","geostrophy")}
    t,s,g=d.values()
    save("results",d)
    save("validation",dict(salinity_roundtrip=t["sp_max_error"]<=1e-12,temperature_roundtrip=t["t_max_error"]<=1e-12,
        density_increases=t["strictly_increasing_density"],sound_range=1440<=t["min_sound"]<=t["max_sound"]<=1560,
        positive_buoyancy=s["min_n2"]>0,stronger_santos=s["west_polar_ratio"]>3,
        reference_height=g["ref_height_max"]<=1e-12,surface_speed=abs(g["surface_velocity"])>=.05,
        shear_sign=g["sign_agreement"]))


mode=sys.argv[1]
if mode=="stage":stage()
elif mode=="report":report()
else:
    with np.load(out/"profiles.npz") as d:
        {"thermo":thermo,"stability":stability,"geostrophy":geostrophy}[mode](d)
