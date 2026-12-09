"""Finite-window Ciw simulations against analytical queueing models."""
import csv
import json
from math import factorial
from pathlib import Path
import sys

import ciw
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import t

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
WARM,END,REPS=200,2200,20
RHO=(.5,.7,.85)
ERLANG=[f"erlang{c}r{round(p*100)}" for c in (1,3) for p in RHO]
TASKS=ERLANG+["jackson","blocking","priority"]


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def avg(values):
    return float(np.mean(values))


def stage():
    write("manifest",dict(warmup=WARM,end=END,replications=REPS,seeds=list(range(1000,1000+REPS)),
                          drain_guard=500))
    refs={}
    for key in ERLANG:
        c,p=parse(key)
        a=c*p
        tail=a**c/(factorial(c)*(1-p))
        delay=tail/(sum(a**k/factorial(k) for k in range(c))+tail)
        refs[key]=dict(wait=delay/(c-a),util=p,arrival=a)
    gamma=np.array([.35,.20,.10])
    routes=np.array([[0,.35,.15],[.12,0,.30],[.10,.05,0]])
    mu=np.array([1.,.9,.8])
    rate=np.linalg.solve((np.eye(3)-routes).T,gamma)
    refs["jackson"]=dict(gamma=gamma.tolist(),routes=routes.tolist(),service=mu.tolist(),
                         throughput=rate.tolist(),wait=(rate/(mu*(mu-rate))).tolist())
    refs["blocking"]={str(p):(1-p)*p**5/(1-p**6) for p in (.5,.65,.8,.9)}
    refs["priority"]=dict(high=.8/(1-.4),low=.8/((1-.4)*(1-.8)),weighted=.8/(1-.8))
    write("references",refs)


def parse(key):
    c,p=key.removeprefix("erlang").split("r")
    return int(c),int(p)/100


def distribution(rate):
    return ciw.dists.Exponential(rate)


def run(network,seed):
    ciw.seed(seed)
    q=ciw.Simulation(network)
    q.simulate_until_max_time(END+500)
    return q.get_all_records()


def observed(r):
    return WARM<=r.arrival_date<END


def overlap(start,end):
    return max(0.,min(end,END)-max(start,WARM))


def erlang(key):
    c,p=parse(key)
    ref=read("references")[key]
    net=ciw.create_network(arrival_distributions=[distribution(c*p)],service_distributions=[distribution(1)],
                           number_of_servers=[c])
    trials=[]
    for i in range(REPS):
        records=run(net,1000+i)
        cohort=[r for r in records if observed(r)]
        service=avg([r.exit_date-r.arrival_date for r in cohort])
        occupancy=sum(overlap(r.arrival_date,r.exit_date) for r in records)/(END-WARM)
        util=sum(overlap(r.service_start_date,r.service_end_date) for r in records)/((END-WARM)*c)
        rate=len(cohort)/(END-WARM)
        trials.append(dict(wait=avg([r.waiting_time for r in cohort]),system_time=service,
                           occupancy=occupancy,util=util,arrival=rate))
    stats={k:avg([r[k] for r in trials]) for k in trials[0]}
    error=t.ppf(.975,REPS-1)*np.std([r["wait"] for r in trials],ddof=1)/np.sqrt(REPS)
    write(key,dict(ref=ref,stats=stats,wait_ci=float(error),trials=trials,
                   little=abs(stats["occupancy"]-stats["arrival"]*stats["system_time"])/stats["occupancy"]))


def jackson():
    ref=read("references")["jackson"]
    net=ciw.create_network(arrival_distributions=[distribution(p) for p in ref["gamma"]],
                           service_distributions=[distribution(p) for p in ref["service"]],
                           number_of_servers=[1]*3,routing=ref["routes"])
    trial=[]
    for rep in range(REPS):
        records=[r for r in run(net,1000+rep) if observed(r)]
        nodes=[[r for r in records if r.node==i] for i in (1,2,3)]
        trial.append([[len(rows)/(END-WARM),avg([r.waiting_time for r in rows])] for rows in nodes])
    rate,wait=np.mean(trial,axis=0).T
    write("jackson",dict(ref=ref,throughput=rate.tolist(),wait=wait.tolist(),trials=trial))


def blocking():
    out={}
    for p,ref in read("references")["blocking"].items():
        net=ciw.create_network(arrival_distributions=[distribution(float(p))],
                               service_distributions=[distribution(1)],number_of_servers=[1],queue_capacities=[4])
        counts=[]
        for rep in range(REPS):
            records=[r for r in run(net,1000+rep) if observed(r)]
            counts.append([sum(r.record_type=="rejection" for r in records),len(records)])
        reject,total=np.sum(counts,axis=0)
        out[p]=dict(ref=ref,observed=float(reject/total),trials=counts)
    write("blocking",out)


