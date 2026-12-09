"""Three evolutionary paradigms on known analytic targets."""
import csv
from importlib.metadata import version
import json
import operator
from pathlib import Path
import random
import sys

import matplotlib.pyplot as plt
import numpy as np
from scipy.spatial.distance import cdist
from deap import algorithms, base, benchmarks, cma, creator, gp, tools

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
TASKS=("sphere","rastrigin","pareto","symbolic")


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def table(name,fields,rows):
    with (OUT/f"{name}.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(fields)
        writer.writerows(rows)


def stage():
    write("manifest",dict(seed=42,deap=version("deap"),continuous_dim=10,continuous_generations=150,
                          continuous_population=100,zdt_dim=30,zdt_population=100,zdt_generations=150,
                          gp_population=300,gp_generations=40,gp_height=17,gp_grid=21))


def setup(weights=(-1.,),type_=list):
    creator.create("Fitness",base.Fitness,weights=weights)
    creator.create("Individual",type_,fitness=creator.Fitness)
    return base.Toolbox()


def continuous(name):
    p=read("manifest")
    n,mu,ngen=(p[k] for k in ("continuous_dim","continuous_population","continuous_generations"))
    objective=getattr(benchmarks,name)
    tb=setup()
    tb.register("evaluate",objective)
    random.seed(p["seed"])
    np.random.seed(p["seed"])
    # Both methods get 150 batches of 100 objective calls; all GA offspring
    # are re-evaluated by design below.
    strategy=cma.Strategy(centroid=[2.]*n,sigma=1.8,lambda_=mu)
    hof=tools.HallOfFame(1)
    cma_trace=[]
    for _ in range(ngen):
        population=strategy.generate(creator.Individual)
        for ind in population:
            ind.fitness.values=objective(ind)
        hof.update(population)
        strategy.update(population)
        cma_trace.append(float(hof[0].fitness.values[0]))
    random.seed(p["seed"])
    tb.register("attr",random.uniform,-5.12,5.12)
    tb.register("individual",tools.initRepeat,creator.Individual,tb.attr,n=n)
    tb.register("population",tools.initRepeat,list,tb.individual)
    tb.register("select",tools.selTournament,tournsize=3)
    tb.register("mate",tools.cxSimulatedBinaryBounded,low=-5.12,up=5.12,eta=15)
    tb.register("mutate",tools.mutPolynomialBounded,low=-5.12,up=5.12,eta=20,indpb=1/n)
    hof=tools.HallOfFame(1)
    pop=tb.population(n=mu)
    ga_trace=[]
    for gen in range(ngen):
        if gen:
            pop=algorithms.varAnd(tb.select(pop,len(pop)),tb,cxpb=.8,mutpb=.3)
        for ind in pop:
            ind.fitness.values=objective(ind)
        hof.update(pop)
        ga_trace.append(float(hof[0].fitness.values[0]))
    table(name,["evaluations","cma_best","ga_best"],((mu*(i+1),a,b) for i,(a,b) in enumerate(zip(cma_trace,ga_trace))))
    write(name,dict(cma_best=cma_trace[-1],ga_best=ga_trace[-1],
                    evaluations=mu*ngen,cma_history=cma_trace,ga_history=ga_trace))


def pareto():
    p=read("manifest")
    random.seed(p["seed"])
    tb=setup(weights=(-1.,-1.))
    n,mu,ngen=(p[key] for key in ("zdt_dim","zdt_population","zdt_generations"))
    tb.register("attr",random.random)
    tb.register("individual",tools.initRepeat,creator.Individual,tb.attr,n=n)
    tb.register("population",tools.initRepeat,list,tb.individual)
    tb.register("mate",tools.cxSimulatedBinaryBounded,low=0.,up=1.,eta=20.)
    tb.register("mutate",tools.mutPolynomialBounded,low=0.,up=1.,eta=20.,indpb=1/n)
    pop=tb.population(n=mu)
    for ind in pop:
        ind.fitness.values=benchmarks.zdt1(ind)
    pop=tools.selNSGA2(pop,mu)
    for _ in range(1,ngen):
        offspring=tools.selTournamentDCD(pop,mu)
        offspring=algorithms.varAnd(offspring,tb,cxpb=.9,mutpb=1.)
        for ind in offspring:
            ind.fitness.values=benchmarks.zdt1(ind)
        pop=tools.selNSGA2(pop+offspring,mu)
    front=tools.sortNondominated(pop,mu,first_front_only=True)[0]
    f=np.array(sorted(i.fitness.values for i in front))
    x=np.linspace(0,1,600)
    reference=np.column_stack([x,1-np.sqrt(x)])
    igd=float(cdist(reference,f).min(axis=1).mean())
    # Integrate the union of dominated rectangles in ascending f1.
    ref=1.1
    edge=ref
    area=0.
    for a,b in f:
        if a<ref and b<edge:
            area+=(ref-a)*(edge-b)
            edge=b
    table("pareto",["f1","f2"],f)
    write("pareto",dict(igd=igd,hv=float(area),count=len(f),minimum_f1=float(min(f[:,0])),
                        maximum_f1=float(max(f[:,0])),
                        analytical_floor=float(np.min(f[:,1]-(1-np.sqrt(f[:,0])))),front=f.tolist()))


def quartic(x):
    return x**4+x**3+x**2+x


def symbolic():
    p=read("manifest")
    random.seed(p["seed"])
    tb=setup(type_=gp.PrimitiveTree)
    x=np.linspace(-1,1,p["gp_grid"])
    y=quartic(x)
    ps=gp.PrimitiveSet("main",1)
    ps.renameArguments(ARG0="x")
    for fn in (operator.add,operator.sub,operator.mul):
        ps.addPrimitive(fn,2)
    for value in (-1.,0.,1.):
        ps.addTerminal(value)
    tb.register("expr",gp.genHalfAndHalf,pset=ps,min_=1,max_=3)
    tb.register("individual",tools.initIterate,creator.Individual,tb.expr)
    tb.register("population",tools.initRepeat,list,tb.individual)
    tb.register("compile",gp.compile,pset=ps)
    def evaluate(tree):
        pred=np.broadcast_to(tb.compile(expr=tree)(x),x.shape)
        return (float(np.mean((pred-y)**2)),)
    tb.register("evaluate",evaluate)
    tb.register("select",tools.selTournament,tournsize=4)
    tb.register("mate",gp.cxOnePoint)
    tb.register("expr_mut",gp.genFull,min_=0,max_=2)
    tb.register("mutate",gp.mutUniform,expr=tb.expr_mut,pset=ps)
    limit=gp.staticLimit(operator.attrgetter("height"),p["gp_height"])
    tb.decorate("mate",limit)
    tb.decorate("mutate",limit)
    hof=tools.HallOfFame(1)
    algorithms.eaSimple(tb.population(n=p["gp_population"]),tb,cxpb=.65,mutpb=.25,
                        ngen=p["gp_generations"],halloffame=hof,verbose=False)
    best=hof[0]
    pred=np.broadcast_to(tb.compile(expr=best)(x),x.shape)
    table("symbolic",["x","target","prediction","residual"],zip(x,y,pred,pred-y))
    write("symbolic",dict(expression=str(best),height=best.height,nodes=len(best),
                          rmse=float(np.sqrt(np.mean((pred-y)**2))),x=x.tolist(),target=y.tolist(),prediction=pred.tolist()))


def report():
    r={name:read(name) for name in TASKS}
    a,b,c=(r[name] for name in ("sphere","pareto","symbolic"))
    checks=dict(cma_sphere=a["cma_best"]<=1e-6,cma_vs_ga=a["cma_best"]<a["ga_best"],
                pareto_igd=b["igd"]<=.03,pareto_span=b["minimum_f1"]<=.05 and b["maximum_f1"]>=.90,
                pareto_floor=b["analytical_floor"]>=-1e-12,symbolic_rmse=c["rmse"]<=.05,
                symbolic_height=c["height"]<=17)
    write("results",r)
    write("validation",checks)
    table("metrics",["check","passed"],checks.items())


def render():
    r=read("results")
    fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
    for ax,name in zip(axes,("sphere","rastrigin")):
        for k,label in (("cma_history","CMA-ES"),("ga_history","GA")):
            v=r[name][k]
            ax.semilogy(np.arange(1,len(v)+1)*r[name]["evaluations"]/len(v),
                        np.maximum(v,1e-40),label=label)
        ax.set(title=name.capitalize(),xlabel="Objective evaluations",ylabel="Best-so-far objective")
        ax.legend()
    fig.savefig(OUT/"convergence.png",dpi=150)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,4),layout="constrained")
    x=np.linspace(0,1,600)
    ax.plot(x,1-np.sqrt(x),label="Analytical ZDT1")
    ax.scatter(*np.array(r["pareto"]["front"]).T,s=10,label=f"NSGA-II · IGD {r['pareto']['igd']:.3f}")
    ax.set(xlabel="Objective 1",ylabel="Objective 2")
    ax.legend()
    fig.savefig(OUT/"pareto.png",dpi=150)
    plt.close(fig)
    z=r["symbolic"]
    x,y,q=(np.array(z[key]) for key in ("x","target","prediction"))
    fig,axes=plt.subplots(2,1,figsize=(6,5),layout="constrained",sharex=True)
    axes[0].plot(x,y,label="Quartic target")
    axes[0].scatter(x,q,s=12,label="Evolved expression")
    axes[0].legend()
    axes[1].plot(x,q-y,"o-",ms=3)
    axes[1].set(xlabel="x",ylabel="Residual")
    fig.savefig(OUT/"symbolic.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    key=sys.argv[1]
    if key in ("sphere","rastrigin"):
        continuous(key)
    else:
        {f.__name__:f for f in (stage,pareto,symbolic,report,render)}[key]()
