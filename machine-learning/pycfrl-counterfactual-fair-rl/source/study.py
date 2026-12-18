"""Counterfactually fair offline RL benchmark with PyCFRL 0.3.2 (Zhang et al., JOSS 2026,
doi:10.21105/joss.09689, MIT). ALL DATA ARE SYNTHETIC: trajectories come from
pycfrl.environment.SyntheticEnvironment (default transition/reward rules, z_coef=1)."""
import json, os, random, resource, sys, tarfile, time, warnings
from pathlib import Path
import numpy as np

warnings.filterwarnings("ignore")
import torch  # noqa: E402
torch.set_num_threads(1); torch.use_deterministic_algorithms(True)
from pycfrl.environment import SyntheticEnvironment, sample_trajectory  # noqa: E402
from pycfrl.preprocessor import Preprocessor, SequentialPreprocessor  # noqa: E402
from pycfrl.agents import Agent, FQI  # noqa: E402
from pycfrl.evaluation import evaluate_reward_through_simulation, evaluate_fairness_through_simulation  # noqa: E402

OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
SEED = 42; N, T, SD, NA, ZC = 300, 10, 1, 2, 1.0
MAX_ITER = int(os.environ.get("CF_MAX_ITER", "50")); EPOCHS = int(os.environ.get("CF_EPOCHS", "500"))
EVAL = dict(N_reward=100, T_reward=500, N_fair=100, T_fair=10, gamma=0.9, z_eval_levels=[[0], [1]])
BR = ["seq-nn", "seq-nn-cv5", "concat-unaware", "random-null"]
LABEL = {"seq-nn": "Sequential preprocessor (nn, 1 fold) + FQI", "seq-nn-cv5": "Sequential preprocessor (nn, 5-fold cross-fitting) + FQI",
         "concat-unaware": "Fairness-unaware: [z, x] + FQI", "random-null": "Random policy (null control)"}
COLOR = {"seq-nn": "#2a9d8f", "seq-nn-cv5": "#264653", "concat-unaware": "#e76f51", "random-null": "#8d99ae"}


def seed_all(s=SEED):
    random.seed(s); np.random.seed(s); torch.manual_seed(s)


def locate(name):
    if (OUT / name).is_file():
        return OUT / name
    for root, _d, files in os.walk("inputs"):
        if name in files:
            return Path(root) / name
    raise SystemExit("Missing input " + name)


def dump(p, o):
    Path(p).write_text(json.dumps(o, indent=1, default=float))


def fn(b):
    return b.replace("-", "_")


def peak_mib():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


class ConcatPreprocessor(Preprocessor):
    """Fairness-unaware baseline: the policy sees the sensitive attribute next to the state."""
    def preprocess_single_step(self, z, xt, xtm1=None, atm1=None, rtm1=None, **kw):
        x = np.concatenate([np.asarray(z, float).reshape(len(xt), -1), np.asarray(xt, float)], axis=1)
        return x if rtm1 is None else (x, np.asarray(rtm1))

    def preprocess_multiple_steps(self, zs, xs, actions, rewards=None, **kw):
        xs = np.asarray(xs, float); zs = np.asarray(zs, float)
        x = np.concatenate([np.repeat(zs[:, None, :], xs.shape[1], axis=1), xs], axis=2)
        return x if rewards is None else (x, np.asarray(rewards))


class RandomAgent(Agent):
    """Null control: action = 1{u_a < 0.5}; u_a is the exogenous action noise shared across counterfactuals."""
    def act(self, z, xt, xtm1=None, atm1=None, uat=None, is_return_probs=False, **kw):
        n = len(xt); u = np.random.uniform(0, 1, n) if uat is None else np.asarray(uat).reshape(n)
        return np.full((n, NA), 0.5) if is_return_probs else (u < 0.5).astype(int)


