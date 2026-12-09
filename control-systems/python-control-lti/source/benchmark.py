"""Linear control experiments for a plant, cart-pole and noisy double integrator."""
import csv
import json
from pathlib import Path
import sys

import control as ct
import matplotlib.pyplot as plt
import numpy as np

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
BRANCHES=("pid","lqr","kalman")


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def table(name,keys,rows):
    with (OUT/f"{name}.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(keys)
        w.writerows(rows)


def stage():
    M,m,l,g,b=0.5,0.2,0.3,9.81,.1
    # Point-mass pendulum linearized around its upright equilibrium.
    A=[[0,1,0,0],[0,-b/M,-m*g/M,0],[0,0,0,1],[0,-b/(M*l),g*(M+m)/(M*l),0]]
    B=[[0],[1/M],[0],[1/(M*l)]]
    dt=.05
    write("manifest",dict(seed=42,pid=dict(kp=10,ki=7,kd=1,tau=.05,plant=[1,8,17,10]),
          cartpole=dict(A=A,B=B,Q=[10,1,55,1],R=.2,x0=[0,0,.2,0],
                        parameters=dict(cart_mass=M,pole_mass=m,length=l,gravity=g,friction=b)),
          kalman=dict(dt=dt,A=[[1,dt],[0,1]],G=[[dt*dt/2],[dt]],C=[[1,0]],Q=.02,R=.09,steps=800)))


def pid():
    cfg=read("manifest")["pid"]
    s=ct.tf("s")
    plant=ct.tf([1],cfg["plant"])
    controller=cfg["kp"]+cfg["ki"]/s+cfg["kd"]*s/(1+cfg["tau"]*s)
    loop=plant*controller
    sys=ct.feedback(loop)
    gm,pm,wg,wp=ct.margin(loop)
    p=ct.poles(sys)
    time,y=ct.step_response(sys,T=np.linspace(0,30,1501))
    w=np.geomspace(.05,200,400)
    fr=ct.frequency_response(loop,w)
    mag=20*np.log10(fr.magnitude)
    phase=np.rad2deg(np.unwrap(fr.phase))
    table("pid",["time","output"],zip(time,y))
    np.savez(OUT/"pid.npz",time=time,y=y,w=w,mag=mag,phase=phase)
    write("pid",dict(gain_margin=float(gm),phase_margin=float(pm),gain_cross=float(wp),
                     phase_cross=float(wg),steady_state_error=float(abs(1-ct.dcgain(sys))),
                     finite_horizon_error=float(abs(1-y[-1])),overshoot_pct=float(100*max(0.,np.max(y)-1)),
                     maximum_pole_real=float(max(p.real))))


def lqr():
    d=read("manifest")["cartpole"]
    A,B,Q,R=np.asarray(d["A"]),np.asarray(d["B"]),np.diag(d["Q"]),np.array([[d["R"]]])
    K,P,_=ct.lqr(A,B,Q,R,method="scipy")
    F=A-B@K
    op,cl=np.linalg.eigvals(A),np.linalg.eigvals(F)
    residual=A.T@P+P@A-P@B@np.linalg.solve(R,B.T@P)+Q
    time,states=ct.initial_response(ct.ss(F,B,np.eye(4),np.zeros((4,1))),
                                    T=np.linspace(0,10,1001),X0=d["x0"])
    control=-(K@states).ravel()
    table("lqr",["time","position","velocity","angle","angular_velocity","force"],zip(time,*states,control))
    np.savez(OUT/"lqr.npz",time=time,state=states,open_poles=op,closed_poles=cl,force=control)
    write("lqr",dict(open_max_real=float(max(op.real)),closed_max_real=float(max(cl.real)),
                     care=float(np.linalg.norm(residual)),angle_final=float(abs(states[2,-1])),
                     peak_force=float(np.max(np.abs(control)))))


def kalman():
    d=read("manifest")
    rng=np.random.default_rng(d["seed"])
    k=d["kalman"]
    A,G,C=(np.array(k[name]) for name in ("A","G","C"))
    L,P,E=ct.dlqe(A,G,C,[[k["Q"]]],[[k["R"]]],method="scipy")
    x,estimate=np.zeros(2),np.zeros(2)
    records=[]
    for i in range(k["steps"]):
        measurement=float((C@x)[0]+rng.normal(scale=np.sqrt(k["R"])))
        records.append((i*k["dt"],x[0],measurement,estimate[0],x[1],estimate[1]))
        estimate=A@estimate+L[:,0]*(measurement-(C@estimate)[0])
        x=A@x+G[:,0]*rng.normal(scale=np.sqrt(k["Q"]))
    data=np.asarray(records)
    truth,measured,predicted=data[40:,1:4].T
    before,after=(float(np.sqrt(np.mean((truth-z)**2))) for z in (measured,predicted))
    table("kalman",["time","truth","measurement","prediction","velocity","velocity_prediction"],data)
    np.savez(OUT/"kalman.npz",records=data)
    write("kalman",dict(raw_rmse=before,kalman_rmse=after,rmse_reduction=1-after/before,
                       covariance_symmetry=float(np.linalg.norm(P-P.T)),minimum_covariance_eigenvalue=float(np.linalg.eigvalsh(P)[0]),
                       estimator_max_modulus=float(max(abs(E)))))


def report():
    r={k:read(k) for k in BRANCHES}
    p,l,k=(r[n] for n in BRANCHES)
    checks=dict(pid_error=p["steady_state_error"]<=1e-3,phase_margin=p["phase_margin"]>=45,
                gain_margin=p["gain_margin"]>=2,pid_stability=p["maximum_pole_real"]<0,
                open_loop_unstable=l["open_max_real"]>0,lqr_stability=l["closed_max_real"]<=-.5,
                care=l["care"]<=1e-10,final_angle=l["angle_final"]<=1e-3,
                covariance=k["covariance_symmetry"]<=1e-12 and k["minimum_covariance_eigenvalue"]>0,
                estimation_rmse=k["rmse_reduction"]>=.5)
    write("results",r)
    write("validation",checks)
    table("metrics",["branch","metric","value"],((branch,k,v) for branch,data in r.items() for k,v in data.items()))


def render():
    with np.load(OUT/"pid.npz") as d:
        fig=plt.figure(figsize=(10,4.6),layout="constrained")
        g=fig.add_gridspec(2,2)
        ax=fig.add_subplot(g[0,0])
        p=fig.add_subplot(g[1,0],sharex=ax)
        y=fig.add_subplot(g[:,1])
        ax.semilogx(d["w"],d["mag"])
        ax.axhline(0,color="gray",ls=":")
        ax.set(ylabel="Magnitude (dB)",title="PID loop gain")
        p.semilogx(d["w"],d["phase"])
        p.axhline(-180,color="gray",ls=":")
        p.set(xlabel="Angular frequency (rad/s)",ylabel="Phase (degrees)")
        y.plot(d["time"],d["y"])
        y.axhline(1,color="gray",ls=":")
        y.set(title="Closed-loop unit step",xlabel="Time (s)",ylabel="Output")
        fig.savefig(OUT/"pid.png",dpi=150)
        plt.close(fig)
    with np.load(OUT/"lqr.npz") as d:
        fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
        for k,label in (("open_poles","Open"),("closed_poles","LQR")):
            z=d[k]
            axes[0].scatter(z.real,z.imag,label=label)
        axes[0].axvline(0,color="gray",ls=":")
        axes[0].set(xlabel="Real part",ylabel="Imaginary part",title="Cart-pole poles")
        axes[0].legend()
        for i,l in ((0,"Cart position (m)"),(2,"Pole angle (rad)")):
            axes[1].plot(d["time"],d["state"][i],label=l)
        axes[1].set(xlabel="Time (s)",title="Response to initial tilt")
        axes[1].legend()
        fig.savefig(OUT/"lqr.png",dpi=150)
        plt.close(fig)
    with np.load(OUT/"kalman.npz") as d:
        t,x,y,m=d["records"][:250,:4].T
        fig,ax=plt.subplots(figsize=(9,4),layout="constrained")
        ax.scatter(t,y,s=7,alpha=.35,label="Sensor")
        ax.plot(t,x,label="True position")
        ax.plot(t,m,label="Kalman prediction")
        ax.set(xlabel="Time (s)",ylabel="Position (m)")
        ax.legend()
        fig.savefig(OUT/"kalman.png",dpi=150)
        plt.close(fig)


if __name__=="__main__":
    {f.__name__:f for f in (stage,pid,lqr,kalman,report,render)}[sys.argv[1]]()
