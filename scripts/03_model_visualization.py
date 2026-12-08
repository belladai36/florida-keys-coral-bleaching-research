"""Build report figures and an animated timeline from the R model output."""
import csv
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator, PercentFormatter
import numpy as np
from PIL import Image

folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
with (folder / "survey_predictions.csv").open(newline="") as source:
    rows = list(csv.DictReader(source))

series = {
    "Observed": ("bleached", "#273349", "o"),
    "Linear": ("linear", "#b34d12", "s"),
    "Logistic": ("logistic", "#076f75", "^"),
}
years = sorted({int(row["year"]) for row in rows})
by_year = {year: [row for row in rows if int(row["year"]) == year] for year in years}
stages = {year: values[0]["stage"] for year, values in by_year.items()}
holdout_start = min(year for year in years if stages[year] == "Held out")
scenario_year = max(years)
training = [row for row in rows if row["stage"] == "Fitted"]
historical_rate = sum(int(row["bleached"]) for row in training) / sum(
    int(row["n"]) for row in training
)

annual = {name: [] for name in series}
for year in years:
    group = by_year[year]
    n = np.array([int(row["n"]) for row in group])
    for name, (column, _, _) in series.items():
        values = np.array([float(row[column]) if row[column] != "NA" else np.nan for row in group])
        rate = values.sum() / n.sum() if name == "Observed" else np.average(values, weights=n)
        annual[name].append(100 * rate)
    print(year, len(group), n.sum(), *(round(annual[name][-1], 2) for name in series))

plt.rcParams.update({
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.labelcolor": "#273349",
    "xtick.color": "#273349",
    "ytick.color": "#273349",
    "pdf.fonttype": 42,
})

def format_axis(ax):
    ax.set_ylabel("Bleaching prevalence")
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_locator(MultipleLocator(20))
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=100))
    ax.grid(axis="y", color="#dfe4e8", linewidth=0.8)
    ax.set_axisbelow(True)

def timeline(through):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    format_axis(ax)
    ax.set_ylim(-7, 100)
    ax.axhline(0, color="#8493a2", linewidth=0.8)
    ax.set_xlim(min(years) - 0.5, scenario_year + 0.5)
    ax.set_xticks([2005, 2008, 2011, 2014, 2017, 2020, 2023, 2026])
    ax.axvspan(holdout_start - 0.5, scenario_year - 0.5, color="#e9f2fa", zorder=0)
    ax.axvspan(scenario_year - 0.5, scenario_year + 0.5, color="#f0eaf6", zorder=0)
    ax.text(min(years), 95, "Fitted", color="#273349", va="top")
    ax.text(holdout_start - 0.35, 95, "Held out", color="#273349", va="top")
    ax.text(scenario_year, 95, "Scenario", color="#573a69", va="top", ha="center",
            rotation=90, fontsize=9)
    seen = np.array(years) <= through
    for name, (_, color, marker) in series.items():
        values = np.array(annual[name])
        measured = np.array(years) < scenario_year
        ax.plot(np.array(years)[seen & measured], values[seen & measured],
                color=color, marker=marker, markersize=3.5, linewidth=1.35, label=name)
        if name != "Observed" and through == scenario_year:
            ax.plot(years[-2:], values[-2:], color=color, linestyle=":", linewidth=1.4)
            ax.plot(scenario_year, values[-1], marker=marker, color=color,
                    markerfacecolor="white", markersize=6)
    if through < scenario_year:
        ax.axvline(through, color="#8493a2", linewidth=0.8, linestyle="--")
    handles = [Line2D([0], [0], color=color, marker=marker, label=name)
               for name, (_, color, marker) in series.items()]
    ax.legend(handles=handles, frameon=False, ncol=3, loc="upper left",
              bbox_to_anchor=(0, 1.13), borderaxespad=0)
    fig.subplots_adjust(left=0.105, right=0.98, bottom=0.12, top=0.88)
    return fig

fig = timeline(scenario_year)
fig.savefig(folder / "model_timeline.pdf")
plt.close(fig)

fig, ax = plt.subplots(figsize=(8.3, 3.35), layout="constrained")
format_axis(ax)
held_years = [year for year in years if stages[year] == "Held out"]
positions = np.arange(len(held_years))
for index, (name, (_, color, _)) in enumerate(series.items()):
    values = [annual[name][years.index(year)] for year in held_years]
    bars = ax.bar(positions + (index - 1) * 0.23, values, 0.21,
                  color=color, label=name)
    ax.bar_label(bars, labels=[f"{value:.1f}%" for value in values],
                 padding=3, fontsize=9)
ax.axhline(100 * historical_rate, color="#5e6878", linestyle="--",
           linewidth=1.15, label="Historical rate")
ax.set_ylim(0, 80)
ax.set_xticks(positions, [str(year) for year in held_years])
ax.legend(frameon=False, ncol=4, loc="lower left", bbox_to_anchor=(0, 1.01),
          borderaxespad=0)
fig.savefig(folder / "model_holdout.pdf")
plt.close(fig)

frames = []
for year in years:
    fig = timeline(year)
    fig.canvas.draw()
    frames.append(Image.fromarray(np.asarray(fig.canvas.buffer_rgba()).copy()).convert("RGB"))
    plt.close(fig)
frames[0].save(folder / "model_timeline.gif", save_all=True, append_images=frames[1:],
               duration=[380] * (len(frames) - 4) + [1000, 1000, 1000, 1800],
               loop=0)

fig, (left, right) = plt.subplots(1, 2, figsize=(8.4, 3.3), layout="constrained")
fitted = 100 * np.array([float(row["linear"]) for row in training])
observed = 100 * np.array([int(row["bleached"]) / int(row["n"]) for row in training])
left.scatter(fitted, observed - fitted, s=7, color=series["Linear"][1],
             alpha=0.28, linewidths=0)
left.axhline(0, color="#5e6878", linewidth=1, linestyle="--")
left.axvline(0, color="#9aa5af", linewidth=0.8, linestyle=":")
left.set(title="A. Linear residuals in training", xlabel="Fitted prevalence (%)",
         ylabel="Observed minus fitted (percentage points)")

held = [row for row in rows if row["stage"] == "Held out"]
probability = np.array([float(row["logistic"]) for row in held])
counts = np.array([int(row["bleached"]) for row in held])
weights = np.array([int(row["n"]) for row in held])
bins = np.array_split(np.argsort(probability, kind="stable"), 10)
mean_prediction = [np.average(probability[b], weights=weights[b]) for b in bins]
mean_observation = [counts[b].sum() / weights[b].sum() for b in bins]
right.plot([0, 1], [0, 1], color="#5e6878", linewidth=1, linestyle="--")
right.scatter(mean_prediction, mean_observation, s=30, marker="^",
              color=series["Logistic"][1])
right.set(title="B. Logistic calibration in the holdout", xlim=(0, 1), ylim=(0, 1),
          xlabel="Mean predicted probability", ylabel="Observed bleaching prevalence")
right.set_aspect("equal", adjustable="box")
for axis in (right.xaxis, right.yaxis):
    axis.set_major_formatter(PercentFormatter(xmax=1))
    axis.set_major_locator(MultipleLocator(0.25))
fig.savefig(folder / "model_diagnostics.pdf")
plt.close(fig)
