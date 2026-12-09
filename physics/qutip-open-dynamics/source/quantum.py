"""CPU-only QuTiP experiments in dimensionless units (hbar = 1)."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import qutip as qt
from scipy.stats import poisson

out = Path("outputs")
out.mkdir(exist_ok=True)
opts = {"atol":1e-11, "rtol":1e-10, "nsteps":10000}
manifest = dict(rabi=dict(omega=2*np.pi,gamma1=.15,gammaphi=.08),
                jc=dict(N=25,g=np.pi,alpha=2.),
                purcell=dict(N=10,kappa=.5,g=.10,gamma=.1,drive=.1))


def write(name, value):
    (out/f"{name}.json").write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")


def read(name):
    return json.loads((out/f"{name}.json").read_text())


def save_plot(fig, name):
    fig.savefig(out/f"{name}.png", dpi=150)
    plt.close(fig)


def rabi(p):
    # QuTiP uses |0> for the +1 eigenstate of sigma_z (excited here).
    e, ground = qt.basis(2,0), qt.basis(2,1)
    drive = p["omega"]/2*qt.sigmax()
    collapse = [np.sqrt(p["gamma1"])*ground*e.dag(), np.sqrt(p["gammaphi"]/2)*qt.sigmaz()]
    t = np.linspace(0,15,301)
    result = qt.mesolve(drive, ground.proj(), t, collapse, e_ops=[e.proj()], options={**opts,"store_states":True})
    pop = np.real(result.expect[0])
    trace = max(abs(state.tr()-1) for state in result.states)
    herm = max(np.max(np.abs(x.full()-x.full().conj().T)) for x in result.states)
    eig = min(np.min(np.linalg.eigvalsh(state.full())) for state in result.states)
    ratio = np.ptp(pop[t>=12])/np.ptp(pop[t<=3])
    fig, ax = plt.subplots(figsize=(8,3.5), layout="constrained")
    ax.plot(t, pop, label="Lindblad solver")
    ax.plot(t, np.sin(p["omega"]*t/2)**2, c=".7", ls=":", label="No damping")
    ax.set(xlabel="Time", ylabel="Excited-state probability", title="Driven qubit with relaxation and dephasing")
    ax.legend()
    save_plot(fig,"rabi")
    write("rabi",dict(trace_error=float(trace),hermiticity_error=float(herm),min_eigenvalue=float(eig),late_early_ratio=float(ratio)))
    np.savetxt(out/"rabi.csv",np.c_[t,pop],delimiter=",",header="time,excited_population",comments="")


def jc(p):
    n, g, alpha = p["N"], p["g"], p["alpha"]
    a = qt.tensor(qt.destroy(n),qt.qeye(2))
    sm = qt.tensor(qt.qeye(n),qt.sigmam())
    h = g*(a.dag()*sm + a*sm.dag())
    init = qt.tensor(qt.coherent(n,alpha,method="analytic").unit(),qt.basis(2,0))
    t = np.linspace(0,25,501)
    result = qt.mesolve(h,init,t,[],e_ops=[qt.tensor(qt.qeye(n),qt.sigmaz()),a.dag()*a+sm.dag()*sm],options=opts)
    z, excitation = map(np.real,result.expect)
    ns = np.arange(n)
    w = poisson.pmf(ns,alpha*alpha); w/=w.sum()
    analytic = np.cos(2*g*np.sqrt(ns+1)[None,:]*t[:,None])
    analytic[:,-1]=1  # Top Fock level cannot emit into the truncated basis.
    analytic = analytic@w
    collapse = max(abs(z[(t>=2.5)&(t<=4.5)]))
    revival = max(abs(z[(t>=5)&(t<=9)]))
    fig, ax = plt.subplots(figsize=(9,3.5), layout="constrained")
    ax.plot(t,z,label="QuTiP",lw=1.2)
    ax.plot(t,analytic,label="Poisson-weighted analytic reference",ls=":",lw=1)
    ax.axvspan(2.5,4.5,color="gray",alpha=.15)
    ax.axvspan(5,9,color="steelblue",alpha=.13)
    ax.set(xlabel="Time",ylabel="Atomic inversion",title="Jaynes–Cummings collapse and revival");ax.legend()
    save_plot(fig,"jc")
    write("jc",dict(conservation_error=float(np.max(abs(excitation-excitation[0]))),
                    analytic_max_error=float(np.max(abs(z-analytic))),collapse_window_max=float(collapse),revival_window_max=float(revival)))
    np.savetxt(out/"jc.csv",np.c_[t,z,analytic,excitation],delimiter=",",header="time,inversion,analytic,excitation",comments="")


def purcell(p):
    n, k, g = p["N"],p["kappa"],p["g"]
    a = qt.tensor(qt.destroy(n),qt.qeye(2))
    sm = qt.tensor(qt.qeye(n),qt.sigmam())
    na = a.dag()*a
    c = [np.sqrt(k)*a,np.sqrt(p["gamma"])*sm]
    detuning = np.linspace(-5*k,5*k,21)
    h0 = g*(a.dag()*sm+a*sm.dag()) + p["drive"]*(a+a.dag())
    direct = np.array([np.real(qt.expect(na,qt.steadystate(h0+d*na,c))) for d in detuning])
    state = qt.tensor(qt.basis(n,0),qt.basis(2,1)).proj()
    t = np.linspace(0,400,201)
    response = np.real(qt.mesolve(h0,state,t,c,e_ops=[na],options=opts).expect[0])
    center = direct[len(direct)//2]
    fig, axes = plt.subplots(1,2,figsize=(10,3.5),layout="constrained")
    axes[0].plot(detuning/k,direct,"o-")
    axes[0].set(xlabel="Cavity detuning / κ",ylabel="Mean cavity photons",title="Direct steady-state sweep")
    axes[1].plot(t,response,label="Time integration")
    axes[1].axhline(center,ls=":",color="black",label="Direct steady state")
    axes[1].set(xlabel="Time",ylabel="Mean cavity photons",title="On-resonance solver agreement"); axes[1].legend()
    save_plot(fig,"purcell")
    write("purcell",dict(peak_detuning=float(detuning[np.argmax(direct)]), center_edge_ratio=float(center/direct[-1]),
                         long_time_difference=float(abs(response[-1]-center))))
    np.savetxt(out/"purcell.csv",np.c_[detuning,direct],delimiter=",",header="detuning,steady_state_photons",comments="")


def report():
    r,j,p = [read(x) for x in ("rabi","jc","purcell")]
    checks=dict(rabi_trace=r["trace_error"]<=1e-10,rabi_hermiticity=r["hermiticity_error"]<=1e-10,
                rabi_positivity=r["min_eigenvalue"]>=-1e-10,rabi_damping=r["late_early_ratio"]<=.35,
                jc_conservation=j["conservation_error"]<=1e-8,jc_collapse=j["collapse_window_max"]<=.25,
                jc_revival=j["revival_window_max"]>=.35,purcell_center=p["peak_detuning"]==0 and p["center_edge_ratio"]>5,
                purcell_solver_agreement=p["long_time_difference"]<=1e-6)
    write("validation",checks)
    print(checks)


mode=sys.argv[1]
if mode=="manifest":
    write("manifest",manifest)
elif mode=="report":
    report()
else:
    {"rabi":rabi,"jc":jc,"purcell":purcell}[mode](read("manifest")[mode])
