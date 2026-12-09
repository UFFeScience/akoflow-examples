"""Queueing benchmarks with paired event streams and independent replications."""
import csv
from math import factorial
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import simpy

out=Path("outputs");out.mkdir(exist_ok=True)
loads=(.50,.75,.90)
warm,end=2000.,10000.
replicas=20


def save(n,d):
    (out/f"{n}.json").write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")


def read(n):
    return json.loads((out/f"{n}.json").read_text())


def fig(f,n):
    f.savefig(out/f"{n}.png",dpi=145)
    plt.close(f)


def erlang(c,rho):
    a=c*rho
    tail=a**c/(factorial(c)*(1-rho))
    prob=tail/(tail+sum(a**k/factorial(k) for k in range(c)))
    return prob/(c-a)


def stage():
    save("scenarios",dict(seed=2026,warmup=warm,end=end,replications=replicas,loads=loads,
        erlang_wq=[erlang(3,rho) for rho in loads],lambda_tandem=.65,mu_tandem=[1,.65/.75],
        priority_share=.25,priority_load=.80))


def stream(seed,arrival,service):
    ar,sr,cr=[np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(3)]
    batches=[];clock=0.
    while clock<end:
        batch=clock+np.cumsum(ar.exponential(1/arrival,size=4096))
        batches.append(batch[batch<end]);clock=batch[-1]
    times=np.concatenate(batches)
    lengths=sr.exponential(1/np.asarray(service),size=(len(times),len(service)))
    urgent=cr.random(len(times))<.25
    return times,lengths,urgent


def simulate(stream,capacity,priority=False):
    times,durations,urgent=stream
    env=simpy.Environment()
    stations=[simpy.PriorityResource(env,capacity=c) if priority else simpy.Resource(env,capacity=c) for c in capacity]
    wait=np.zeros(len(times)); completions=np.empty(len(times))
    queue_area=0.
    def customer(i):
        nonlocal queue_area
        for j,res in enumerate(stations):
            join=env.now
            req=res.request(priority=0 if urgent[i] else 1) if priority else res.request()
            with req:
                yield req
                wait[i]+=env.now-join
                queue_area+=max(0.,min(end,env.now)-max(warm,join))
                yield env.timeout(durations[i,j])
        completions[i]=env.now
    def arrivals():
        for i,t in enumerate(times):
            yield env.timeout(t-env.now)
            env.process(customer(i))
    env.process(arrivals());env.run()
    cohort=times>=warm
    # This occupancy integrates each customer's contribution over the window,
    # including earlier arrivals still present after warm-up.
    occupancy=np.maximum(0,np.minimum(end,completions)-np.maximum(warm,times)).sum()/(end-warm)
    return dict(wq=float(np.mean(wait[cohort])),lq=float(queue_area/(end-warm)),
        occupancy=float(occupancy),cohort_rate=float(np.count_nonzero(cohort)/(end-warm)),
        sojourn=float(np.mean((completions-times)[cohort])),
        urgent_wait=float(np.mean(wait[cohort&urgent])),standard_wait=float(np.mean(wait[cohort&~urgent])))


def mean(rows,key):
    return float(np.mean([x[key] for x in rows]))


def halfwidth(rows,key):
    return float(2.093*np.std([x[key] for x in rows],ddof=1)/np.sqrt(len(rows)))


def mmc(index,spec):
    rho=spec["loads"][index]; exact=spec["erlang_wq"][index]
    rows=[simulate(stream(spec["seed"]+100*index+i,3*rho,[1.]),[3]) for i in range(replicas)]
    wq=mean(rows,"wq")
    save(f"mmc-{index}",dict(rho=rho,exact_wq=exact,exact_lq=3*rho*exact,mean_wq=wq,
        mean_lq=mean(rows,"lq"),wait_ci95_half=halfwidth(rows,"wq"),relative_error=abs(wq/exact-1),replicates=rows))


