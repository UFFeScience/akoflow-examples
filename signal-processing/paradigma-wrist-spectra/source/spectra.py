"""ParaDigMa gyro feature validation on planted periodic signals."""
from pathlib import Path
import json
import sys
import numpy as np
import pandas as pd
from scipy import signal

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
AMPLITUDES=(5,15,30,60)
FS=100
COLS=("gyroscope_x","gyroscope_y","gyroscope_z")
POWER_THRESHOLD=1.0

def emit(name,obj):
    (OUT/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")

def stage():
    t=np.arange(180*FS)/FS
    rng=np.random.default_rng(20260326)
    rest=rng.normal(0,.5,(len(t),3))
    trem=np.sin(2*np.pi*5*t[:,None]+np.array([0,.4,1.2]))*np.array([1,.45,.25])
    swing=22*np.sin(2*np.pi*t[:,None]+np.array([0,.3,.9]))*np.array([.25,1,.15])
    np.savez_compressed(OUT/"signals.npz", t=t, null=rest, swing=swing+rest,
                        **{f"a{a}":a*trem+rest for a in AMPLITUDES})

def preprocess(y):
    return signal.sosfiltfilt(signal.butter(4,[.3,20],btype="bandpass",fs=FS,output="sos"),y,axis=0)

def extract(d,key):
    from paradigma.config import TremorConfig
    from paradigma.pipelines.tremor_pipeline import extract_tremor_features
    frame=pd.DataFrame(preprocess(d[key]),columns=COLS)
    frame.insert(0,"time",d["t"])
    return extract_tremor_features(frame,TremorConfig(step="features"))

def summary(f):
    return dict(windows=len(f),peak_hz=float(f.freq_peak.median()),
        mean_power=float(f.tremor_power.mean()), flagged=int((f.tremor_power>POWER_THRESHOLD).sum()),
        finite=bool(np.isfinite(f.to_numpy()).all()))

def baseline():
    from paradigma.feature_extraction import compute_dominant_frequency
    d=np.load(OUT/"signals.npz")
    f=extract(d,"a30")
    f.to_csv(OUT/"baseline.csv",index=False)
    freqs,psd=signal.welch(preprocess(d["swing"]),fs=FS,nperseg=400,axis=0)
    peak=compute_dominant_frequency(freqs,psd.sum(axis=1)[None,:],.5,2.5)[0]
    emit("baseline.json",dict(**summary(f),swing_peak_hz=float(peak)))

def sweep():
    d=np.load(OUT/"signals.npz")
    pd.DataFrame([dict(amplitude_deg_s=a,**summary(extract(d,f"a{a}")))
                  for a in AMPLITUDES]).to_csv(OUT/"sweep.csv",index=False)

def null():
    d=np.load(OUT/"signals.npz")
    emit("null.json",summary(extract(d,"null")))

def report():
    b=json.loads((OUT/"baseline.json").read_text())
    n=json.loads((OUT/"null.json").read_text())
    s=pd.read_csv(OUT/"sweep.csv")
    p=s.mean_power
    ratio=float(p.iloc[-1]/p.iloc[0]); null_fraction=n["mean_power"]/b["mean_power"]
    emit("validation.json",dict(checks=dict(tremor_frequency=b["finite"] and abs(b["peak_hz"]-5)<=.25,
        arm_swing=abs(b["swing_peak_hz"]-1)<=.25,
        monotonic_power=bool((p.diff().iloc[1:]>0).all() and ratio>=50 and s.finite.all()),
        rest_null=n["finite"] and null_fraction<.01 and n["flagged"]==0),
        baseline=b,null=n,power_ratio=ratio,null_fraction=null_fraction))

def render():
    import matplotlib.pyplot as plt
    d=np.load(OUT/"signals.npz")
    fig,axes=plt.subplots(3,1,figsize=(8,6),sharex=True,layout="constrained")
    for ax,key,label in zip(axes,("a30","swing","null"),("5 Hz tremor","1 Hz arm swing","Stationary noise")):
        ax.plot(d["t"][:200],d[key][:200])
        ax.set(title=label,ylabel="°/s")
    axes[0].legend(["X","Y","Z"],ncol=3)
    axes[-1].set_xlabel("Time (s)")
    fig.savefig(OUT/"signals.png",dpi=150);plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    for key,label in [("a30","5 Hz tremor"),("swing","1 Hz arm swing"),("null","Stationary noise")]:
        freq,p=signal.welch(preprocess(d[key]),fs=FS,nperseg=400,axis=0)
        select=(freq>=.25)&(freq<=12)
        ax.semilogy(freq[select],p.sum(axis=1)[select],label=label)
    ax.axvspan(3,7,alpha=.13,color="C0",label="Tremor band")
    ax.legend();ax.set(xlabel="Frequency (Hz)",ylabel="Summed PSD ((°/s)²/Hz)",title="Spectral separation of planted signals")
    fig.savefig(OUT/"spectra.png",dpi=150);plt.close(fig)
    s=pd.read_csv(OUT/"sweep.csv")
    fig,ax=plt.subplots(figsize=(7,4),layout="constrained")
    amp=s.amplitude_deg_s
    ax.loglog(amp,s.mean_power,"o-",label="ParaDigMa feature")
    ax.loglog(amp,s.mean_power.iloc[0]*(amp/amp.iloc[0])**2,"--",label="Quadratic reference")
    ax.set(xlabel="Planted X-axis amplitude (°/s)",ylabel="Mean tremor-power feature",title="Power scaling with input amplitude")
    ax.legend();fig.savefig(OUT/"amplitude.png",dpi=150)

if __name__=="__main__":
    globals()[sys.argv[1]]()
