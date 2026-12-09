"""Synthetic audio verification for spectra, HPSS and rhythm."""
import csv
import json
from pathlib import Path
import sys

import librosa as lr
import matplotlib.pyplot as plt
import numpy as np
from scipy.io.wavfile import write as wavwrite
from scipy.signal import find_peaks

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
SR=22050
FFT=2048
HOP=512
RHYTHM_HOP=256
TONES=np.array([440.,659.25,880.])
BRANCHES=("spectral","hpss","rhythm")


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def wav(name,y):
    wavwrite(OUT/f"{name}.wav",SR,np.round(np.clip(y,-1,1)*32767).astype(np.int16))


def stage():
    rng=np.random.default_rng(42)
    t=np.arange(8*SR)/SR
    tone=sum(a*np.sin(2*np.pi*f*t) for a,f in zip((.25,.17,.13),TONES))
    perc=np.zeros_like(t)
    onsets=np.arange(0,8,.5)
    transient=np.arange(round(.055*SR))/SR
    for time in onsets:
        i=round(time*SR)
        burst=.36*rng.normal(size=len(transient))*np.exp(-transient/.008)
        perc[i:i+len(burst)]+=burst
    mix=tone+perc+rng.normal(0,.01,len(t))
    scale=min(1.,.95/np.max(abs(mix)))
    mix,tone,perc=(np.asarray(scale*v,dtype=np.float32) for v in (mix,tone,perc))
    np.savez_compressed(OUT/"audio.npz",mix=mix,harmonic=tone,percussive=perc,onsets=onsets)
    wav("mixture",mix)
    write("manifest",dict(seed=42,sample_rate=SR,duration=8,tones_hz=TONES.tolist(),
                          bpm=120,impulses=len(onsets),analysis_fft=FFT,analysis_hop=HOP,rhythm_hop=RHYTHM_HOP))


def spectral():
    with np.load(OUT/"audio.npz") as f:
        y=f["mix"]
    z=lr.stft(y,n_fft=FFT,hop_length=HOP)
    restored=lr.istft(z,hop_length=HOP,length=len(y))
    mag=np.abs(z)
    power=np.mean(mag[:,2:-2]**2,axis=1)
    peaks,_=find_peaks(power)
    bins=np.sort(peaks[np.argsort(power[peaks])[-3:]])
    log_power=np.log(np.maximum(power,1e-20))
    a,b,c=(log_power[bins+i] for i in (-1,0,1))
    refined=(bins+.5*(a-c)/(a-2*b+c))*SR/FFT
    mel=lr.feature.melspectrogram(S=mag**2,sr=SR,n_fft=FFT,hop_length=HOP,n_mels=96,fmax=4000)
    cqt=np.abs(lr.cqt(y,sr=SR,hop_length=HOP,n_bins=84))
    ranks=np.argsort(cqt.mean(axis=1))[-3:]
    write("spectral",dict(roundtrip=float(np.linalg.norm(y-restored)/np.linalg.norm(y)),
                         peaks_hz=refined.tolist(),tone_error_hz=np.abs(refined-TONES).tolist(),
                         cqt_top_frequencies_hz=lr.cqt_frequencies(84,fmin=lr.note_to_hz("C1"))[ranks].tolist()))
    np.savez_compressed(OUT/"spectral.npz",stft_db=lr.amplitude_to_db(mag,ref=np.max),
                        mel_db=lr.power_to_db(mel,ref=np.max),cqt_db=lr.amplitude_to_db(cqt,ref=np.max))


def hpss():
    with np.load(OUT/"audio.npz") as f:
        mix,tone,perc=(f[k] for k in ("mix","harmonic","percussive"))
    h,p=lr.effects.hpss(mix,n_fft=FFT,hop_length=HOP)
    def snr(ref,est):
        return float(20*np.log10(np.linalg.norm(ref)/np.linalg.norm(ref-est)))
    write("hpss",dict(conservation=float(np.linalg.norm(mix-(h+p))/np.linalg.norm(mix)),
                     harmonic_correlation=float(np.corrcoef(h,tone)[0,1]),
                     percussive_correlation=float(np.corrcoef(p,perc)[0,1]),
                     harmonic_snr_gain=snr(tone,h)-snr(tone,mix),
                     percussive_snr_gain=snr(perc,p)-snr(perc,mix)))
    wav("harmonic",h)
    wav("percussive",p)
    np.savez_compressed(OUT/"hpss.npz",mix=mix,h=h,p=p,
                        spectra=np.stack([lr.amplitude_to_db(np.abs(lr.stft(v,n_fft=FFT,hop_length=HOP)),ref=np.max)
                                          for v in (mix,h,p)]))


