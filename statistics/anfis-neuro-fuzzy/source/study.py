"""Synthetic ANFIS regression, clustering classification, and target null."""
import csv
import json
import sys
from pathlib import Path

import numpy as np

OUT = Path("outputs")
TRAINERS = ("hybrid", "hybrid_adam", "adam")
FAMILIES = ("gaussian", "bell", "triangular")
EPOCHS = 50

def source(name):
    local = OUT / name
    if local.is_file():
        return local
    files = list(Path("inputs").rglob(name))
    if len(files) != 1:
        raise FileNotFoundError(f"Expected one {name}, found {files}")
    return files[0]

def dump(name, result):
    (OUT / name).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")

def csv_write(name, rows):
    with (OUT / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def prepare():
    rng = np.random.default_rng(20260303)
    xy = rng.uniform(-2, 2, size=(400, 2))
    target = np.square(xy).sum(axis=1)
    labels = np.repeat([0, 1], 200)
    clusters = rng.normal((2*labels-1)[:, None], .3, size=(400, 2))
    split_x = rng.permutation(400)
    split_c = rng.permutation(400)
    null = np.random.default_rng(999).permutation(target)
    np.savez(OUT / "datasets.npz", xy=xy, target=target, labels=labels, clusters=clusters,
             split_x=split_x, split_c=split_c, null=null)
    dump("design.json", {"n_per_task":400, "train":320, "test":80, "data_seed":20260303,
                         "model_seed":42, "null_seed":999, "epochs":EPOCHS,
                         "trainers":TRAINERS, "membership_families":FAMILIES})

def metrics(y, p):
    resid = np.asarray(y) - np.asarray(p).ravel()
    return dict(rmse=float(np.sqrt(np.mean(resid**2))),
                r2=float(1 - np.sum(resid**2)/np.sum((y-y.mean())**2)))

def regression(d, trainer, family, target="target"):
    from anfis_toolbox import ANFISRegressor
    train, test = d["split_x"][:320], d["split_x"][320:]
    model = ANFISRegressor(mf_type=family, optimizer=trainer, epochs=EPOCHS, random_state=42)
    model.fit(d["xy"][train], d[target][train])
    pred = model.predict(d["xy"][test])
    return model, metrics(d[target][test], pred), pred

def baseline(d):
    from anfis_toolbox import ANFISClassifier
    model, result, pred = regression(d, "hybrid", "gaussian")
    train, test = d["split_c"][:320], d["split_c"][320:]
    classifier = ANFISClassifier(epochs=EPOCHS, random_state=42)
    classifier.fit(d["clusters"][train], d["labels"][train])
    result["class_accuracy"] = float(np.mean(classifier.predict(d["clusters"][test]) == d["labels"][test]))
    dump("baseline.json", result)
    line = np.linspace(-2, 2, 100)
    x, y = np.meshgrid(line, line)
    classes = classifier.predict(np.c_[x.ravel(), y.ravel()]).reshape(x.shape)
    functions = [mf(line) for mfs in model.model_.membership_functions.values() for mf in mfs]
    np.savez(OUT / "predictions.npz", line=line, surface=model.predict(np.c_[x.ravel(), y.ravel()]).reshape(x.shape),
             classes=classes, membership=np.asarray(functions), regression_test=pred,
             classification_test=classifier.predict(d["clusters"][test]))

def sweep(d):
    summary, history = [], []
    for trainer in TRAINERS:
        for family in FAMILIES:
            model, values, _ = regression(d, trainer, family)
            loss = model.training_history_["train"]
            params = [v for group in model.model_.membership_functions.values()
                      for mf in group for v in mf.parameters.values()]
            is_finite = all(np.isfinite(v).all() for v in [*params, *values.values(), *loss])
            summary.append(dict(trainer=trainer, family=family, **values, finite=is_finite))
            history.extend(dict(trainer=trainer, family=family, epoch=i, train_loss=float(v))
                           for i,v in enumerate(loss, 1))
    csv_write("sweep.csv", summary)
    csv_write("convergence.csv", history)

def null(d):
    _, values, pred = regression(d, "hybrid", "gaussian", "null")
    dump("null.json", values)
    np.save(OUT / "null-predictions.npy", pred)

def read_json(name):
    return json.loads(source(name).read_text())

def read_csv(name):
    with source(name).open(newline="") as f:
        return list(csv.DictReader(f))

def report():
    b, n, s = read_json("baseline.json"), read_json("null.json"), read_csv("sweep.csv")
    histories = read_csv("convergence.csv")
    hybrid = [float(r["rmse"]) for r in s if r["trainer"] != "adam"]
    adam = [float(r["rmse"]) for r in s if r["trainer"] == "adam"]
    checks = dict(regression_accuracy=b["r2"] >= .98 and b["rmse"] <= .25,
                  classification_accuracy=b["class_accuracy"] >= .98,
                  finite_sweep=len(s) == 9 and len(histories) == 9*EPOCHS and
                  all(r["finite"] == "True" for r in s),
                  hybrid_competitive=min(hybrid) <= min(adam),
                  permuted_null=n["r2"] <= .10 and n["rmse"] >= 5*b["rmse"])
    dump("validation.json", dict(checks=checks, passed=sum(checks.values()), total=len(checks),
                                 baseline=b, permuted_null=n))

def render(d):
    import matplotlib.pyplot as plt

    p = np.load(source("predictions.npz"))
    fig, ax = plt.subplots(1,2,figsize=(10,4.75),layout="constrained")
    pts = ax[0].scatter(*d["xy"].T,c=d["target"],s=13,cmap="viridis",edgecolors="none")
    fig.colorbar(pts,ax=ax[0],label="Quadratic target")
    ax[0].set_title("Regression inputs")
    ax[1].scatter(*d["clusters"].T,c=d["labels"],cmap="coolwarm",s=13,edgecolors="none")
    ax[1].set_title("Classification inputs")
    for a in ax:
        a.set(xlabel="Feature 1",ylabel="Feature 2",aspect="equal")
    fig.savefig(OUT/"inputs.png",dpi=145)
    plt.close(fig)

    line = p["line"]
    xy = np.meshgrid(line,line)
    fig, ax = plt.subplots(1,3,figsize=(13,4.45),layout="constrained")
    levels = np.linspace(0,8,18)
    m = ax[0].contourf(*xy,p["surface"],levels=levels,cmap="viridis",extend="both")
    ax[0].contour(*xy,xy[0]**2+xy[1]**2,levels=[1,2,3,4,6],colors="white",linewidths=.6)
    fig.colorbar(m,ax=ax[0],label="Predicted target")
    ax[0].set(title="Predicted surface and true contours",xlabel="Feature 1",ylabel="Feature 2")
    ax[1].contourf(*xy,p["classes"],levels=[-.5,.5,1.5],cmap="coolwarm",alpha=.35)
    ax[1].scatter(*d["clusters"].T,c=d["labels"],cmap="coolwarm",s=7)
    ax[1].set(title="Class boundary",xlabel="Feature 1")
    for i,v in enumerate(p["membership"][:3],1):
        ax[2].plot(line,v,label=f"Rule input term {i}")
    ax[2].set(title="Learned Gaussian membership",xlabel="Feature 1",ylabel="Membership degree")
    ax[2].legend(fontsize=8)
    fig.savefig(OUT/"models.png",dpi=145)
    plt.close(fig)

    rows, h = read_csv("sweep.csv"), read_csv("convergence.csv")
    z = np.array([float(q["rmse"]) for q in rows]).reshape(3,3)
    fig, ax = plt.subplots(1,3,figsize=(14,4.45),layout="constrained")
    im = ax[0].imshow(z,cmap="magma")
    for i in range(3):
        for j in range(3):
            ax[0].text(j,i,f"{z[i,j]:.3f}",ha="center",va="center",color="white",
                       bbox=dict(facecolor="#151521",alpha=.65,edgecolor="none"))
    ax[0].set(xticks=range(3),xticklabels=FAMILIES,yticks=range(3),yticklabels=TRAINERS,title="Held-out RMSE")
    ax[0].tick_params(axis="x", labelrotation=24)
    fig.colorbar(im,ax=ax[0],fraction=.05)
    colors = dict(zip(TRAINERS, ("#2166ac", "#1b8870", "#b45e2e")))
    for trainer in TRAINERS:
        for fam, style in zip(FAMILIES,("-","--",":")):
            hh = [q for q in h if q["trainer"]==trainer and q["family"]==fam]
            ax[1].semilogy([int(q["epoch"]) for q in hh],[max(float(q["train_loss"]),1e-15) for q in hh],
                          color=colors[trainer],ls=style,label=f"{trainer} · {fam}")
    ax[1].set(title="Training curves",xlabel="Epoch",ylabel="Training loss")
    ax[1].legend(fontsize=6,ncol=2)
    v = read_json("validation.json")
    ax[2].bar(["Structured","Permuted"],[v["baseline"]["r2"],v["permuted_null"]["r2"]],
              color=["#2166ac","#b45e2e"])
    ax[2].axhline(0,color="black",lw=.8)
    ax[2].set(title="Signal vs. null control",ylabel="Held-out R²")
    fig.savefig(OUT/"benchmark.png",dpi=145)
    plt.close(fig)

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    mode = sys.argv[1]
    if mode == "prepare":
        prepare()
    elif mode == "report":
        report()
    else:
        with np.load(source("datasets.npz")) as data:
            {"baseline":baseline, "sweep":sweep, "null":null, "render":render}[mode](data)
