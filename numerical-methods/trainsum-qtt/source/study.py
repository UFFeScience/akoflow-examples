"""Quantics compression of smooth signals and white noise."""
import csv
import json
from pathlib import Path
import sys
import time

import numpy as np
from trainsum import TrainSum

OUT = Path("outputs")
DEPTHS = (10, 12, 14)
EPS = (1e-4, 1e-6, 1e-8, 1e-10)

def source(name):
    local = OUT/name
    if local.is_file():
        return local
    candidates = list(Path("inputs").rglob(name))
    if len(candidates) != 1:
        raise FileNotFoundError(f"Expected one {name}: {candidates}")
    return candidates[0]

def json_out(name, data):
    (OUT/name).write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")

def read_json(name):
    return json.loads(source(name).read_text())

def csv_out(name, rows):
    with (OUT/name).open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def read_csv(name):
    with source(name).open(newline="") as f:
        return list(csv.DictReader(f))

def prepare():
    values = {}
    for r in DEPTHS:
        x = (np.arange(2**r)+.5)/2**r
        values[f"x{r}"] = x
        values[f"smooth{r}"] = (.75 + np.exp(-((x-.32)/.16)**2)
                                + .18*np.exp(-((x-.69)/.045)**2)*np.cos(2*np.pi*41*x))
    values["noise"] = np.random.default_rng(1337).normal(size=2**12)
    np.savez(OUT/"signals.npz",**values)
    json_out("design.json",dict(grid_depths=DEPTHS, cutoffs=EPS, seed_noise=1337,
                                grid="midpoints of [0,1]", signal="analytic Gaussian-envelope mixture"))

def decompose(signal, r, eps):
    model=TrainSum(np)
    shape=model.trainshape(model.dimension([2]*r))
    start=time.perf_counter()
    with model.decomposition(max_rank=2**(r//2),cutoff=eps):
        train=model.tensortrain(shape,signal)
    elapsed=time.perf_counter()-start
    approx=np.asarray(train.to_tensor()).reshape(-1)
    param=sum(np.size(c) for c in train.cores)
    result=dict(r=r,eps=eps,relative_l2=float(np.linalg.norm(approx-signal)/np.linalg.norm(signal)),
                max_rank=max(c.shape[-1] for c in train.cores),parameters=int(param),
                compression=float(signal.size/param),decomposition_seconds=elapsed)
    return result,model,train,approx

def baseline(data):
    signal=data["smooth12"]
    out,model,train,dense=decompose(signal,12,1e-10)
    contracted=float(model.einsum("i,i->",train,train))
    reference=float(np.dot(signal,signal))
    out.update(energy_qtt=contracted,energy_dense=reference,
               relative_contraction_error=abs(contracted-reference)/reference)
    np.save(OUT/"baseline-reconstruction.npy",dense)
    json_out("baseline.json",out)

def sweep(data):
    csv_out("sweep.csv",[decompose(data[f"smooth{r}"],r,e)[0] for r in DEPTHS for e in EPS])

def control(data):
    n,*_=decompose(data["noise"],12,1e-6)
    s,*_=decompose(data["smooth12"],12,1e-6)
    json_out("null.json",dict(noise=n,smooth=s,theoretical_max_rank=64))

def report():
    b,n,s=read_json("baseline.json"),read_json("null.json"),read_csv("sweep.csv")
    grouped=[[q for q in s if int(q["r"])==r] for r in DEPTHS]
    checks = dict(baseline_accuracy=max(b["relative_l2"],b["relative_contraction_error"])<=1e-8,
                  monotonic_sweep=all(np.all(np.diff([float(x["relative_l2"]) for x in group])<=1e-12) and
                                      np.all(np.diff([int(x["max_rank"]) for x in group])>=0) for group in grouped),
                  smooth_compression=float(grouped[-1][2]["compression"])>=10,
                  null_separation=n["noise"]["max_rank"]>=4*n["smooth"]["max_rank"] and n["noise"]["compression"]<2)
    checks={k:bool(v) for k,v in checks.items()}
    json_out("validation.json",dict(checks=checks,passed=sum(checks.values()),total=len(checks),
                                     baseline=b,null=n,smooth_r14_eps_1e8=grouped[-1][2]))

def render(data):
    import matplotlib.pyplot as plt
    b=np.load(source("baseline-reconstruction.npy"))
    s,n=read_csv("sweep.csv"),read_json("null.json")
    fig,ax=plt.subplots(1,2,figsize=(10,4.4),layout="constrained")
    ax[0].plot(data["x12"],data["smooth12"],color="#206b80")
    ax[0].set(title="Analytic signal",xlabel="x",ylabel="Amplitude")
    ax[1].plot(data["x12"][:512],data["noise"][:512],color="#a65d36",lw=.75)
    ax[1].set(title="Seeded white noise (first 512 samples)",xlabel="x")
    fig.savefig(OUT/"inputs.png",dpi=145);plt.close(fig)

    fig,ax=plt.subplots(1,2,figsize=(10,4.4),layout="constrained")
    ax[0].plot(data["x12"],b-data["smooth12"],color="#206b80")
    ax[0].set(title="QTT minus dense reconstruction",xlabel="x",ylabel="Signed error")
    for r in DEPTHS:
        subset=[q for q in s if int(q["r"])==r]
        ax[1].loglog(EPS,[max(1e-16,float(q["relative_l2"])) for q in subset],"o-",label=f"R={r}")
    ax[1].invert_xaxis()
    ax[1].set(title="Reconstruction error by SVD cutoff",xlabel="Cutoff",ylabel="Relative L₂ error")
    ax[1].legend()
    fig.savefig(OUT/"accuracy.png",dpi=145);plt.close(fig)

    fig,ax=plt.subplots(1,3,figsize=(12,4.2),layout="constrained")
    for a,key,label in ((ax[0],"max_rank","Largest bond"),(ax[1],"compression","Dense values / QTT parameters")):
        a.bar(["Smooth","Noise"],[n[q][key] for q in ("smooth","noise")],color=["#206b80","#a65d36"])
        a.set(title=label)
    matrix=np.array([float(q["compression"]) for q in s]).reshape(3,4)
    im=ax[2].imshow(matrix,cmap="viridis",aspect="auto")
    fig.colorbar(im,ax=ax[2])
    ax[2].set(title="Smooth signal compression",xticks=range(4),xticklabels=[f"{e:.0e}" for e in EPS],
              yticks=range(3),yticklabels=DEPTHS,xlabel="SVD cutoff",ylabel="Grid depth R")
    fig.savefig(OUT/"compression.png",dpi=145);plt.close(fig)

if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    mode=sys.argv[1]
    if mode=="prepare":
        prepare()
    elif mode=="report":
        report()
    else:
        with np.load(source("signals.npz")) as data:
            {"baseline":baseline,"sweep":sweep,"null":control,"render":render}[mode](data)