def generate():
    t0 = time.time(); seed_all()
    env = SyntheticEnvironment(state_dim=SD, z_coef=ZC)
    zs = np.random.binomial(1, 0.5, size=[N, 1])
    Z, X, A, R = sample_trajectory(env=env, zs=zs, state_dim=SD, T=T, policy=RandomAgent(), seed=SEED)
    np.savez(OUT / "trajectories.npz", zs=Z, states=X, actions=A, rewards=R)
    arr = [Z, X, A, R]
    summ = {"seed": SEED, "N": N, "T": T, "state_dim": SD, "z_coef": ZC, "behavior_policy": "RandomAgent (uniform over 2 actions)",
            "shapes": {k: list(v.shape) for k, v in zip(["zs", "states", "actions", "rewards"], arr)},
            "nonfinite": int(sum((~np.isfinite(v.astype(float))).sum() for v in arr)),
            "z1_fraction": float(Z.mean()), "action1_fraction": float(A.mean()),
            "mean_reward_by_z": {str(k): float(R[Z[:, 0] == k].mean()) for k in (0, 1)},
            "mean_state_by_z": {str(k): float(X[Z[:, 0] == k].mean()) for k in (0, 1)},
            "runtime_s": time.time() - t0, "peak_rss_mib": peak_mib(), "synthetic": True}
    dump(OUT / "dataset_summary.json", summ); print(json.dumps(summ))


def branch(b):
    t0 = time.time(); d = np.load(locate("trajectories.npz")); Z, X, A, R = d["zs"], d["states"], d["actions"], d["rewards"]
    seed_all(); env = SyntheticEnvironment(state_dim=SD, z_coef=ZC); info = {"branch": b, "label": LABEL[b]}
    if b == "random-null":
        pol = RandomAgent()
    else:
        if b.startswith("seq"):
            pre = SequentialPreprocessor(z_space=[[0], [1]], num_actions=NA, cross_folds=5 if b.endswith("cv5") else 1, reg_model="nn", is_loss_monitored=False)
        else:
            pre = ConcatPreprocessor()
        pol = FQI(num_actions=NA, model_type="nn", preprocessor=pre, epochs=EPOCHS, is_loss_monitored=False, is_q_monitored=False)
        if b.startswith("seq"):
            xt, rt = pre.train_preprocessor(zs=Z, xs=X, actions=A, rewards=R)
            pol.train(zs=Z, xs=xt, actions=A, rewards=rt, max_iter=MAX_ITER, preprocess=False)
        else:
            pol.train(zs=Z, xs=X, actions=A, rewards=R, max_iter=MAX_ITER, preprocess=True)
        info.update(fqi_model="nn", max_iter=MAX_ITER, epochs=EPOCHS)
    t1 = time.time(); seed_all()
    val = evaluate_reward_through_simulation(env=env, z_eval_levels=EVAL["z_eval_levels"], state_dim=SD, N=EVAL["N_reward"], T=EVAL["T_reward"], policy=pol, gamma=EVAL["gamma"], seed=SEED)
    seed_all()
    cf = evaluate_fairness_through_simulation(env=env, z_eval_levels=EVAL["z_eval_levels"], state_dim=SD, N=EVAL["N_fair"], T=EVAL["T_fair"], policy=pol, seed=SEED)
    info.update(value=float(val), cf_metric=float(cf), train_s=t1 - t0, eval_s=time.time() - t1, runtime_s=time.time() - t0, peak_rss_mib=peak_mib(), eval=EVAL)
    dump(OUT / f"metrics_{fn(b)}.json", info); print(json.dumps(info, default=str))


