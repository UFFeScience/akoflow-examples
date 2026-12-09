"""Parallel diagnostics of the ObsPy RJOB example waveform."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from obspy import Trace, read
from obspy.signal.rotate import rotate_ne_rt
from obspy.signal.trigger import recursive_sta_lta, trigger_onset
from scipy.signal import detrend, hilbert, spectrogram, welch

out=Path("outputs")
out.mkdir(exist_ok=True)
channels=("EHZ","EHN","EHE")


def save(name,value):
    (out/f"{name}.json").write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")


def csv(name,array,header):
    np.savetxt(out/f"{name}.csv",array,delimiter=",",header=header,comments="")


def fig(f,name):
    f.savefig(out/f"{name}.png",dpi=145)
    plt.close(f)


def stage():
    stream=read()
    traces=[stream.select(station="RJOB",channel=c)[0] for c in channels]
    fs=traces[0].stats.sampling_rate
    assert all(t.stats.sampling_rate==fs and t.stats.starttime==traces[0].stats.starttime and len(t)==len(traces[0]) for t in traces)
    raw=np.array([t.data.astype(float) for t in traces])
    data=np.array([detrend(Trace(detrend(x)).taper(max_percentage=.05,type="cosine").data,type="constant") for x in raw])
    assert np.isfinite(data).all()
    np.savez_compressed(out/"waveform.npz",data=data,fs=fs)
    save("metadata",dict(station="RJOB",channels=channels,sample_rate_hz=fs,samples=data.shape[1],
                         start=str(traces[0].stats.starttime),duration_seconds=(data.shape[1]-1)/fs,
                         trace_ids=[t.id for t in traces],detrended_means=[float(a) for a in data.mean(axis=1)]))
    f,axes=plt.subplots(3,1,sharex=True,figsize=(9,5),layout="constrained")
    t=np.arange(raw.shape[1])/fs
    for ax,c,x in zip(axes,channels,raw):
        ax.plot(t,x,lw=.65);ax.set_ylabel(c)
    axes[0].set_title("Input waveforms in recorded counts")
    axes[-1].set_xlabel("Seconds since trace start")
    fig(f,"input")


def trigger(data,fs):
    t=np.arange(data.shape[1])/fs
    f,axes=plt.subplots(3,1,sharex=True,figsize=(9,5),layout="constrained")
    rows={}
    curves=[]
    for ax,c,x in zip(axes,channels,data):
        filtered=Trace(x.copy(),header={"sampling_rate":fs}).filter("bandpass",freqmin=1,freqmax=10,corners=4,zerophase=True).data
        cf=recursive_sta_lta(filtered,int(fs),int(10*fs))
        windows=[(int(a), int(b)) for a,b in trigger_onset(cf,3.5,1)]
        rows[c]=dict(peak_cf=float(cf.max()),windows_s=[[a/fs,b/fs] for a,b in windows])
        ax.plot(t,cf,lw=.7);ax.axhline(3.5,c="red",ls=":",lw=.8);ax.set_ylabel(c)
        for a,b in windows:ax.axvspan(a/fs,b/fs,alpha=.17,color="orange")
        curves.append(cf)
    axes[0].set_title("Recursive STA/LTA, 1–10 Hz")
    axes[-1].set_xlabel("Seconds since trace start")
    save("triggers",rows);csv("stalta",np.column_stack([t,*curves]),"time_s,EHZ,EHN,EHE");fig(f,"triggers")


def spectrum(data,fs):
    rows={}
    f,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    powers=[]
    for c,x in zip(channels,data):
        freq,p=welch(x,fs=fs,nperseg=256)
        envelope=np.abs(hilbert(x))
        rows[c]=dict(welch_peak_hz=float(freq[1+np.argmax(p[1:])]),envelope_peak_s=float(np.argmax(envelope)/fs),
                     parseval_power=float(np.sum(abs(np.fft.fft(x))**2)/len(x)**2))
        powers.append(p); axes[0].semilogy(freq,np.maximum(p,np.finfo(float).tiny),label=c)
    axes[0].set(xlabel="Frequency (Hz)",ylabel="PSD (counts²/Hz)",title="Welch spectra",xlim=(0,30))
    axes[0].legend()
    hz,t,psd=spectrogram(data[0],fs=fs,nperseg=256,noverlap=224)
    im=axes[1].pcolormesh(t,hz,10*np.log10(np.maximum(psd,1e-20)),shading="auto")
    axes[1].set(xlabel="Time (s)",ylabel="Frequency (Hz)",ylim=(0,30),title="Vertical spectrogram")
    f.colorbar(im,ax=axes[1],label="PSD (dB re 1 count²/Hz)")
    save("spectral",rows);csv("psd",np.column_stack([freq,*powers]),"frequency_hz,EHZ,EHN,EHE");fig(f,"spectral")


def polarize(data,fs):
    n=int(2*fs)
    trail=[]
    for start in range(0,data.shape[1]-n+1,int(fs/2)):
        w=data[:,start:start+n]
        val,vec=np.linalg.eigh(np.cov(w))
        low,mid,high=np.maximum(val,0)
        rect=1-(mid+low)/(2*high) if high else 0.
        plan=1-2*low/(high+mid) if high else 0.
        incidence=np.degrees(np.arccos(np.clip(abs(vec[0,-1]),0,1)))
        trail.append([(start+n/2)/fs,rect,plan,incidence,float(high)])
    trail=np.array(trail)
    # Pick the strongest covariance window independently of the STA/LTA branch.
    idx=int(np.argmax(trail[:,4]))
    start=round(trail[idx,0]*fs-n/2)
    v,north,east=data[:,start:start+n]
    angles=np.arange(0,360,5)
    ratios=[]
    for a in angles:
        radial,trans=rotate_ne_rt(north,east,float(a))
        ratios.append(float(np.dot(radial,radial)/max(np.dot(trans,trans),1e-300)))
    i=int(np.argmax(ratios))
    f,axes=plt.subplots(1,3,figsize=(12,3.6),layout="constrained")
    axes[0].plot(north,east,lw=.8);axes[0].set(xlabel="North (counts)",ylabel="East (counts)",title="Horizontal particle motion",aspect="equal")
    axes[1].plot(trail[:,0],trail[:,1],label="Rectilinearity");axes[1].plot(trail[:,0],trail[:,2],label="Planarity")
    axes[1].axvline(trail[idx,0],c=".4",ls=":");axes[1].set(xlabel="Window center (s)",ylim=(0,1.04));axes[1].legend()
    axes[2].plot(angles,ratios);axes[2].set(xlabel="Rotation (degrees)",ylabel="Radial / transverse energy",title="Horizontal rotation sweep")
    save("polarization",dict(window_center_s=float(trail[idx,0]),rectilinearity=float(trail[idx,1]),planarity=float(trail[idx,2]),
                              incidence_degrees=float(trail[idx,3]),radial_transverse_ratio=ratios[i],axis_degrees=int(angles[i]%180),
                              all_in_range=bool(np.all((trail[:,1:3]>=0)&(trail[:,1:3]<=1)) and np.all((trail[:,3]>=0)&(trail[:,3]<=90)))))
    csv("baz",np.column_stack([angles,ratios]),"rotation_degrees,radial_transverse_energy_ratio")
    csv("windows",trail,"time_s,rectilinearity,planarity,incidence_degrees,largest_eigenvalue")
    fig(f,"polarization")


def report():
    rows={name:json.loads((out/f"{name}.json").read_text()) for name in ("metadata","triggers","spectral","polarization")}
    m,t,s,p=rows.values()
    onsets=[v["windows_s"][0][0] for v in t.values() if v["windows_s"]]
    checks=dict(preprocessing=m["sample_rate_hz"]==100 and max(map(abs,m["detrended_means"]))<=1e-9,
                triggers_all=len(onsets)==3, trigger_onset_match=len(onsets)==3 and np.ptp(onsets)<=1,
                positive_spectral_power=all(x["parseval_power"]>0 for x in s.values()),
                vertical_envelope_within_trigger=any(a<=s["EHZ"]["envelope_peak_s"]<=b for a,b in t["EHZ"]["windows_s"]),
                polarization=p["all_in_range"] and p["radial_transverse_ratio"]>=1)
    save("validation",checks)
    save("measurements",rows)
    print(checks)


mode=sys.argv[1]
if mode=="stage":stage()
elif mode=="report":report()
else:
    with np.load(out/"waveform.npz") as d:
        {"trigger":trigger,"spectrum":spectrum,"polarize":polarize}[mode](d["data"],float(d["fs"]))
