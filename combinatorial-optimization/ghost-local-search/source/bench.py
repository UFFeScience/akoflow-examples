"""Measured GHOST runs and independent combinatorial witnesses."""
import csv
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys

import matplotlib.pyplot as plt
import numpy as np

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
SEEDS = [101, 202, 303, 404, 505]
BUDGETS = [50, 200, 500]
SIZES = [12, 20, 32]


def dump(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def load(name):
    return json.loads((OUT / name).read_text())


def exact_knapsack(items, capacity):
    best = [0] * (capacity + 1)
    for weight, profit in items:
        for k in range(capacity, weight - 1, -1):
            best[k] = max(best[k], best[k-weight] + profit)
    return best[capacity]


def stage():
    rng = random.Random(11351)
    items = [(rng.randrange(3, 22), rng.randrange(8, 54)) for _ in range(20)]
    capacity = sum(w for w, _ in items) * 2 // 5
    dump("instances.json", {"queens_N": [12, 16, 20, 32], "items": items, "capacity": capacity,
                            "dp_optimum": exact_knapsack(items, capacity), "seeds": SEEDS,
                            "budgets_ms": BUDGETS, "pigeons": 5, "holes": 4,
                            "upstream": "fecc77a1e7496103b5f5cbd024bcba4e3f1994c1"})
    fig, ax = plt.subplots(figsize=(7, 4), layout="constrained")
    w, v = np.array(items).T
    ax.scatter(w, v, s=50, color="#006979")
    for i, (x, y) in enumerate(items, 1):
        ax.annotate(str(i), (x,y), xytext=(5,4), textcoords="offset points", fontsize=7)
    ax.set(xlabel="Weight", ylabel="Profit", title=f"Input: 20 binary choices, capacity {capacity}")
    ax.grid(alpha=.2)
    fig.savefig(OUT / "items.png", dpi=130)


def solve(mode, n, budget, seed, data):
    args = ["/app/ghost-benchmark", mode, str(n), str(budget), str(seed)]
    stdin = ""
    if mode == "knapsack":
        stdin = str(data["capacity"]) + "\n" + "\n".join(f"{w} {p}" for w,p in data["items"]) + "\n"
    result = subprocess.run(args, input=stdin, text=True, capture_output=True, timeout=15, check=True)
    raw = [line[8:] for line in result.stdout.splitlines() if line.startswith("@result ")]
    if len(raw) != 1:
        raise RuntimeError(f"Missing unique result for {args!r}: {result.stdout} {result.stderr}")
    return {"mode": mode, "n": n, "budget_ms": budget, "seed": seed, **json.loads(raw[0])}


def queen_errors(seq, n):
    if len(seq) != n or not all(0 <= col < n for col in seq):
        return None
    return sum(seq[i] == seq[j] or abs(seq[i]-seq[j]) == j-i
               for i in range(n) for j in range(i+1,n))


def queens(n, budget, seed, data):
    r = solve("queens", n, budget, seed, data)
    r["verified_error"] = queen_errors(r["assignment"], n)
    r["verified_feasible"] = r["verified_error"] == 0
    return r


def baseline():
    data = load("instances.json")
    q = queens(16, 200, SEEDS[0], data)
    k = solve("knapsack", 20, 200, SEEDS[0], data)
    a = k["assignment"]
    k["verified_binary"] = len(a) == len(data["items"]) and set(a) <= {0,1}
    k["weight"] = sum(x*w for x,(w,_) in zip(a,data["items"])) if k["verified_binary"] else None
    k["profit"] = sum(x*v for x,(_,v) in zip(a,data["items"])) if k["verified_binary"] else None
    k["exact_optimum"] = exact_knapsack(data["items"], data["capacity"])
    k["capacity"] = data["capacity"]
    k["fraction_of_optimum"] = k["profit"] / k["exact_optimum"] if k["profit"] is not None else None
    dump("baseline.json", {"queens": q, "knapsack": k})


def sweep():
    data = load("instances.json")
    rows = [queens(n, t, s, data) for n,t,s in itertools.product(SIZES, BUDGETS, SEEDS)]
    dump("sweep-solutions.json", rows)
    with (OUT / "sweep.csv").open("w", newline="") as f:
        fields = [k for k in rows[0] if k != "assignment"]
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def null():
    data = load("instances.json")
    n, holes = data["pigeons"], data["holes"]
    def conflicts(a):
        if len(a) != n or not all(0 <= h < holes for h in a):
            return None
        return sum(x == y for x,y in itertools.combinations(a,2))
    exact_min = min(conflicts(a) for a in itertools.product(range(holes),repeat=n))
    rows = []
    for s in SEEDS:
        r = solve("null", n, 50, s, data)
        r["verified_error"] = conflicts(r["assignment"])
        rows.append(r)
    dump("null.json", {"minimum_possible_violations": exact_min, "runs": rows,
                       "exhaustive_assignments": holes**n})


def report():
    b = load("baseline.json")
    rows = load("sweep-solutions.json")
    control = load("null.json")
    k = b["knapsack"]
    cells = {(n,t): [r for r in rows if r["n"]==n and r["budget_ms"]==t]
             for n,t in itertools.product(SIZES,BUDGETS)}
    counts = {f"{n}/{t}":sum(r["verified_feasible"] for r in subset) for (n,t),subset in cells.items()}
    checks = {
        "queens_baseline_verified": b["queens"]["reported_feasible"] and b["queens"]["verified_feasible"],
        "knapsack_feasible_within_five_percent": (k["reported_feasible"] and k["verified_binary"] and
            k["weight"]<=k["capacity"] and .95<=k["fraction_of_optimum"]<=1),
        "all_45_sweep_records": len(rows)==45 and all(len(x)==5 for x in cells.values()) and
            all(r["verified_error"] is not None and r["verified_feasible"]==r["reported_feasible"] for r in rows),
        "four_of_five_at_500ms": all(counts[f"{n}/500"]>=4 for n in SIZES[:2]),
        "null_invariant": control["minimum_possible_violations"]==1 and
            all(not r["reported_feasible"] and r["solver_cost"]>=1 and
                r["verified_error"] is not None and r["verified_error"]>=1 for r in control["runs"]),
    }
    dump("validation.json", {"checks":checks, "baseline":b, "sweep_feasible_counts":counts, "null":control})


def render():
    b = load("baseline.json")
    q, k = b["queens"], b["knapsack"]
    n = q["n"]
    fig, ax = plt.subplots(figsize=(5,5),layout="constrained")
    ax.imshow(np.indices((n,n)).sum(axis=0)%2,cmap="Pastel1",vmin=0,vmax=4)
    if queen_errors(q["assignment"], n) is not None:
        ax.scatter(q["assignment"], np.arange(n), marker="*", s=115, color="#20314a")
    ax.set(xlabel="Column",ylabel="Row",title=f"16 queens • independent conflicts: {q['verified_error']}")
    fig.savefig(OUT/"queens.png",dpi=140)
    rows = load("sweep-solutions.json")
    success = np.zeros((3,3))
    time = np.zeros((3,3))
    for i,j in itertools.product(range(3),repeat=2):
        subset = [r for r in rows if r["n"]==SIZES[i] and r["budget_ms"]==BUDGETS[j]]
        success[i,j] = np.mean([r["verified_feasible"] for r in subset])
        time[i,j] = np.median([r["wall_ms"] for r in subset])
    fig, axs = plt.subplots(1,2,figsize=(8,3.8),layout="constrained")
    for ax, matrix, label, fmt in zip(axs,[success,time],["Verified fraction","Solver wall time (ms)"],[".0%",".2f"]):
        ax.imshow(matrix,cmap="Blues",alpha=.5)
        for i,j in itertools.product(range(3),repeat=2):
            ax.text(j,i,format(matrix[i,j],fmt),ha="center",va="center")
        ax.set(xticks=range(3),xticklabels=BUDGETS,yticks=range(3),yticklabels=SIZES,
               xlabel="Budget (ms)",ylabel="Board size",title=label)
    fig.savefig(OUT/"sweep.png",dpi=140)
    fig, ax = plt.subplots(figsize=(6,3.5),layout="constrained")
    ax.barh(["Exact dynamic program","GHOST witness"],[k["exact_optimum"],k["profit"] or 0],color=["#436780","#278475"])
    ax.set(xlabel="Total profit",title=f"Knapsack • weight {k['weight']} of {k['capacity']}")
    fig.savefig(OUT/"knapsack.png",dpi=140)


if __name__ == "__main__":
    {"stage":stage,"baseline":baseline,"sweep":sweep,"null":null,"report":report,"render":render}[sys.argv[1]]()
