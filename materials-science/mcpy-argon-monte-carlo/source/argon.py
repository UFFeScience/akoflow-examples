"""Seeded canonical and grand-canonical Monte Carlo with ASE Lennard-Jones."""
from pathlib import Path
import csv
import json
import sys

from ase import Atoms
from ase.build import bulk
from ase.calculators.lj import LennardJones
from ase.io import read, write
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from mcpy.cell import Cell
from mcpy.ensembles import CanonicalEnsemble, GrandCanonicalEnsemble
from mcpy.moves import DeletionMove, DisplacementMove, InsertionMove, MoveSelector
import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
TEMPS = (200,300,400)
OFFSETS = (-.4,0.,.4)
MU0 = -.76
SWEEP_STEPS = 1200


def calculator():
    return LennardJones(sigma=3.4,epsilon=.0103,rc=7.5,smooth=False)


def dump(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


def load(name):
    return json.loads((OUT/name).read_text())


def table(name,header,rows):
    with (OUT/name).open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def arr(name):
    return np.genfromtxt(OUT/name,delimiter=",",names=True)


def stage():
    ar=bulk("Ar","fcc",a=5.26,cubic=True).repeat((2,2,2))
    write(OUT/"input.extxyz",ar)
    dump("spec.json",{"fcc_atoms":len(ar),"lattice_A":5.26,"sigma_A":3.4,"epsilon_eV":.0103,
                      "nvt_temperature_K":300,"nvt_steps":2000,"step_size_A":.65,
                      "gcmc_box_A":12,"gcmc_steps":SWEEP_STEPS,"gcmc_temperature_K":TEMPS,
                      "mu_reference_eV":MU0,"mu_offsets_eV":OFFSETS,"seeds":{"nvt":42,"gcmc":list(range(100,109)),"null":999}})
    fig=plt.figure(figsize=(6,5),layout="constrained")
    ax=fig.add_subplot(projection="3d")
    ax.scatter(*ar.positions.T,c=ar.positions[:,2],cmap="viridis",s=75,edgecolor="#13343e")
    ax.set(xlabel="x (Å)",ylabel="y (Å)",zlabel="z (Å)",title="Input: 32-atom FCC argon supercell")
    ax.set_box_aspect([1,1,1])
    fig.savefig(OUT/"input.png",dpi=140)


class SinglePointCanonical(CanonicalEnsemble):
    """Use exact single-point energies rather than relaxing proposals."""
    def relax(self, atoms):
        return self.compute_energy(atoms)

    def _run(self):
        before=self._accepted_trials
        super()._run()
        self.rows.append((self._step,float(self._current_energy),self._accepted_trials-before,
                          bool(np.isfinite(self.atoms.positions).all())))
        if self._step % 100 == 0 and self.keep_frames:
            frame=self.atoms.copy()
            frame.wrap()
            frame.info["mc_step"]=self._step
            self.frames.append(frame)


def canonical(steps,amplitude,seed,keep_frames=False):
    atoms=read(OUT/"input.extxyz")
    sel=MoveSelector([1],[DisplacementMove(["Ar"],seed+1,max_displacement=amplitude)],seed=seed+2)
    mc=SinglePointCanonical(atoms=atoms,calculator=calculator(),optimizer=None,move_selector=sel,temperature=300,
                            random_seed=seed,outfile=None,traj_file=None)
    mc.rows=[];mc.keep_frames=keep_frames;mc.frames=[atoms.copy()]
    mc.run(steps)
    return mc


def baseline():
    mc=canonical(2000,.65,42,True)
    x=np.asarray(mc.rows)
    e=x[:,1]
    span=float(np.ptp(e))
    drift=float(abs(np.mean(e[1000:])-np.mean(e[500:1000])))
    table("nvt.csv",["step","energy_eV","accepted","finite_positions"],mc.rows)
    write(OUT/"nvt.extxyz",mc.frames)
    dump("baseline.json",{"steps":2000,"finite":bool(np.isfinite(e).all() and x[:,3].all()),
                          "acceptance":float(x[:,2].mean()),"tail_energy_ev":float(e[1000:].mean()),
                          "tail_variance_ev2":float(e[1000:].var(ddof=1)),"energy_range_ev":span,
                          "tail_vs_middle_drift_ev":drift,"fractional_drift":drift/span if span else 0.})


class TraceGrandCanonical(GrandCanonicalEnsemble):
    def _run(self):
        super()._run()
        self.rows.append((self._step,self.n_atoms,float(self.E_old)))


def gcmc(t):
    rows=[]; traced=[]
    for j,delta in enumerate(OFFSETS):
        seed=100+3*TEMPS.index(t)+j
        atoms=Atoms(cell=[12.,12.,12.],pbc=True)
        cell=Cell(atoms,seed=seed+10)
        selector=MoveSelector([1,1,1],[InsertionMove(cell,species=["Ar"],seed=seed+11),
                                      DeletionMove(cell,species=["Ar"],seed=seed+12),
                                      DisplacementMove(["Ar"],seed+13,max_displacement=.65)],seed=seed+14)
        mu=MU0+delta
        mc=TraceGrandCanonical(atoms=atoms,cells=[cell],units_type="metal",calculator=calculator(),mu={"Ar":mu},
                               species=["Ar"],temperature=t,move_selector=selector,random_seed=seed,
                               outfile=None,traj_file=None,outfile_write_interval=100)
        mc.rows=[]
        mc.run(SWEEP_STEPS)
        x=np.array(mc.rows[SWEEP_STEPS//2:])
        rates=[float(r) if r is not None and np.isfinite(r) else 0. for r in selector.total_ratios()]
        rows.append((t,delta,mu,float(x[:,1].mean()),float(x[:,2].mean()),float(x[:,1].std()),*rates))
        traced.extend((delta,*row) for row in mc.rows)
    table(f"gcmc{t}.csv",["temperature_K","delta_mu_eV","mu_eV","mean_N","mean_energy_eV","std_N",
                           "insertion_acceptance","deletion_acceptance","displacement_acceptance"],rows)
    table(f"trace{t}.csv",["delta_mu_eV","step","N","energy_eV"],traced)


def null():
    mc=canonical(300,0.,999)
    x=np.asarray(mc.rows)
    table("null.csv",["step","energy_eV","accepted","finite_positions"],mc.rows)
    dump("null.json",{"max_abs_drift_eV":float(np.max(np.abs(x[:,1]-x[0,1]))),
                      "acceptance":float(x[:,2].mean()),"steps":len(x)})


def report():
    b,n=load("baseline.json"),load("null.json")
    s=np.concatenate([arr(f"gcmc{t}.csv") for t in TEMPS])
    counts=s["mean_N"].reshape(3,3)
    checks={
        "finite_canonical_trace":b["finite"],
        "canonical_acceptance_0p15_to_0p85":.15<=b["acceptance"]<=.85,
        "canonical_tail_stationarity_within_5_percent_of_range":b["fractional_drift"]<=.05,
        "all_nine_grand_canonical_cells_finite":len(s)==9 and bool(all(np.isfinite(s[k]).all() for k in s.dtype.names)),
        "uptake_monotone_in_chemical_potential":bool((np.diff(counts,axis=1)>=0).all()),
        "zero_displacement_invariant":n["max_abs_drift_eV"]<=1e-12 and n["acceptance"]==1.,
    }
    table("sweep.csv",s.dtype.names,[tuple(row) for row in s])
    dump("validation.json",{"checks":checks,"baseline":b,"null":n,"mean_particle_counts":counts.tolist()})


def render():
    d,n=arr("nvt.csv"),arr("null.csv")
    fig,axs=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    axs[0].plot(d["step"],d["energy_eV"],lw=1)
    axs[0].axvspan(500,1000,alpha=.13,color="orange",label="Middle 25%")
    axs[0].axvspan(1000,2000,alpha=.12,color="green",label="Final 50%")
    axs[0].set(xlabel="Trial",ylabel="Potential energy (eV)",title="Canonical sampling at 300 K")
    axs[0].legend()
    axs[1].plot(n["step"],n["energy_eV"]-n["energy_eV"][0],color="#286b58")
    axs[1].set(xlabel="Trial",ylabel="Energy difference (eV)",title="Zero-displacement control")
    fig.savefig(OUT/"energy.png",dpi=135)
    z=arr("sweep.csv")["mean_N"].reshape(3,3)
    fig,ax=plt.subplots(figsize=(6,4),layout="constrained")
    im=ax.imshow(z,cmap="YlGnBu",alpha=.68)
    for i in range(3):
        for j in range(3):
            ax.text(j,i,f"{z[i,j]:.2f}",ha="center",va="center")
    ax.set(xticks=range(3),xticklabels=OFFSETS,yticks=range(3),yticklabels=TEMPS,xlabel="Chemical potential offset (eV)",
           ylabel="Temperature (K)",title="Grand-canonical mean particle count")
    fig.colorbar(im,ax=ax,label="Mean N in the second half")
    fig.savefig(OUT/"uptake.png",dpi=145)
    frames=read(OUT/"nvt.extxyz",index=":")
    fig,ax=plt.subplots(figsize=(5,5),layout="constrained")
    points=ax.scatter([],[],s=52,c=[],cmap="viridis",vmin=0,vmax=10.52,edgecolor="#163342")
    ax.set(xlabel="x (Å)",ylabel="y (Å)",xlim=(0,10.52),ylim=(0,10.52),aspect="equal")
    fig.colorbar(points,ax=ax,label="z (Å)")
    def update(i):
        a=frames[i].positions
        points.set_offsets(a[:,:2])
        points.set_array(a[:,2])
        ax.set_title(f"Canonical samples • trial {frames[i].info.get('mc_step',0)}")
        return (points,)
    FuncAnimation(fig,update,frames=range(0,len(frames),2),interval=450).save(OUT/"argon.gif",writer=PillowWriter(fps=2))


if __name__=="__main__":
    cmd=sys.argv[1]
    if cmd.startswith("gcmc"):
        gcmc(int(cmd[4:]))
    else:
        {"stage":stage,"baseline":baseline,"null":null,"report":report,"render":render}[cmd]()