def rhythm():
    with np.load(OUT/"audio.npz") as f:
        y,expected=f["mix"],f["onsets"][1:]
    env=lr.onset.onset_strength(y=y,sr=SR,hop_length=RHYTHM_HOP)
    onsets=lr.onset.onset_detect(onset_envelope=env,sr=SR,hop_length=RHYTHM_HOP,units="time")
    bpm,beats=lr.beat.beat_track(onset_envelope=env,sr=SR,hop_length=RHYTHM_HOP,units="time",trim=False)
    used=set()
    errors=[]
    for time in expected:
        matches=sorted((abs(float(o-time)),i) for i,o in enumerate(onsets) if i not in used)
        if matches and matches[0][0]<=.08:
            err,i=matches[0]
            used.add(i)
            errors.append(err)
    write("rhythm",dict(bpm=float(np.asarray(bpm).ravel()[0]),expected_onsets=len(expected),matched=len(errors),
                       detections=len(onsets),recall=len(errors)/len(expected),precision=len(errors)/max(1,len(onsets)),
                       timing_mae=float(np.mean(errors)) if errors else None))
    np.savez(OUT/"rhythm.npz",env=env,onsets=onsets,expected=expected,beats=beats)


def report():
    r={k:read(k) for k in BRANCHES}
    s,h,p=(r[k] for k in BRANCHES)
    checks=dict(roundtrip=s["roundtrip"]<=1e-6,tones=max(s["tone_error_hz"])<=5,
                conservation=h["conservation"]<=1e-6,harmonic=h["harmonic_correlation"]>=.85,
                percussive=h["percussive_correlation"]>=.8,tempo=abs(p["bpm"]-120)<=2,
                timing=p["timing_mae"] is not None and p["timing_mae"]<=.025,recall=p["recall"]>=.9)
    write("results",r)
    write("validation",checks)
    with (OUT/"metrics.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["branch","metric","value"])
        w.writerows((k,a,b) for k,v in r.items() for a,b in v.items() if isinstance(b,(int,float)))


def render():
    with np.load(OUT/"spectral.npz") as d:
        fig,axes=plt.subplots(3,1,figsize=(10,7),layout="constrained")
        z=d["stft_db"][:114]
        axes[0].imshow(z,origin="lower",aspect="auto",extent=[0,8,0,113*SR/FFT],vmin=-60,cmap="magma")
        for f in TONES:
            axes[0].axhline(f,color="cyan",lw=.6)
        axes[0].set_title("STFT with injected tone frequencies")
        axes[0].set_ylabel("Frequency (Hz)")
        for ax,k,label,title in zip(axes[1:],("mel_db","cqt_db"),("Mel bin","CQT bin"),("Mel spectrogram","Constant-Q transform")):
            ax.imshow(d[k],origin="lower",aspect="auto",extent=[0,8,0,len(d[k])],vmin=-60,cmap="magma")
            ax.set(title=title,ylabel=label)
        axes[-1].set_xlabel("Time (s)")
        fig.savefig(OUT/"spectral.png",dpi=150)
        plt.close(fig)
    with np.load(OUT/"hpss.npz") as d:
        fig,axes=plt.subplots(3,2,figsize=(10,6),layout="constrained")
        for i,(key,label) in enumerate(zip(("mix","h","p"),("Mixture","Harmonic","Percussive"))):
            t=np.arange(SR)/SR
            axes[i,0].plot(t,d[key][:SR],lw=.55)
            axes[i,0].set_ylabel(label)
            axes[i,1].imshow(d["spectra"][i],origin="lower",aspect="auto",extent=[0,8,0,SR/2],vmin=-55,cmap="magma")
        axes[0,0].set_title("First second")
        axes[0,1].set_title("Full spectrogram")
        axes[-1,0].set_xlabel("Time (s)")
        axes[-1,1].set_xlabel("Time (s)")
        fig.savefig(OUT/"hpss.png",dpi=150)
        plt.close(fig)
    with np.load(OUT/"rhythm.npz") as d:
        fig,ax=plt.subplots(figsize=(10,3.5),layout="constrained")
        env=d["env"]
        ax.plot(np.arange(len(env))*RHYTHM_HOP/SR,env,label="Onset strength")
        for k,label,y,color in (("expected","True clicks",1.14,"#187984"),("onsets","Detected onsets",1.07,"#d1732c"),
                                ("beats","Estimated beats",1.0,"#6d4791")):
            ax.scatter(d[k],np.full(len(d[k]),max(env)*y),marker="|",color=color,label=label)
        ax.set(xlabel="Time (s)",ylabel="Onset strength")
        ax.legend(ncols=2)
        fig.savefig(OUT/"rhythm.png",dpi=150)
        plt.close(fig)


if __name__=="__main__":
    {f.__name__:f for f in (stage,spectral,hpss,rhythm,report,render)}[sys.argv[1]]()
