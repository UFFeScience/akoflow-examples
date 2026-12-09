"""Synthetic transmission-line, SOLT and impedance-step diagnostics."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import skrf as rf
from skrf.calibration import SOLT

out=Path("outputs")
out.mkdir(exist_ok=True)
vel=2e8
distance=.4
delay=2*distance/vel


def save(name,m):
    (out/f"{name}.json").write_text(json.dumps(m,indent=2,allow_nan=False)+"\n")


def load(name):
    return rf.Network(out/f"{name}.s2p")


def csv(name,data,head):
    np.savetxt(out/f"{name}.csv",data,delimiter=",",header=head,comments="")


def fig(f,name):
    f.savefig(out/f"{name}.png",dpi=145)
    plt.close(f)


def network(f,s):
    return rf.Network(frequency=f,s=s,z0=50)


def stage():
    f=rf.Frequency(10,10000,1001,unit="MHz")
    gamma=.025*np.sqrt(f.f/1e9)+2j*np.pi*f.f/vel
    def line(z,d):
        return rf.media.DefinedGammaZ0(frequency=f,z0=z,z0_port=50,gamma=gamma).line(d,unit="m")
    dut=line(50,.4)**line(75,.2)
    left,right=line(67,.12),line(42,.16)
    dut.write_touchstone(out/"true")
    (left**dut**right).write_touchstone(out/"measured")
    for name,v in (("short",-1),("open",1),("load",0),("thru",None)):
        s=np.broadcast_to(np.array([[v,0],[0,v]]) if v is not None else np.array([[0,1],[1,0]]),(len(f),2,2)).copy()
        ideal=network(f,s)
        ideal.write_touchstone(out/f"ideal-{name}")
        (left**ideal**right).write_touchstone(out/f"raw-{name}")
    # Isolate the first step for TDR. A matched semi-infinite 75-ohm section
    # returns no far-end echo. Use lossless propagation for this reference.
    response=.2*np.exp(-2j*np.pi*f.f*delay)
    rf.Network(frequency=f,s=response[:,None,None],z0=50).write_touchstone(out/"tdr-reference")
    save("manifest",dict(synthetic=True,frequency_start_hz=1e7,frequency_stop_hz=1e10,points=1001,
                         port_impedance_ohm=50,section_impedance_ohm=75,tdr_step_distance_m=distance,
                         tdr_reference_coefficient=.2,tdr_round_trip_ns=delay*1e9))


def invariants():
    dut=load("true")
    s=dut.s
    p=np.sum(abs(s[:,:,0])**2,axis=1)
    singular=np.linalg.svd(s,compute_uv=False)[:,0]
    recip=np.max(abs(s[:,1,0]-s[:,0,1]))
    save("invariants",dict(max_port_power=float(p.max()),max_singular_value=float(singular.max()),reciprocity_error=float(recip)))
    csv("invariants",np.c_[dut.f,p,singular,abs(s[:,0,0]),abs(s[:,1,0])],"frequency_hz,port_power,max_singular_value,abs_s11,abs_s21")


def calibrate():
    names=["short","open","load","thru"]
    cal=SOLT(measured=[load(f"raw-{n}") for n in names],ideals=[load(f"ideal-{n}") for n in names],n_thrus=1)
    dut,measured=load("true"),load("measured")
    fixed=cal.apply_cal(measured)
    fixed.write_touchstone(out/"calibrated")
    before=np.max(abs(measured.s-dut.s),axis=(1,2))
    after=np.max(abs(fixed.s-dut.s),axis=(1,2))
    save("calibration",dict(raw_max_error=float(before.max()),calibrated_max_error=float(after.max())))
    csv("calibration",np.c_[dut.f,before,after],"frequency_hz,max_raw_complex_error,max_calibrated_complex_error")


def tdr():
    nt=rf.Network(out/"tdr-reference.s1p").extrapolate_to_dc()
    t,y=nt.step_response(pad=1024)
    impulse=np.gradient(y,t)
    search=(t>0)&(t<2*delay)
    peak=t[search][np.argmax(impulse[search])]
    plateau=float(np.median(y[(t>delay+1e-9)&(t<delay+4e-9)]))
    save("tdr",dict(plateau=plateau,expected=.2,peak_ns=float(peak*1e9),expected_ns=delay*1e9,
                    distance_m=float(peak*vel/2)))
    csv("tdr",np.c_[t*1e9,y,impulse/1e9],"time_ns,reflection,derivative_per_ns")


def report():
    results={n:json.loads((out/f"{n}.json").read_text()) for n in ("invariants","calibration","tdr")}
    i,c,t=results.values()
    checks=dict(passivity=i["max_port_power"]<=1+1e-12 and i["max_singular_value"]<=1+1e-12,
                reciprocity=i["reciprocity_error"]<=1e-12,calibration=c["raw_max_error"]>.1 and c["calibrated_max_error"]<=1e-6,
                tdr_coefficient=abs(t["plateau"]-.2)<=.03,tdr_arrival=abs(t["peak_ns"]-t["expected_ns"])<=.15)
    save("results",results);save("validation",checks)


def gallery():
    dut,raw,fixed=(load(n) for n in ("true","measured","calibrated"))
    f,(a,b)=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    dut.plot_s_smith(m=0,n=0,ax=a,label="True S11")
    a.set_title("DUT reflection on Smith chart")
    x=dut.f/1e9
    for m,n,label in ((0,0,"S11"),(1,0,"S21")):
        b.plot(x,20*np.log10(np.maximum(abs(dut.s[:,m,n]),1e-8)),label=label)
    b.set(title="50 Ω line cascaded with a 75 Ω section",xlabel="Frequency (GHz)",ylabel="Magnitude (dB)");b.legend()
    fig(f,"network")
    f,(a,b)=plt.subplots(1,2,figsize=(10,3.5),layout="constrained")
    for d,l,style in [(dut,"Ideal","-"),(raw,"Raw","-"),(fixed,"SOLT corrected","--")]:
        a.plot(x,20*np.log10(np.maximum(abs(d.s[:,1,0]),1e-8)),style,label=l)
    a.set(xlabel="Frequency (GHz)",ylabel="|S21| (dB)",title="Before and after calibration");a.legend()
    for d,l in [(raw,"Raw"),(fixed,"Corrected")]:
        b.semilogy(x,np.maximum(np.max(abs(d.s-dut.s),axis=(1,2)),1e-18),label=l)
    b.set(xlabel="Frequency (GHz)",ylabel="Max complex S-parameter error",title="Difference from known DUT");b.legend()
    fig(f,"calibration")
    tt,y,g=np.loadtxt(out/"tdr.csv",delimiter=",",skiprows=1,unpack=True)
    f,ax=plt.subplots(figsize=(8,3.5),layout="constrained")
    ax.plot(tt,y,label="Band-limited step response");ax.axhline(.2,ls=":",label="Theoretical reflection")
    ax.axvline(delay*1e9,c=".4",ls="--",label="Expected round trip")
    ax.set(xlim=(-1,10),xlabel="Round-trip time (ns)",ylabel="Reflection coefficient",title="Isolated 50 Ω → 75 Ω impedance step");ax.legend()
    fig(f,"tdr")


{"stage":stage,"invariants":invariants,"calibrate":calibrate,"tdr":tdr,"report":report,"gallery":gallery}[sys.argv[1]]()
