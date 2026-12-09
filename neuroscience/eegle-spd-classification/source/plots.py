from pathlib import Path
import json

import matplotlib.pyplot as plt
import numpy as np

p=Path("outputs")
d=np.load(p/"epochs.npz")
fig,ax=plt.subplots(2,1,figsize=(9,5),layout="constrained")
for k,a in enumerate(ax,1):
    i=np.flatnonzero(d["labels"]==k)[0]
    x=d["epochs"][:,:,i]
    a.plot(np.arange(x.shape[0])/250,x[:,[3,12]],lw=.8)
    a.set(title=f"Synthetic class {k}, example epoch",xlabel="Time (s)",ylabel="Amplitude (a.u.)")
ax[0].legend(["Channel 4","Channel 13"])
fig.savefig(p/"input.png",dpi=140)
means=np.load(p/"means.npz")["means"]
vmax=np.max(np.abs(means))
fig,axs=plt.subplots(1,2,figsize=(8,4),layout="constrained")
for c,a in enumerate(axs):
    im=a.imshow(means[:,:,c],cmap="coolwarm",vmin=-vmax,vmax=vmax)
    a.set(title=f"Class {c+1}, fold 1",xlabel="Channel",ylabel="Channel")
fig.colorbar(im,ax=axs,label="Covariance")
fig.savefig(p/"means.png",dpi=140)
d=np.genfromtxt(p/"sweep.csv",delimiter=",",names=True)
v=json.loads((p/"validation.json").read_text())
m=d["balanced_accuracy"].reshape(3,3)
fig,(a,b)=plt.subplots(1,2,figsize=(9,4),layout="constrained")
im=a.imshow(m,cmap="YlGnBu",vmin=.5,vmax=1,alpha=.7)
for i in range(3):
    for j in range(3):
        a.text(j,i,f"{m[i,j]:.1%}",ha="center",va="center")
a.set(xticks=range(3),xticklabels=["0","0.05","0.20"],yticks=range(3),
      yticklabels=["8–12","13–30","8–30"],xlabel="Shrinkage",ylabel="Filter band (Hz)",title="Held-out accuracy")
fig.colorbar(im,ax=a,label="Balanced accuracy")
scores=[v[k]["fold_scores"] for k in ("baseline","null")]
b.bar([0,1],[np.mean(s) for s in scores],color=["#167a72","#63768f"])
for j,s in enumerate(scores):
    b.scatter(j+np.linspace(-.15,.15,len(s)),s,color="black",s=14)
b.axhline(.5,color="0.35",ls="--")
b.set(xticks=[0,1],xticklabels=["True labels","Shuffled"],ylim=(0,1.06),
      ylabel="Balanced accuracy",title="Five held-out folds")
fig.savefig(p/"accuracy.png",dpi=140)
