"""Render the interaction screening and annual blend evaluation figures."""
import csv
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np

source, output = map(Path, sys.argv[1:3])
def read(name):
    with (source / name).open(newline="") as file:
        return list(csv.DictReader(file))

plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "pdf.fonttype": 42})
screen = read("interaction_screen.csv")
baseline = {row["method"]:float(row["brier"]) for row in screen
            if row["candidate"] == "Main effects"}
order = ["DHW x SST", "SST x Region"] + [
    row["candidate"] for row in screen if row["method"] == "MLR"
    and row["candidate"] not in {"Main effects", "DHW x SST", "SST x Region"}]
fig, ax = plt.subplots(figsize=(7.5,3.65), layout="constrained")
positions = np.arange(len(order))
for method, delta, color, marker in [("MLR",-.15,"#a45524","s"),
                                     ("Logistic",.15,"#176b73","o")]:
    lookup = {row["candidate"]:float(row["brier"])-baseline[method]
              for row in screen if row["method"] == method}
    ax.scatter([lookup[name] for name in order], positions+delta,
               color=color, marker=marker, label=method, s=29, zorder=3)
ax.axvline(0,color="#62717a",linewidth=1)
ax.grid(axis="y",color="#e9edef", linewidth=.7)
ax.set_yticks(positions,[label.replace(" x "," × ") for label in order])
ax.invert_yaxis()
ax.set_xlabel("Change in Brier score from the main-effects model (negative is better)")
ax.legend(loc="lower right",frameon=False)
fig.savefig(output/"model_interaction_screen.pdf")
fig.savefig(output/"model_interaction_screen_transparent.png", dpi=300, transparent=True)
plt.close(fig)

annual = read("blend_annual.csv")
fig, ax = plt.subplots(figsize=(7.5,3.2), layout="constrained")
x = np.arange(len(annual))
for j,(key,label,color) in enumerate([
    ("observed","Observed","#273349"),("logistic","10-year logistic","#b6582b"),
    ("blend","75% logistic blend","#187879")]):
    bars = ax.bar(x + (j-1)*.24,[100*float(row[key]) for row in annual],
                  width=.21,color=color,label=label)
    ax.bar_label(bars, fmt="%.1f%%", fontsize=9, padding=2)
ax.axhline(100*float(annual[0]["historical"]), color="#667681",
           linestyle="--", linewidth=1.2, label="Historical rate (18.4%)")
ax.set(xlim=(-.5,2.5),ylim=(0,65),ylabel="Bleaching prevalence",
       xticks=x,xticklabels=[row["year"] for row in annual])
ax.yaxis.set_major_formatter(PercentFormatter())
ax.grid(axis="y",color="#e9edef", linewidth=.7)
ax.set_axisbelow(True)
ax.legend(ncol=2,frameon=False,loc="upper left",fontsize=9)
fig.savefig(output/"model_blend_holdout.pdf")
plt.close(fig)

annual = read("rolling_blend_annual.csv")
fig, ax = plt.subplots(figsize=(7.5,3.5), layout="constrained")
x = np.arange(len(annual))
for offset,(key,label,color) in zip((-.33,-.11,.11,.33),[
    ("observed","Observed","#273349"),("logistic","10-year logistic","#b6582b"),
    ("blend","75% logistic blend","#187879"),("historical","Updated historical rate","#858b97")]):
    bars = ax.bar(x+offset,[100*float(row[key]) for row in annual],
                  width=.19,color=color,label=label)
    ax.bar_label(bars,fmt="%.1f%%",fontsize=8.5,padding=2)
ax.set(xlim=(-.55,2.55),ylim=(0,62),ylabel="Bleaching prevalence",
       xticks=x,xticklabels=[row["year"] for row in annual])
ax.yaxis.set_major_formatter(PercentFormatter())
ax.grid(axis="y",color="#e9edef",linewidth=.7)
ax.set_axisbelow(True)
ax.legend(ncol=2,frameon=False,loc="upper left",fontsize=9)
fig.savefig(output/"model_blend_rolling_holdout.pdf")
plt.close(fig)
