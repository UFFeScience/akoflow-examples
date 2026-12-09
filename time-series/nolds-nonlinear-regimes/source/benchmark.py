"""Nonlinear statistics for four controlled synthetic regimes."""
import csv
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import nolds
import numpy as np

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
N=2000
REGIMES=("logistic","white","brownian","sine")
LABELS=("Logistic map","White noise","Brownian walk","Periodic sine")
SCALES=np.unique(np.geomspace(8,256,19).astype(int))


def save(name,data):
    (OUT/(name+".json")).write_text(json.dumps(data,indent=2,allow_nan=False))


def read(name):
    return json.loads((OUT/(name+".json")).read_text())


def stage():
    rng=np.random.default_rng(42)
    z=.123456789
    lm=[]
    for i in range(N+256):
        z=4*z*(1-z)
        if i>=256:
            lm.append(z)
    white=rng.standard_normal(N)
    brown=rng.standard_normal(N).cumsum()
    sine=np.sin(2*np.pi*np.arange(N)/43.)
    np.savez_compressed(OUT/"regimes.npz",logistic=lm,white=white,brownian=brown,sine=sine)
    save("manifest",dict(seed=42,length=N,sine_period=43,logistic_r=4,
                         logistic_burn_in=256,lyapunov_emb_dim=2,lag=1,
                         trajectory_len=7,dfa_scales=SCALES.tolist()))


def branch(name):
    series=np.load(OUT/"regimes.npz")
    rows={}
    for k in REGIMES:
        a=series[k]
        a=(a-a.mean())/a.std()
        if name=="lyapunov":
            r,(t,d,fit)=nolds.lyap_r(a,emb_dim=2,lag=1,min_tsep=45,
                            trajectory_len=7,fit="poly",debug_data=True)
            spectrum=nolds.lyap_e(a,emb_dim=4,matrix_dim=2,min_nb=8,min_tsep=45)
            rows[k]=dict(rosenstein=float(r),eckmann=[float(x) if np.isfinite(x) else None for x in spectrum],
                         steps=t.tolist(),divergence=d.tolist(),fit=fit.tolist())
        elif name=="scaling":
            d,(nx,ny,line)=nolds.dfa(a,nvals=SCALES,fit_exp="poly",debug_data=True)
            h=nolds.hurst_rs(a,nvals=SCALES,fit="poly")
            rows[k]=dict(dfa=float(d),hurst_rs=float(h),log_scales=nx.tolist(),
                         log_fluctuations=ny.tolist(),fit=line.tolist())
        else:
            s=nolds.sampen(a,emb_dim=2,lag=1,tolerance=.2)
            d=nolds.corr_dim(a,emb_dim=3,lag=1,rvals=np.geomspace(.14,1.15,18),fit="poly")
            rows[k]=dict(sampen=float(s),correlation_dimension=float(d))
    save(name,rows)


def report():
    l,s,c=[read(k) for k in ("lyapunov","scaling","complexity")]
    a,b=(l[k]["rosenstein"] for k in ("logistic","sine"))
    w,z=(s[k]["dfa"] for k in ("white","brownian"))
    x,y,t=(c[k]["sampen"] for k in ("white","logistic","sine"))
    checks=dict(logistic_exponent=.55<=a<=.85,periodic_exponent=b<.05,
         exponent_separation=a>b+.45,white_scaling=.40<=w<=.60,brownian_scaling=1.35<=z<=1.65,
         scaling_separation=z-w>=.80,entropy_order=x>y>t,entropy_controls=x>1.5 and t<.25)
    with (OUT/"summary.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["regime","lyap_r","lyap_e_max","dfa","hurst_rs","sampen","corr_dim"])
        for k in REGIMES:
            spec=[v for v in l[k]["eckmann"] if v is not None]
            writer.writerow([k,l[k]["rosenstein"],max(spec,default=None),s[k]["dfa"],s[k]["hurst_rs"],
                            c[k]["sampen"],c[k]["correlation_dimension"]])
    save("validation",dict(checks=checks,logistic_lyapunov=a,sine_lyapunov=b,white_dfa=w,
                           brownian_dfa=z,white_entropy=x,logistic_entropy=y,sine_entropy=t))


def render():
    a=np.load(OUT/"regimes.npz")
    fig,axes=plt.subplots(2,2,figsize=(10,6),layout="constrained")
    for ax,k,label in zip(axes.flat,REGIMES,LABELS):
        ax.plot(a[k][:400],lw=.8);ax.set(title=label,xlabel="Sample")
    fig.savefig(OUT/"regimes.png",dpi=150);plt.close(fig)
    l,s,c=[read(k) for k in ("lyapunov","scaling","complexity")]
    fig,axes=plt.subplots(1,2,figsize=(10,4.5),layout="constrained")
    for k,label in zip(REGIMES,LABELS):
        axes[0].plot(l[k]["steps"],l[k]["divergence"],marker=".",label=label)
        axes[1].plot(s[k]["log_scales"],s[k]["log_fluctuations"],marker=".",label=label)
    axes[0].set(xlabel="Forward step",ylabel="Mean log separation",title="Rosenstein divergence")
    axes[1].set(xlabel="Log window size",ylabel="Log RMS fluctuation",title="DFA scaling")
    for ax in axes: ax.legend(fontsize=8)
    fig.savefig(OUT/"fits.png",dpi=150);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for ax,key,title in zip(axes,("sampen","correlation_dimension"),("Sample entropy","Correlation dimension")):
        ax.bar(range(4),[c[k][key] for k in REGIMES])
        ax.set(title=title,xticks=range(4),xticklabels=LABELS)
        ax.tick_params(axis="x",rotation=22)
    fig.savefig(OUT/"complexity.png",dpi=150)


step=sys.argv[1]
if step in ("lyapunov","scaling","complexity"):
    branch(step)
else:
    {"stage":stage,"report":report,"render":render}[step]()
