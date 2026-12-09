"""Global sensitivity estimators on analytical test functions."""
import csv
import json
import sys
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
from SALib.analyze import fast, morris, sobol
from SALib.sample import fast_sampler, morris as morris_sampler, sobol as sobol_sampler
from scipy.stats import spearmanr

out=Path("outputs");out.mkdir(exist_ok=True)
a=np.array([0.,1.,4.5,9.,99.,99.])
names=("ishigami","g")
problems={n:dict(num_vars=d,names=[f"x{i+1}" for i in range(d)],bounds=[bound]*d)
          for n,d,bound in (("ishigami",3,[-np.pi,np.pi]),("g",6,[0.,1.]))}


def exact():
    pi=np.pi
    v1=.5*(1+.1*pi**4/5)**2
    v2=49/8
    v13=.01*pi**8*(1/18-1/50)
    v=v1+v2+v13
    w=1/(3*(1+a)**2)
    wprod=np.prod(1+w)
    return {"ishigami":{"S1":[v1/v,v2/v,0.],"ST":[(v1+v13)/v,v2/v,v13/v],"S13":v13/v},
            "g":{"S1":(w/(wprod-1)).tolist(),"ST":(w*wprod/(1+w)/(wprod-1)).tolist()}}


def evaluate(n,x):
    if n=="ishigami":
        u,v,w=x.T
        return np.sin(u)+7*np.sin(v)**2+.1*w**4*np.sin(u)
    return np.prod((abs(4*x-2)+a)/(1+a),axis=1)


def save(n,d):
    (out/f"{n}.json").write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")


def read(n):
    return json.loads((out/f"{n}.json").read_text())


def fig(f,n):
    f.savefig(out/f"{n}.png",dpi=145);plt.close(f)


def stage():
    save("spec",dict(problems=problems,exact=exact(),sobol_N=4096,morris_trajectories=200,
         fast_N=2048,seeds=[42,43,44]))
    q=np.linspace(-np.pi,np.pi,160)
    x,z=np.meshgrid(q,q)
    y=evaluate("ishigami",np.c_[x.ravel(),np.zeros(x.size),z.ravel()]).reshape(x.shape)
    f,ax=plt.subplots(figsize=(7,3.7),layout="constrained")
    p=ax.pcolormesh(q,q,y,cmap="RdBu_r",shading="auto")
    ax.set(title="Ishigami slice with x₂ = 0",xlabel="x₁",ylabel="x₃");f.colorbar(p,ax=ax,label="Model response")
    fig(f,"inputs")


def branch(method):
    data={}
    ps=read("spec")["problems"]
    for n,p in ps.items():
        if method=="sobol":
            x=sobol_sampler.sample(p,4096,calc_second_order=True,seed=42)
            r=sobol.analyze(p,evaluate(n,x),calc_second_order=True,seed=42)
            d={key:np.asarray(r[key]).tolist() for key in ("S1","ST","S1_conf","ST_conf")}
            d["interactions"]=[[i,j,float(r["S2"][i,j]),float(r["S2_conf"][i,j])]
                for i in range(p["num_vars"]) for j in range(i+1,p["num_vars"])]
        elif method=="fast":
            x=fast_sampler.sample(p,2048,seed=44)
            r=fast.analyze(p,evaluate(n,x),seed=44)
            d={key:np.asarray(r[key]).tolist() for key in ("S1","ST","S1_conf","ST_conf")}
        else:
            x=morris_sampler.sample(p,200,num_levels=4,seed=43)
            r=morris.analyze(p,x,evaluate(n,x),num_levels=4,seed=43)
            d={key:np.asarray(r[key]).tolist() for key in ("mu","mu_star","sigma","mu_star_conf")}
        d["evaluations"]=len(x)
        data[n]=d
    save(method,data)