def tandem(spec):
    arrival=spec["lambda_tandem"]; services=spec["mu_tandem"]
    rows=[simulate(stream(spec["seed"]+300+i,arrival,services),[1,1]) for i in range(replicas)]
    exact=sum(1/(mu-arrival) for mu in services)
    measured=mean(rows,"sojourn");occupancy=mean(rows,"occupancy")
    lam=mean(rows,"cohort_rate")
    save("tandem",dict(exact_sojourn=exact,sim_sojourn=measured,mean_occupancy=occupancy,mean_cohort_rate=lam,
       relative_error=abs(measured/exact-1),little_residual=abs(occupancy-lam*measured)/occupancy,
       sojourn_ci95_half=halfwidth(rows,"sojourn"),replicates=rows))


def priority(spec):
    paired=[]
    for i in range(replicas):
        st=stream(spec["seed"]+400+i,1.6,[1.])
        paired.append([simulate(st,[2]),simulate(st,[2],priority=True)])
    fifo,prio=zip(*paired)
    ratio=mean(prio,"urgent_wait")/mean(fifo,"urgent_wait")
    overall=abs(mean(prio,"wq")/mean(fifo,"wq")-1)
    save("priority",dict(fifo_urgent=mean(fifo,"urgent_wait"),priority_urgent=mean(prio,"urgent_wait"),
       fifo_standard=mean(fifo,"standard_wait"),priority_standard=mean(prio,"standard_wait"),
       fifo_global=mean(fifo,"wq"),priority_global=mean(prio,"wq"),urgent_ratio=ratio,overall_change=overall,replicates=paired))


def report():
    m=[read(f"mmc-{i}") for i in range(3)]; t=read("tandem");p=read("priority")
    save("results",dict(mmc=m,tandem=t,priority=p))
    save("validation",dict(erlang=all(x["relative_error"]<=.05 for x in m),
        erlang_monotonic=all(x["mean_wq"]<y["mean_wq"] for x,y in zip(m,m[1:])),
        tandem=t["relative_error"]<=.05,little=t["little_residual"]<=.02,
        priority_improvement=p["urgent_ratio"]<.5,overall_wait=p["overall_change"]<=.05))
    with (out/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["utilization","erlang_wq","simulated_wq","wait_ci95_half","erlang_lq","simulated_lq"])
        for x in m:w.writerow([x[k] for k in ("rho","exact_wq","mean_wq","wait_ci95_half","exact_lq","mean_lq")])
    f,axes=plt.subplots(1,3,figsize=(12,3.8),layout="constrained")
    x=[r["rho"] for r in m]
    axes[0].plot(x,[r["exact_wq"] for r in m],"--",label="Erlang-C")
    axes[0].errorbar(x,[r["mean_wq"] for r in m],yerr=[r["wait_ci95_half"] for r in m],fmt="o",label="SimPy")
    axes[0].set(title="M/M/3 waiting time",xlabel="Utilization",ylabel="Mean queue wait");axes[0].legend()
    axes[1].bar([0,1],[t["exact_sojourn"],t["sim_sojourn"]],yerr=[0,t["sojourn_ci95_half"]])
    axes[1].set(title="Two-station tandem",xticks=[0,1],xticklabels=["Analytic","SimPy"],ylabel="Mean sojourn time")
    keys=["urgent","standard","global"]; x=np.arange(3)
    axes[2].bar(x-.18,[p[f"fifo_{k}"] for k in keys],.36,label="FIFO")
    axes[2].bar(x+.18,[p[f"priority_{k}"] for k in keys],.36,label="Priority")
    axes[2].set(title="Paired scheduling policies",xticks=x,xticklabels=keys,ylabel=axes[0].get_ylabel());axes[2].legend()
    fig(f,"queues")


mode=sys.argv[1]
if mode=="stage":stage()
elif mode=="report":report()
else:
    spec=read("scenarios")
    if mode=="mmc":mmc(int(sys.argv[2]),spec)
    elif mode=="tandem":tandem(spec)
    elif mode=="priority":priority(spec)
    else:raise ValueError(mode)
