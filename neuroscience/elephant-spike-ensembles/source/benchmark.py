"""Compare regularity, estimated rates and synchrony in synthetic spike trains."""
import csv
import json
from pathlib import Path
import sys

from elephant.conversion import BinnedSpikeTrain
from elephant.kernels import GaussianKernel
from elephant.spike_train_correlation import correlation_coefficient
from elephant.spike_train_dissimilarity import van_rossum_distance
from elephant.spike_train_generation import StationaryGammaProcess, StationaryPoissonProcess, compound_poisson_process
from elephant.statistics import cv, fanofactor, instantaneous_rate, isi, lv
import matplotlib.pyplot as plt
from neo import SpikeTrain
import numpy as np
import quantities as pq

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
KEYS=("poisson","gamma","correlated")
N=20
T=20

def save(k,obj):
    (OUT/f"{k}.json").write_text(json.dumps(obj,indent=2,allow_nan=False))

def read(k):
    return json.loads((OUT/f"{k}.json").read_text())

def stage():
    np.random.seed(42)
    lam=20*pq.Hz
    p=StationaryPoissonProcess(rate=lam,t_stop=T*pq.s)
    g=StationaryGammaProcess(rate=lam,shape_factor=4,t_stop=T*pq.s)
    q=.3/(N-(N-1)*.3)
    a=np.zeros(N+1)
    a[1],a[N]=1-q,q
    groups=[p.generate_n_spiketrains(N),g.generate_n_spiketrains(N),
        compound_poisson_process(rate=lam,amplitude_distribution=a,t_stop=T*pq.s)]
    np.savez_compressed(OUT/"spikes.npz",**{f"{k}_{i}":s.rescale(pq.s).magnitude
        for k,group in zip(KEYS,groups) for i,s in enumerate(group)})
    save("manifest",dict(seed=42,rate_hz=20,neurons=N,duration_s=T,gamma_shape=4,
        shared_event_probability=float(q),target_pairwise_count_correlation=.3))

def load():
    with np.load(OUT/"spikes.npz") as f:
        return {k:[SpikeTrain(f[f"{k}_{i}"]*pq.s,t_stop=T*pq.s) for i in range(N)] for k in KEYS}

def regularity():
    data={}
    for k,group in load().items():
        rows=[]
        for t in group:
            interval=isi(t).rescale(pq.s).magnitude
            # Fano on disjoint one-second windows of each stationary train.
            windows=[t.time_slice(i*pq.s,(i+1)*pq.s) for i in range(T)]
            rows.append(dict(cv=float(cv(interval)),lv=float(lv(interval)),
                fano=float(fanofactor(windows))))
        data[k]=dict(per_neuron=rows,**{n:float(np.mean([r[n] for r in rows]))
            for n in ("cv","lv","fano")})
    save("regularity",data)

def rates():
    data={}
    traces={}
    for k,g in load().items():
        est=instantaneous_rate(g,sampling_period=.01*pq.s,kernel=GaussianKernel(.05*pq.s))
        traces[k]=est.rescale(pq.Hz).magnitude.mean(axis=1)
        traces["time"]=est.times.rescale(pq.s).magnitude
        data[k]=dict(kernel_sigma_ms=50,mean_hz=float(traces[k].mean()),
            raw_hz=float(sum(len(x) for x in g)/(N*T)))
    np.savez_compressed(OUT/"rates.npz",**traces)
    save("rates",data)

def synchrony():
    data={}
    arrays={}
    off=np.triu_indices(N,1)
    for k,g in load().items():
        a=correlation_coefficient(BinnedSpikeTrain(g,bin_size=.01*pq.s))
        d=van_rossum_distance(g,time_constant=.02*pq.s)
        arrays[k]=a
        arrays[f"{k}_distance"]=d
        data[k]=dict(mean_correlation=float(a[off].mean()),mean_van_rossum=float(d[off].mean()),
            bin_ms=10,van_rossum_tau_ms=20)
    np.savez_compressed(OUT/"synchrony.npz",**arrays)
    save("synchrony",data)

def report():
    a,b,c=map(read,("regularity","rates","synchrony"))
    p,g=a["poisson"],a["gamma"]
    r0=c["poisson"]["mean_correlation"]
    r1=c["correlated"]["mean_correlation"]
    checks=dict(poisson_cv=.90<=p["cv"]<=1.10,poisson_fano=.85<=p["fano"]<=1.15,
        gamma_cv=.40<=g["cv"]<=.60,gamma_fano=.15<=g["fano"]<=.35,
        cv_separation=g["cv"]<p["cv"]-.30,rate_recovery=all(17<=b[k]["mean_hz"]<=23 for k in KEYS),
        correlated_minimum=r1>=.20,poisson_null=abs(r0)<=.05,correlation_gap=r1-r0>=.18,
        distance_order=c["correlated"]["mean_van_rossum"]<c["poisson"]["mean_van_rossum"])
    save("validation",dict(checks=checks,regularity=a,rates=b,synchrony=c))
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(("ensemble","CV","LV","Fano","kernel_rate_Hz","correlation","Van_Rossum"))
        for k in KEYS:
            w.writerow((k,a[k]["cv"],a[k]["lv"],a[k]["fano"],b[k]["mean_hz"],
                c[k]["mean_correlation"],c[k]["mean_van_rossum"]))

def render():
    def finish(fig,name):
        fig.savefig(OUT/f"{name}.png",dpi=150,bbox_inches="tight",facecolor="white")
        plt.close(fig)
    fig,axs=plt.subplots(3,1,figsize=(9,7),sharex=True,layout="constrained")
    for ax,(k,g) in zip(axs,load().items()):
        ax.eventplot([t.magnitude[t.magnitude<2] for t in g],linewidths=.75)
        ax.set(ylabel="Neuron",title=k.capitalize())
    axs[-1].set_xlabel("Time (s)")
    finish(fig,"raster")
    fig,axs=plt.subplots(1,2,figsize=(12,4),layout="constrained")
    a=read("regularity")
    for i,k in enumerate(KEYS):
        axs[0].bar(np.arange(3)+(i-1)*.24,[a[k][j] for j in ("cv","lv","fano")],.24,label=k.capitalize())
    axs[0].set(xticks=np.arange(3),xticklabels=("ISI CV","Local variation","1 s Fano"),ylabel="Dimensionless")
    axs[0].legend()
    with np.load(OUT/"rates.npz") as rates:
        for k in KEYS:
            axs[1].plot(rates["time"][:500],rates[k][:500],label=k.capitalize(),alpha=.85)
    axs[1].axhline(20,ls="--",c="gray")
    axs[1].set(xlabel="Time (s)",ylabel="Population mean rate (Hz)")
    axs[1].legend()
    finish(fig,"regularity-rates")
    fig,axs=plt.subplots(1,3,figsize=(11,4),layout="constrained")
    with np.load(OUT/"synchrony.npz") as x:
        for ax,k in zip(axs,KEYS):
            a=x[k].copy(); np.fill_diagonal(a,np.nan)
            m=ax.imshow(a,vmin=-.4,vmax=.4,cmap="coolwarm")
            ax.set(title=k.capitalize(),xlabel="Neuron",ylabel="Neuron")
        fig.colorbar(m,ax=axs,label="10 ms count correlation")
    finish(fig,"synchrony")

if __name__=="__main__":
    {f.__name__:f for f in (stage,regularity,rates,synchrony,report,render)}[sys.argv[1]]()