def priority():
    ref=read("references")["priority"]
    net=ciw.create_network(arrival_distributions={"high":[distribution(.4)],"low":[distribution(.4)]},
                           service_distributions={k:[distribution(1)] for k in ("high","low")},
                           number_of_servers=[1],priority_classes={"high":0,"low":1})
    trials=[]
    wait={"high":[],"low":[]}
    for rep in range(REPS):
        records=[r for r in run(net,1000+rep) if observed(r)]
        row={}
        for k in wait:
            vals=[r.waiting_time for r in records if r.customer_class==k]
            wait[k].extend(vals)
            row[k]=avg(vals)
        trials.append(row)
    write("priority",dict(ref=ref,means={k:avg(v) for k,v in wait.items()},
                          weighted=avg(wait["high"]+wait["low"]),trials=trials,
                          quantiles={k:np.quantile(v,np.linspace(0,.99,100)).tolist() for k,v in wait.items()}))


def report():
    runs={k:read(k) for k in TASKS}
    e=[runs[k] for k in ERLANG]
    j,b,p=(runs[k] for k in ("jackson","blocking","priority"))
    def max_rel(a,b):
        return float(np.max(np.abs((np.array(a)-b)/np.asarray(b))))
    scores=dict(erlang_wait=max(abs(r["stats"]["wait"]/r["ref"]["wait"]-1) for r in e),
                erlang_util=max(abs(r["stats"]["util"]/r["ref"]["util"]-1) for r in e),
                little=max(r["little"] for r in e),jackson_throughput=max_rel(j["throughput"],j["ref"]["throughput"]),
                jackson_wait=max_rel(j["wait"],j["ref"]["wait"]),blocking=abs(b["0.8"]["observed"]-b["0.8"]["ref"]),
                priority_ratio=p["means"]["high"]/p["means"]["low"],
                priority_work=abs(p["weighted"]/p["ref"]["weighted"]-1))
    limits=dict(erlang_wait=.05,erlang_util=.05,little=.03,jackson_throughput=.04,jackson_wait=.06,
                blocking=.015,priority_ratio=.5,priority_work=.06)
    write("validation",{k:v<=limits[k] for k,v in scores.items()})
    write("results",dict(scores=scores,erlang={k:{a:b for a,b in runs[k].items() if a!="trials"} for k in ERLANG},
                         jackson={k:v for k,v in j.items() if k!="trials"},blocking=b,
                         priority={k:v for k,v in p.items() if k not in ("trials","quantiles")}))
    with (OUT/"metrics.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["check","error_or_ratio","limit"])
        w.writerows((k,v,limits[k]) for k,v in scores.items())


def render():
    r=read("results")
    fig,axes=plt.subplots(1,2,figsize=(9,3.8),layout="constrained")
    for c,ax in zip((1,3),axes):
        rows=[r["erlang"][k] for k in ERLANG if parse(k)[0]==c]
        ax.plot(RHO,[v["ref"]["wait"] for v in rows],label="Erlang-C")
        ax.errorbar(RHO,[v["stats"]["wait"] for v in rows],yerr=[v["wait_ci"] for v in rows],
                    fmt="o",capsize=4,label="Ciw and 95% CI")
        ax.set(title=f"M/M/{c}",xlabel="Utilization",ylabel="Mean queue wait")
        ax.legend()
    fig.savefig(OUT/"erlang.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(8,3.5),layout="constrained")
    for ax,key in zip(axes,("throughput","wait")):
        j=r["jackson"]
        x=np.arange(1,4)
        ax.bar(x-.17,j["ref"][key],.34,label="Jackson")
        ax.bar(x+.17,j[key],.34,label="Ciw")
        ax.set(xticks=x,xlabel="Node",ylabel=key.capitalize())
        ax.legend()
    fig.savefig(OUT/"jackson.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(9,3.5),layout="constrained")
    b=r["blocking"]
    for key,fmt in (("ref","-"),("observed","o")):
        axes[0].plot([float(k) for k in b],[v[key] for v in b.values()],fmt,label=key)
    axes[0].set(xlabel="Offered load",ylabel="Blocking probability")
    axes[0].legend()
    for k,v in read("priority")["quantiles"].items():
        axes[1].plot(v,np.linspace(0,.99,100),label=k)
    axes[1].set(xlabel="Queue wait",ylabel="Cumulative probability")
    axes[1].legend()
    fig.savefig(OUT/"blocking-priority.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    key=sys.argv[1]
    if key in ERLANG:
        erlang(key)
    else:
        {f.__name__:f for f in (stage,jackson,blocking,priority,report,render)}[key]()
