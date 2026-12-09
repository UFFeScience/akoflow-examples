# SPDX-License-Identifier: GPL-3.0-only
"""Compare conservation and secular evolution in synthetic planetary systems."""
import csv
import json
from pathlib import Path
import sys
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
import numpy as np
import rebound

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
METHODS=("ias15","whfast","leapfrog")

def save(k,x):
    (OUT/f"{k}.json").write_text(json.dumps(x,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    save("spec",dict(units=dict(length="AU",time="year / 2pi",mass="solar mass",G=1.),
        eccentric=[dict(m=.001,a=1.,e=.5)],circular=[dict(m=.001,a=1.,e=0.)],
        giants=[dict(m=m,a=a,e=e,inc=i,f=f) for m,a,e,i,f in
            ((.0009543,5.203,.0489,.023,0),(.0002857,9.537,.0565,.043,1.2),
             (.00004365,19.19,.0457,.013,2.5),(.00005149,30.07,.0113,.031,4.))],
        resonance=[dict(m=.001,a=1.,e=.025,f=0),dict(m=.0003,a=2**(2/3),e=.025,f=1.1)]))

def sim(key,method,dt):
    s=rebound.Simulation()
    s.G=1.;s.add(m=1.)
    for el in read("spec")[key]:
        s.add(**el,primary=s.particles[0])
    s.move_to_com()
    s.integrator=method
    s.dt=dt
    return s

def track(key,method,dt,duration,count):
    s=sim(key,method,dt)
    p=s.particles; e0=s.energy(); l0=np.asarray(list(s.angular_momentum()))
    result={}
    time=[]; energy=[]; ang=[]; a=[]; e=[]; xy=[]; angle=[]
    for t in np.linspace(0,duration,count):
        if t: s.integrate(float(t),exact_finish_time=int(method=="ias15"))
        time.append(s.t)
        energy.append(abs(s.energy()/e0-1))
        ang.append(np.linalg.norm(np.asarray(list(s.angular_momentum()))-l0)/np.linalg.norm(l0))
        o=[v.orbit(primary=p[0]) for v in p[1:]]
        a.append([v.a for v in o]);e.append([v.e for v in o])
        xy.append([[v.x-p[0].x,v.y-p[0].y] for v in p[1:]])
        if key=="resonance":
            angle.append((2*o[1].l-o[0].l-o[0].pomega+np.pi)%(2*np.pi)-np.pi)
    for k,v in locals().copy().items():
        if k in ("time","energy","ang","a","e","xy","angle"):result[k]=np.asarray(v)
    return result

def conservation():
    period=2*np.pi/np.sqrt(1.001)
    runs={k:track("eccentric",k,.01,100*period,1801) for k in METHODS}
    save("conservation",{k:dict(energy_max=float(v["energy"].max()),angular_max=float(v["ang"].max()),
        final_energy=float(v["energy"][-1]),first_half_energy=float(v["energy"][:900].max()),
        second_half_energy=float(v["energy"][900:].max())) for k,v in runs.items()})
    np.savez_compressed(OUT/"conservation.npz",**{f"{k}_{n}":v[n] for k,v in runs.items() for n in ("time","energy","ang")})

def secular():
    runs={k:track("giants",k,.30,2000*np.pi,1001) for k in METHODS[:2]}
    save("secular",{k:dict(max_angular=float(v["ang"].max()),max_energy=float(v["energy"].max()),
        max_semimajor_change=float(np.max(abs(v["a"]/v["a"][0]-1))),max_eccentricity=float(v["e"].max())) for k,v in runs.items()})
    np.savez_compressed(OUT/"secular.npz",**{f"{k}_{n}":v[n] for k,v in runs.items() for n in ("time","a","e")})

def controls():
    p=2*np.pi/np.sqrt(1.001)
    c=track("circular","ias15",.01,10*p,1001)
    x=c["xy"][:,0,:]
    phase=np.unwrap(np.arctan2(x[:,1],x[:,0]))
    radius=np.linalg.norm(x,axis=1)
    period=2*np.pi/np.polyfit(c["time"],phase,1)[0]
    r=track("resonance","ias15",.02,100*p,1201)
    save("controls",dict(circular_max_radial=float(np.max(abs(radius-1))),
        period=float(period),period_reference=float(p),period_error=float(abs(period-p)),
        near_resonance_initial_e=r["e"][0].tolist(),near_resonance_max_e=r["e"].max(axis=0).tolist()))
    np.savez_compressed(OUT/"controls.npz",c_time=c["time"],radius=radius,
        r_time=r["time"],e=r["e"],angle=r["angle"],xy=r["xy"])

def report():
    a,b,c=map(read,("conservation","secular","controls"))
    w=a["whfast"]
    checks=dict(ias15=max(a["ias15"]["energy_max"],a["ias15"]["angular_max"])<=1e-13,
        whfast_bound=w["energy_max"]<=1e-7 and w["second_half_energy"]<=1.1*w["first_half_energy"],
        whfast_vs_leapfrog=w["energy_max"]<a["leapfrog"]["energy_max"],
        outer_stability=all(v["max_angular"]<=1e-11 and v["max_semimajor_change"]<=.01
                            and v["max_eccentricity"]<.1 for v in b.values()),
        circular=max(c["circular_max_radial"],c["period_error"])<=1e-12)
    save("validation",dict(checks=checks,conservation=a,secular=b,controls=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("scenario","method","metric","value"))
        for name,ds in (("eccentric",a),("giants",b)):
            for method,v in ds.items():
                for k,x in v.items():w.writerow((name,method,k,x))
        for k,x in c.items():
            if not isinstance(x,list):w.writerow(("circular","ias15",k,x))

def render():
    def finish(fig,k):
        fig.savefig(OUT/f"{k}.png",dpi=150,bbox_inches="tight",facecolor="white");plt.close(fig)
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    with np.load(OUT/"conservation.npz") as d:
        for k in METHODS:
            for ax,n,title in zip(axs,("energy","ang"),("Relative energy error","Relative angular momentum error")):
                ax.semilogy(d[f"{k}_time"]/(2*np.pi),np.maximum(d[f"{k}_{n}"],1e-18),label=k.upper())
                ax.set(xlabel="Time (years)",ylabel=title)
    axs[1].legend();finish(fig,"conservation")
    fig,axs=plt.subplots(2,2,figsize=(12,7),sharex=True,layout="constrained")
    with np.load(OUT/"secular.npz") as d:
        for j,ax in enumerate(axs.flat):
            for k in METHODS[:2]:
                ax.plot(d[f"{k}_time"]/(2*np.pi),d[f"{k}_e"][:,j],label=k.upper(),lw=1)
            ax.set(title=("Jupiter analogue","Saturn analogue","Uranus analogue","Neptune analogue")[j],
                   xlabel="Time (years)",ylabel="Osculating eccentricity")
    axs[0,0].legend();finish(fig,"secular")
    with np.load(OUT/"controls.npz") as d:
        fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
        axs[0].plot(d["c_time"]/(2*np.pi),d["radius"]-1);axs[0].set(xlabel="Time (years)",ylabel="Circular radial residual (AU)")
        axs[1].plot(d["r_time"]/(2*np.pi),d["e"]);axs[1].set(xlabel="Time (years)",ylabel="Near-2:1 pair eccentricity")
        finish(fig,"controls")
        xy=d["xy"]; tm=d["r_time"]/(2*np.pi)
    fig,ax=plt.subplots(figsize=(5,5))
    ax.set(xlim=(-2,2),ylim=(-2,2),aspect="equal",xlabel="x (AU)",ylabel="y (AU)")
    ax.scatter([0],[0],marker="*",s=135,c="gold")
    trails=[ax.plot([],[],color=f"C{p}",lw=1.2)[0] for p in range(2)]
    dots=[ax.plot([],[],"o",color=f"C{p}")[0] for p in range(2)]
    def update(j):
        for p,(tail,dot) in enumerate(zip(trails,dots)):
            tail.set_data(*xy[max(0,j-30):j+1,p,:].T)
            dot.set_data([xy[j,p,0]],[xy[j,p,1]])
        ax.set_title(f"Synthetic near-2:1 pair • year {tm[j]:.1f}")
    animation=FuncAnimation(fig,update,frames=range(0,241,4))
    animation.save(OUT/"orbits.gif",writer=PillowWriter(fps=12),dpi=76)
    plt.close(fig)

if __name__=="__main__":
    {f.__name__:f for f in (stage,conservation,secular,controls,report,render)}[sys.argv[1]]()