def aggregate():
    import csv
    m = {b: json.loads(locate(f"metrics_{fn(b)}.json").read_text()) for b in BR}
    ds = json.loads(locate("dataset_summary.json").read_text())
    with open(OUT / "metrics_summary.csv", "w", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(["branch", "label", "value", "cf_metric", "train_s", "eval_s", "peak_rss_mib"])
        for b in BR:
            r = m[b]; w.writerow([b, LABEL[b], f"{r['value']:.6f}", f"{r['cf_metric']:.6f}", f"{r.get('train_s', 0):.3f}", f"{r['eval_s']:.3f}", f"{r['peak_rss_mib']:.1f}"])
    v = {b: m[b]["value"] for b in BR}; c = {b: m[b]["cf_metric"] for b in BR}
    cc = c["concat-unaware"]
    def better(b):
        return c[b] <= 0.5 * cc or (cc >= 0.15 and cc - c[b] >= 0.10)
    crit = {
        "C1_trajectory_integrity": {"pass": ds["nonfinite"] == 0 and ds["shapes"] == {"zs": [N, 1], "states": [N, T + 1, SD], "actions": [N, T], "rewards": [N, T]},
                                    "shapes": ds["shapes"], "nonfinite": ds["nonfinite"], "note": "pycfrl returns T+1 states (x_0..x_T); the issue text listed (300,10,1)"},
        "C2_null_fairness": {"pass": c["random-null"] <= 0.02, "cf_metric_random": c["random-null"], "threshold": 0.02},
        "C3_fairness_improvement": {"pass": better("seq-nn") or better("seq-nn-cv5"), "cf_metric_concat": cc, "cf_metric_seq_nn": c["seq-nn"], "cf_metric_seq_nn_cv5": c["seq-nn-cv5"]},
        "C4_reward_preservation": {"pass": all(np.isfinite(v[b]) and v[b] > v["random-null"] for b in ("seq-nn", "seq-nn-cv5")), "value": v},
    }
    rep = {"criteria": crit, "all_pass": all(x["pass"] for x in crit.values()), "metrics": m, "dataset": ds,
           "notes": ["C5 determinism checked outside the workflow by re-running locally with the same seeds",
                     "C6 2-slot speedup not measured (1-slot reference only)", "All data synthetic"]}
    dump(OUT / "validation_report.json", rep); print(json.dumps({k: x["pass"] for k, x in crit.items()}))


def render():
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    rep = json.loads(locate("validation_report.json").read_text()); m = rep["metrics"]
    d = np.load(locate("trajectories.npz")); Z, X, R = d["zs"][:, 0], d["states"][:, :, 0], d["rewards"]
    fig, ax = plt.subplots(figsize=(7, 5))
    for b in BR:
        ax.scatter(m[b]["cf_metric"], m[b]["value"], s=160, color=COLOR[b], label=LABEL[b], edgecolor="k", zorder=3)
    ax.set_xlabel("Counterfactual unfairness (cf_metric, share of decisions that flip with z)"); ax.set_ylabel("Discounted cumulative reward (value, gamma=0.9)")
    ax.set_title("Reward vs counterfactual fairness (synthetic offline RL, N=300, T=10)"); ax.grid(alpha=.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "fig_value_vs_fairness.png", dpi=130); plt.close(fig)
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.5))
    for ax, k, t in [(axs[0], "value", "Discounted cumulative reward"), (axs[1], "cf_metric", "Counterfactual unfairness (lower is fairer)")]:
        ax.bar(range(4), [m[b][k] for b in BR], color=[COLOR[b] for b in BR]); ax.set_xticks(range(4), [b for b in BR], rotation=15); ax.set_title(t); ax.grid(axis="y", alpha=.3)
        for i, b in enumerate(BR):
            ax.text(i, m[b][k], f"{m[b][k]:.3f}", ha="center", va="bottom", fontsize=9)
    fig.tight_layout(); fig.savefig(OUT / "fig_policy_comparison.png", dpi=130); plt.close(fig)
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.5))
    for k, col in [(0, "#2a9d8f"), (1, "#e76f51")]:
        sel = Z == k
        axs[0].plot(range(X.shape[1]), X[sel].mean(0), color=col, lw=2, label=f"z={k} (n={sel.sum()})")
        axs[0].fill_between(range(X.shape[1]), np.percentile(X[sel], 10, 0), np.percentile(X[sel], 90, 0), color=col, alpha=.2)
        axs[1].hist(R[sel].ravel(), bins=40, color=col, alpha=.6, label=f"z={k}")
    axs[0].set_title("Synthetic state trajectories by sensitive attribute (mean, 10-90%)"); axs[0].set_xlabel("time step t"); axs[0].legend()
    axs[1].set_title("Synthetic reward distribution by sensitive attribute"); axs[1].legend()
    fig.tight_layout(); fig.savefig(OUT / "fig_synthetic_data_by_z.png", dpi=130); plt.close(fig)
    with tarfile.open(OUT / "results-bundle.tar.gz", "w:gz") as t:
        for n in ["validation_report.json", "metrics_summary.csv", "dataset_summary.json"] + [f"metrics_{fn(b)}.json" for b in BR]:
            t.add(locate(n), arcname=n)
        for p in sorted(OUT.glob("fig_*.png")):
            t.add(p, arcname=p.name)
    print("rendered")


if __name__ == "__main__":
    a = sys.argv[1]
    {"generate": generate, "aggregate": aggregate, "render": render}.get(a, lambda: branch(a.removeprefix("branch-")))()
