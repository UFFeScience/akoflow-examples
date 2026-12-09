"""Run three MODFLOW 6 confined aquifer benchmarks and analytical checks."""
import json
import sys
import tempfile
from pathlib import Path

import flopy
import matplotlib.pyplot as plt
import numpy as np
from scipy.special import exp1

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
CASES=("steady","theis","heterogeneous")


def write(key,data):
    (OUT/(key+".json")).write_text(json.dumps(data,indent=2,allow_nan=False))


def read(key):
    return json.loads((OUT/(key+".json")).read_text())


def stage():
    write("specs",dict(length=5000.,thickness=20.,conductivity=10.,
        conductivity_low=1.,storage=1e-4,pump=-1000.,head_left=100.,head_right=90.,
        base_head=100.,days=10.,sample_distances=[100,250,500],modflow="6.7.0"))


def run(case):
    a=read("specs")
    transient=case=="theis"
    n=101 if transient else 51
    nl=3 if transient or case=="heterogeneous" else 1
    if transient:
        outer=50*1.12**np.arange(1,41)
        widths=np.r_[outer[::-1],np.full(21,50.),outer]
    else:
        widths=np.full(n,a["length"]/(n-1))
    centers=np.cumsum(widths)-widths/2
    x=centers-centers[0]
    k=np.full((nl,n,n),a["conductivity"])
    if case=="heterogeneous":
        k[:,:,n//2:]=a["conductivity_low"]
    dz=a["thickness"]/nl
    with tempfile.TemporaryDirectory(prefix="aquifer-") as dirname:
        root=Path(dirname)
        sim=flopy.mf6.MFSimulation(sim_name=case,exe_name="mf6",sim_ws=root)
        # Use geometric time steps beginning near 0.005 days.
        time=(a["days"],64,1.08) if transient else (1.,1,1.)
        flopy.mf6.ModflowTdis(sim,time_units="DAYS",nper=1,perioddata=[time])
        flopy.mf6.ModflowIms(sim,outer_dvclose=1e-9,inner_dvclose=1e-10,
                            rcloserecord=1e-7,inner_maximum=400,linear_acceleration="CG")
        gwf=flopy.mf6.ModflowGwf(sim,modelname=case,save_flows=True)
        flopy.mf6.ModflowGwfdis(gwf,nlay=nl,nrow=n,ncol=n,delr=widths,delc=widths,
                              top=0.,botm=-dz*np.arange(1,nl+1))
        flopy.mf6.ModflowGwfic(gwf,strt=a["base_head"])
        flopy.mf6.ModflowGwfnpf(gwf,icelltype=0,k=k,k33=k)
        if transient:
            flopy.mf6.ModflowGwfsto(gwf,iconvert=0,ss=a["storage"]/a["thickness"],
                                  transient={0:True},save_flows=True)
            flopy.mf6.ModflowGwfwel(gwf,stress_period_data=[
                ((layer,n//2,n//2),a["pump"]/nl) for layer in range(nl)])
            border={(layer,i,j) for layer in range(nl) for i in range(n) for j in (0,n-1)}
            border|={(layer,i,j) for layer in range(nl) for i in (0,n-1) for j in range(n)}
            chd=[(cell,a["base_head"]) for cell in sorted(border)]
        else:
            chd=[((layer,i,j),height) for layer in range(nl) for i in range(n)
                 for j,height in [(0,a["head_left"]),(n-1,a["head_right"])]]
        flopy.mf6.ModflowGwfchd(gwf,stress_period_data=chd)
        flopy.mf6.ModflowGwfoc(gwf,head_filerecord=f"{case}.hds",
            budget_filerecord=f"{case}.cbc",saverecord=[("HEAD","ALL"),("BUDGET","LAST")],
            printrecord=[("BUDGET","ALL")])
        sim.write_simulation(silent=True)
        ok,log=sim.run_simulation(silent=True,report=True)
        (OUT/(case+".solver.log")).write_text("\n".join(log)+"\n")
        if not ok:
            raise RuntimeError("\n".join(log[-30:]))
        listing=flopy.utils.Mf6ListBudget(root/(case+".lst"))
        b=listing.get_cumulative()
        assert b is not None and len(b)>0
        balance={key:float(b[key][-1]) for key in ("TOTAL_IN","TOTAL_OUT","PERCENT_DISCREPANCY")}
        balance["relative_percent"]=100*abs(balance["TOTAL_IN"]-balance["TOTAL_OUT"])/balance["TOTAL_IN"]
        h=gwf.output.head()
        final=h.get_data()
        metrics=dict(budget=balance)
        out=dict(head=final,x=x,conductivity=k)
        if transient:
            times=np.asarray(h.get_times())
            ts=h.get_alldata()
            distances=np.asarray(a["sample_distances"])
            indices=np.array([np.argmin(abs(x-x[n//2]-d)) for d in distances])
            assert np.allclose(x[indices]-x[n//2],distances)
            draw=a["base_head"]-ts[:,:,n//2,indices].mean(axis=1)
            tr=a["conductivity"]*a["thickness"]
            exact=abs(a["pump"])/(4*np.pi*tr)*exp1(distances**2*a["storage"]/(4*tr*times[:,None]))
            mask=times>=.1
            rr=np.sqrt(np.mean((draw[mask]-exact[mask])**2,axis=0))/np.sqrt(np.mean(exact[mask]**2,axis=0))
            metrics.update(relative_rmse=dict(zip(map(str,distances),rr.tolist())),
                           monotonic=bool(np.all(np.diff(draw,axis=0)>=-1e-9)))
            out.update(times=times,drawdown=draw,exact=exact,distances=distances)
        else:
            # Series resistance of each half-cell on both sides of every face.
            resistance=widths[:-1]/(2*k[0,0,:-1])+widths[1:]/(2*k[0,0,1:])
            head_range=a["head_left"]-a["head_right"]
            exact=a["head_left"]-head_range*np.r_[0,np.cumsum(resistance)]/resistance.sum()
            flux=a["thickness"]*widths.sum()*head_range/resistance.sum()
            cbc=gwf.output.budget()
            q=cbc.get_data(text="CHD")[-1]["q"]
            measured=float(q[q>0].sum())
            observed=final[0,n//2,:]
            metrics.update(head_max_abs=float(np.max(abs(final-exact))),inflow=measured,
                darcy_inflow=float(flux),relative_flux_error=float(abs(measured-flux)/flux),
                low_to_high_slope=float((observed[-3]-observed[-4])/(observed[3]-observed[2])))
            out.update(exact=exact)
        np.savez_compressed(OUT/(case+".npz"),**out)
        write(case,metrics)


def validate():
    s,t,h=[read(case) for case in CASES]
    checks=dict(steady_head=s["head_max_abs"]<=1e-4,steady_flux=s["relative_flux_error"]<=1e-5,
        theis_rmse=max(t["relative_rmse"][k] for k in ("250","500"))<=.05,
        drawdown_monotonic=t["monotonic"],
        budgets=all(m["budget"]["relative_percent"]<=.01 for m in (s,t,h)),
        hetero_steepening=abs(h["low_to_high_slope"]-10)<=.02)
    write("validation",dict(checks=checks,steady=s,theis=t,heterogeneous=h))


def render():
    s,t,h=[np.load(OUT/(case+".npz")) for case in CASES]
    fig,ax=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    art=ax[0].imshow(s["head"][0],origin="lower",extent=[0,5,0,5])
    fig.colorbar(art,ax=ax[0],label="Head (m)")
    ax[0].set(xlabel="Distance (km)",ylabel="Distance (km)",title="Confined aquifer head")
    ax[1].plot(s["x"]/1000,s["exact"],label="Analytical")
    ax[1].scatter(s["x"][::4]/1000,s["head"][0,25,::4],label="MODFLOW 6",s=10)
    ax[1].set(xlabel="Distance (km)",ylabel="Head (m)");ax[1].legend()
    fig.savefig(OUT/"steady.png",dpi=150);plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    for j,d in enumerate(t["distances"]):
        on=t["times"]>=.03
        line,=ax.loglog(t["times"][on],t["exact"][on,j],label=f"Theis · {d} m")
        on=on & (np.arange(len(on))%3==0)
        ax.loglog(t["times"][on],t["drawdown"][on,j],"o",ms=3,color=line.get_color())
    ax.set(xlabel="Time (days)",ylabel="Drawdown (m)",title="MODFLOW 6 samples (markers) and Theis curves (lines)")
    ax.legend();fig.savefig(OUT/"theis.png",dpi=150);plt.close(fig)
    fig,ax=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    ax[0].plot(h["x"]/1000,h["head"][0,25],label="Simulated head")
    ax[0].axvspan(h["x"][25]/1000,5,alpha=.2,label="Low conductivity")
    ax[0].set(xlabel="Distance (km)",ylabel="Head (m)");ax[0].legend()
    m=[read(k)["budget"] for k in CASES]
    j=np.arange(3)
    for i,k in enumerate(("TOTAL_IN","TOTAL_OUT")):
        ax[1].bar(j+.32*i,[b[k] for b in m],width=.30,label=k.replace("TOTAL_",""))
    ax[1].set(xticks=j+.16,xticklabels=CASES,ylabel="Cumulative volume (m³)");ax[1].legend()
    fig.savefig(OUT/"heterogeneous.png",dpi=150)


step=sys.argv[1]
if step in CASES:
    run(step)
else:
    {"stage":stage,"validate":validate,"render":render}[step]()
