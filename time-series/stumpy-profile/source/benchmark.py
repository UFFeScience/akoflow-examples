"""Known motifs, discords and regime boundaries for matrix-profile verification."""
import csv
import json
from pathlib import Path
import sys
from time import perf_counter

import matplotlib.pyplot as plt
import numpy as np

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
N,M=2000,50
MOTIFS=(320,740)
JOINT=(420,1420)
DISCORD=1540
CHANGE=1000
TASKS=("motif","fluss","multi")


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def table(name,fields,rows):
    with (OUT/f"{name}.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(fields)
        w.writerows(rows)


def stage():
    rng=np.random.default_rng(42)
    x=np.arange(N)
    t=np.linspace(0,1,M,endpoint=False)
    signal=np.sin(2*np.pi*x/37)+.15*np.sin(2*np.pi*x/57)+rng.normal(0,.10,N)
    shape=.9*np.sin(2*np.pi*1.7*t)+.3*np.cos(2*np.pi*4*t)
    for i in MOTIFS:
        signal[i:i+M]=shape+rng.normal(0,.009,M)
    signal[DISCORD:DISCORD+M]=rng.normal(0,1,M)
    regime=np.r_[np.sin(2*np.pi*x[:CHANGE]/39),1.5*np.sin(2*np.pi*x[CHANGE:]/13)]
    regime+=rng.normal(0,.09,N)
    channels=np.array([np.sin(2*np.pi*x/34), .6*np.cos(2*np.pi*x/53)])+rng.normal(0,.13,(2,N))
    joint=np.stack([shape,np.sin(2*np.pi*2.4*t)+.2*np.cos(2*np.pi*6*t)])
    for j in JOINT:
        channels[:,j:j+M]=joint+rng.normal(0,.009,(2,M))
    np.savez_compressed(OUT/"fixture.npz",signal=signal,regime=regime,channels=channels)
    write("manifest",dict(seed=42,samples=N,window=M,motif_starts=MOTIFS,joint_starts=JOINT,
                          discord_start=DISCORD,regime_boundary=CHANGE))


def motif():
    import stumpy
    with np.load(OUT/"fixture.npz") as f:
        y=f["signal"]
    start=perf_counter()
    mp=stumpy.stump(y,M)
    p,i=np.asarray(mp.P_,dtype=float),np.asarray(mp.I_,dtype=int)
    a=int(np.argmin(p))
    b=int(np.argmax(p))
    pair=sorted([a,int(i[a])])
    clean=np.isfinite(p)
    write("motif",dict(pair=pair,distance=float(p[a]),discord=b,discord_distance=float(p[b]),
                       discord_over_median=float(p[b]/np.median(p[clean])),
                       profile_seconds=perf_counter()-start))
    np.savez(OUT/"motif.npz",profile=p,neighbor=i)
    table("motif",["start","distance","nearest_neighbor"],zip(np.arange(len(p)),p,i))


def fluss():
    import stumpy
    with np.load(OUT/"fixture.npz") as f:
        y=f["regime"]
    start=perf_counter()
    p=stumpy.stump(y,M)
    cac,locations=stumpy.fluss(np.asarray(p.I_,dtype=np.int64),L=M,n_regimes=2)
    idx=int(locations[0])
    write("fluss",dict(boundary=idx,cac_at_boundary=float(cac[idx]),absolute_error=abs(idx-CHANGE),
                       seconds=perf_counter()-start))
    np.savez(OUT/"fluss.npz",cac=cac,boundary=locations)
    table("fluss",["start","corrected_arc_curve"],zip(np.arange(len(cac)),cac))


def multi():
    import stumpy
    with np.load(OUT/"fixture.npz") as f:
        y=f["channels"]
    start=perf_counter()
    p,i=stumpy.mstump(y,M)
    a=int(np.argmin(p[1]))
    b=int(i[1,a])
    sub=stumpy.subspace(y,M,a,b,k=1)
    write("multi",dict(pair=sorted([a,b]),distance=float(p[1,a]),selected_channels=sub.tolist(),
                       finite=bool(np.isfinite(p).all()),minimum=float(p.min()),
                       minimum_2d_minus_1d=float(np.min(p[1]-p[0])),seconds=perf_counter()-start))
    np.savez(OUT/"multi.npz",profile=p,neighbor=i)


def report():
    r={key:read(key) for key in TASKS}
    a,b,c=(r[k] for k in TASKS)
    checks=dict(motif_indices=max(abs(i-j) for i,j in zip(a["pair"],MOTIFS))<=3,
                motif_distance=a["distance"]<.5,discord_index=abs(a["discord"]-DISCORD)<=5,
                discord_ratio=a["discord_over_median"]>2,
                fluss_boundary=b["absolute_error"]<=25,fluss_cac=b["cac_at_boundary"]<.35,
                profile_valid=c["finite"] and c["minimum"]>=0 and c["minimum_2d_minus_1d"]>=-1e-10,
                multi_motif=max(abs(i-j) for i,j in zip(c["pair"],JOINT))<=3)
    write("results",r)
    write("validation",checks)
    table("metrics",["check","passed"],checks.items())


def render():
    r=read("results")
    with np.load(OUT/"fixture.npz") as d:
        fig,axes=plt.subplots(2,1,figsize=(10,5),layout="constrained",sharex=True)
        axes[0].plot(d["signal"],lw=.7)
        with np.load(OUT/"motif.npz") as f:
            axes[1].plot(f["profile"],lw=.8)
        for ax in axes:
            for j,i in enumerate(MOTIFS):
                ax.axvspan(i,i+M,color="#20a486",alpha=.2,label="Planted motifs" if j==0 else None)
            ax.axvspan(DISCORD,DISCORD+M,color="#e76f51",alpha=.2,label="Planted discord")
            for j,i in enumerate(r["motif"]["pair"]):
                ax.axvline(i,color="#117566",ls="--",label="Recovered motifs" if j==0 else None)
            ax.axvline(r["motif"]["discord"],color="#bf4a31",ls="--",label="Recovered discord")
        axes[0].legend(ncol=2)
        axes[0].set_ylabel("Signal")
        axes[1].set(xlabel="Subsequence start",ylabel="Profile distance")
        fig.savefig(OUT/"motif.png",dpi=150)
        plt.close(fig)
        fig,axes=plt.subplots(2,1,figsize=(10,5),layout="constrained",sharex=True)
        axes[0].plot(d["regime"],lw=.65)
        with np.load(OUT/"fluss.npz") as f:
            axes[1].plot(f["cac"])
        for ax in axes:
            ax.axvline(CHANGE,color="#169987",label="Planted change")
            ax.axvline(r["fluss"]["boundary"],color="#c45c33",ls="--",label="FLUSS")
        axes[0].set_ylabel("Signal")
        axes[1].set(xlabel="Subsequence start",ylabel="Corrected arc curve")
        axes[1].legend()
        fig.savefig(OUT/"fluss.png",dpi=150)
        plt.close(fig)
        fig,axes=plt.subplots(3,1,figsize=(10,6),layout="constrained",sharex=True)
        for i in range(2):
            axes[i].plot(d["channels"][i],lw=.7)
            axes[i].set_ylabel(f"Channel {i+1}")
        with np.load(OUT/"multi.npz") as f:
            for i,p in enumerate(f["profile"],1):
                axes[2].plot(p,label=f"{i}D profile",lw=.8)
        for ax in axes:
            for i in JOINT:
                ax.axvspan(i,i+M,alpha=.2,color="#20a486")
            for i in r["multi"]["pair"]:
                ax.axvline(i,color="#117566",ls="--")
        axes[2].set(xlabel="Subsequence start",ylabel="Profile distance")
        axes[2].legend()
        fig.savefig(OUT/"multi.png",dpi=150)
        plt.close(fig)


if __name__=="__main__":
    {f.__name__:f for f in (stage,motif,fluss,multi,report,render)}[sys.argv[1]]()