def report():
    ref=exact()
    methods={n:read(n) for n in ("sobol","morris","fast")}
    s,m,f=(r["ishigami"] for r in methods.values())
    s2=[q[2] for q in s["interactions"]]
    def err(a,b):
        return float(np.max(abs(np.asarray(a)-b)))
    diffs={method:{key:err(methods[method]["ishigami"][key],np.array(ref["ishigami"][key]))
                 for key in ("S1","ST")} for method in ("sobol","fast")}
    rank={n:float(spearmanr(methods["morris"][n]["mu_star"],ref[n]["ST"]).statistic) for n in names}
    checks=dict(sobol_first=diffs["sobol"]["S1"]<=.025,sobol_total=diffs["sobol"]["ST"]<=.025,
        sobol_interactions=abs(s2[1]-ref["ishigami"]["S13"])<=.035 and max(abs(s2[0]),abs(s2[2]))<=.03,
        sobol_bounds=bool(np.all(np.asarray(s["ST"])>=np.asarray(s["S1"])-.02) and .72<=sum(s["S1"])<=.80),
        fast_first=diffs["fast"]["S1"]<=.03,fast_total=diffs["fast"]["ST"]<=.03,
        morris_ishigami=rank["ishigami"]>=.999999,morris_g=rank["g"]>=.94,
        morris_dispersion=m["sigma"][0]>0 and m["sigma"][2]>0)
    scores=[methods[method]["g"][key] for method,key in (("sobol","ST"),("fast","ST"),("morris","mu_star"))]
    checks["g_top_two"]=all(list(np.argsort(score)[-2:][::-1])==[0,1] for score in scores)
    checks["g_negligible"]=all(max(score[-2:])<=.01 for score in scores[:2])
    save("validation",checks)
    save("results",dict(methods=methods,exact=ref,ishigami_max_error=diffs,morris_rank=rank))
    with (out/"summary.csv").open("w",newline="") as stream:
        w=csv.writer(stream);w.writerow(["method","fixture","parameter","measure","estimate"])
        for method,fixtures in methods.items():
            for n,results in fixtures.items():
                for k in ("S1","ST") if method!="morris" else ("mu_star","sigma"):
                    w.writerows([method,n,i+1,k,x] for i,x in enumerate(results[k]))
    p,axes=plt.subplots(1,2,figsize=(10,3.7),layout="constrained")
    i=np.arange(3)
    for ax,k in zip(axes,("S1","ST")):
        ax.bar(i-.19,s[k],.36,yerr=s[k+"_conf"],label="Sobol")
        ax.bar(i+.19,f[k],.36,yerr=f[k+"_conf"],label="eFAST")
        ax.plot(i,ref["ishigami"][k],"ko",label="Analytic")
        ax.set(title=k,xticks=i,xticklabels=problems["ishigami"]["names"],ylabel="Variance fraction")
    axes[0].legend()
    fig(p,"ishigami")
    g=methods["morris"]["g"]
    p,ax=plt.subplots(figsize=(6,4),layout="constrained")
    ax.scatter(g["mu_star"],g["sigma"])
    for i,(a0,b0) in enumerate(zip(g["mu_star"],g["sigma"])):
        ax.annotate(f"x{i+1}",(a0,b0),xytext=(5,2+8*(i==5)),textcoords="offset points")
    ax.set(xlabel="Mean absolute elementary effect μ*",ylabel="SD of elementary effects σ",title="Morris screening of 6D G-function")
    fig(p,"morris")
    matrix=np.full((3,3),np.nan)
    for i,j,v,u in s["interactions"]:matrix[i,j]=matrix[j,i]=v
    p,ax=plt.subplots(figsize=(5,4),layout="constrained")
    im=ax.imshow(matrix,cmap="RdBu_r",vmin=-.25,vmax=.25)
    ax.set(xticks=range(3),yticks=range(3),xticklabels=problems["ishigami"]["names"],yticklabels=problems["ishigami"]["names"],title="Ishigami Sobol pairwise interactions")
    p.colorbar(im,ax=ax,label="S₂");fig(p,"interactions")


mode=sys.argv[1]
if mode=="stage":stage()
elif mode=="report":report()
else:branch(mode)
