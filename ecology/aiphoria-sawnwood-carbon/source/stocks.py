"""Staging and carbon accounting for the bundled aiphoria scenario."""
from importlib.resources import files
from pathlib import Path
import json
import shutil
import sys
import tempfile

import numpy as np
import pandas as pd
from openpyxl import load_workbook

OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
POOLS = ("Construction:FI", "Furniture:FI")
SHARES = (45, 60, 75)
MULTIPLIERS = (0.5, 1.0, 2.0)

def scenario_path(multiplier, share):
    return OUT / f"wood-{multiplier:g}-{share}.xlsx"

def stage():
    with files("aiphoria").joinpath("data/example_scenario.xlsx").open("rb") as src:
        with (OUT / "original.xlsx").open("wb") as dest:
            shutil.copyfileobj(src, dest)
    for multiplier in MULTIPLIERS:
        for share in SHARES:
            w = load_workbook(OUT / "original.xlsx", data_only=True)
            if multiplier != 1 or share != 60:
                for row in w["Processes"].iter_rows(min_row=4):
                    if row[3].value == POOLS[0]:
                        row[5].value = round(row[5].value * multiplier)
                for row in w["Flows"].iter_rows(min_row=4):
                    if row[1].value == "Sawnwood:FI" and row[2].value in POOLS:
                        row[3].value = share if row[2].value == POOLS[0] else 100 - share
            w.save(scenario_path(multiplier, share))
    w = load_workbook(OUT / "original.xlsx", data_only=True)
    for row in w["Flows"].iter_rows(min_row=4):
        if isinstance(row[3].value, (float, int)) and row[4].value != "%":
            row[3].value = 0
    w.save(OUT / "zero.xlsx")

def solve(path):
    from aiphoria.core.builder import build_results, init_builder
    from aiphoria.core.parameters import ParameterName
    with tempfile.TemporaryDirectory() as tmp:
        init_builder(path_to_cache=tmp, use_cache=False, use_timing=False, clear_cache=False)
        params, scenarios, _ = build_results(str(path.resolve()), tmp)
        baseline = scenarios[0]
    years = baseline.scenario_data.years
    tables = []
    for pool in POOLS:
        carbon = baseline.flow_solver.get_indicator_dynamic_stocks()[pool]["Carbon"]
        cohort = carbon.compute_s_c_inflow_driven()
        carbon.compute_o_c_from_s_c()
        stock = carbon.compute_stock_total()
        outflow = carbon.compute_outflow_total()
        delta = carbon.compute_stock_change()
        residual = carbon.i - outflow - delta
        tables.append(pd.DataFrame(dict(year=years, pool=pool, inflow_mt_c=carbon.i,
            outflow_mt_c=outflow, stock_mt_c=stock, change_mt_c=delta,
            removal_mt_co2=(carbon.i - outflow) * abs(float(params[ParameterName.ConversionFactorCToCO2])),
            residual_mt_c=residual, relative_residual=residual / np.maximum(np.abs(carbon.i), 1))))
        if path.name == "original.xlsx":
            pd.DataFrame(cohort, index=years, columns=years).rename_axis("stock_year").to_csv(
                OUT / f"{pool.split(':')[0].lower()}-cohorts.csv")
    return pd.concat(tables, ignore_index=True)

def baseline():
    solve(OUT / "original.xlsx").to_csv(OUT / "baseline.csv", index=False)

def sweep():
    tables = [solve(scenario_path(m,s)).assign(lifetime_multiplier=m, construction_share=s)
              for m in MULTIPLIERS for s in SHARES]
    pd.concat(tables, ignore_index=True).to_csv(OUT / "sweep.csv", index=False)

def null():
    solve(OUT / "zero.xlsx").to_csv(OUT / "zero.csv", index=False)

def report():
    b,s,z = (pd.read_csv(OUT / f"{name}.csv") for name in ("baseline", "sweep","zero"))
    last = s[s.year.eq(s.year.max())].groupby(["construction_share","lifetime_multiplier"]).stock_mt_c.sum()
    max_resid = float(max(b.relative_residual.abs().max(),s.relative_residual.abs().max()))
    null_max = float(z[["stock_mt_c","removal_mt_co2"]].abs().to_numpy().max())
    checks = dict(conservation=max_resid <= 1e-9, zero_input=null_max == 0,
                  construction_lifetime_monotonic=bool(last.groupby(level=0).apply(
                      lambda x: (np.diff(x.to_numpy()) > 0).all()).all()))
    result = dict(checks=checks, maximum_relative_residual=max_resid,
                  zero_max_absolute=null_max, final_year=int(s.year.max()),
                  final_stock_mt_c={f"{share}% / {m:g}x":float(v) for (share,m),v in last.items()})
    (OUT / "validation.json").write_text(json.dumps(result,indent=2)+"\n")

def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    b,s = (pd.read_csv(OUT / f"{name}.csv") for name in ("baseline","sweep"))
    fig,axes=plt.subplots(2,1,sharex=True,figsize=(8,6),layout="constrained")
    for pool,t in b.groupby("pool"):
        axes[0].plot(t.year,t.stock_mt_c,label=pool.split(":")[0])
        axes[1].plot(t.year,t.removal_mt_co2)
    axes[0].legend()
    axes[0].set(title="Bundled sawnwood scenario | baseline", ylabel="Stock (Mt C)")
    axes[1].axhline(0,color=".5",linewidth=.7)
    axes[1].set(ylabel="Net removal (Mt CO₂/year)",xlabel="Year")
    fig.savefig(OUT/"stocks.png",dpi=150)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4),layout="constrained")
    for m,t in s[s.construction_share.eq(60)].groupby("lifetime_multiplier"):
        trace=t.groupby("year").stock_mt_c.sum()
        ax.plot(trace.index,trace,label=f"{m:g}× construction lifetime")
    ax.set(xlabel="Year",ylabel="Combined stock (Mt C)",title="Lifetime sensitivity at the baseline end-use share")
    ax.legend()
    fig.savefig(OUT/"sensitivity.png",dpi=150)
    plt.close(fig)
    final=s[s.year.eq(s.year.max())].pivot_table(index="construction_share",columns="lifetime_multiplier",values="stock_mt_c",aggfunc="sum")
    fig,ax=plt.subplots(figsize=(6,4),layout="constrained")
    im=ax.imshow(final,cmap="YlGn",aspect="auto")
    for i,j in np.ndindex(final.shape):
        ax.text(j,i,f"{final.iloc[i,j]:.1f}",ha="center",va="center",
                color="white" if im.norm(final.iloc[i,j]) > .64 else "black")
    ax.set(title=f"Combined in-use carbon in {s.year.max()}",xlabel="Construction lifetime multiplier",
           ylabel="Construction allocation (%)",xticks=range(len(final.columns)),
           xticklabels=final.columns,yticks=range(len(final)),yticklabels=final.index)
    fig.colorbar(im,ax=ax,label="Mt C")
    fig.savefig(OUT/"allocation.png",dpi=150)

if __name__ == "__main__":
    globals()[sys.argv[1]]()
