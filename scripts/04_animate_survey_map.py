"""Render Florida Keys survey maps from the grouped-model predictions."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.ticker import FuncFormatter
import numpy as np
from PIL import Image

folder = Path(__file__).resolve().parent
with (folder / "survey_predictions.csv").open(newline="") as source:
    rows = list(csv.DictReader(source))

years = sorted({int(row["year"]) for row in rows})
by_year = {year: [row for row in rows if int(row["year"]) == year] for year in years}
norm = Normalize(0, 100)
cmap = plt.get_cmap("viridis")
stages = {
    "Fitted": ("Training fit", "#415e73"),
    "Held out": ("Holdout prediction", "#905018"),
    "Extrapolated scenario": ("Illustrative extrapolation", "#65477c"),
}
frames = []
for year, group in by_year.items():
    stage = group[0]["stage"]
    stage_label, stage_color = stages[stage]
    is_scenario = stage == "Extrapolated scenario"
    longitude = np.array([float(row["longitude"]) for row in group])
    latitude = np.array([float(row["latitude"]) for row in group])
    n = np.array([int(row["n"]) for row in group])
    observed = np.full(len(group), np.nan) if is_scenario else np.array(
        [100 * int(row["bleached"]) / int(row["n"]) for row in group]
    )
    linear = np.array([100 * float(row["linear"]) for row in group])
    logistic = np.array([100 * float(row["logistic"]) for row in group])

    fig, axes = plt.subplots(1, 3, sharex=True, sharey=True, figsize=(13, 3.75), dpi=105)
    fig.patch.set_facecolor("#f7f9fb")
    fig.text(0.055, 0.915, f"Coral bleaching in the Florida Keys  |  {year}",
             fontsize=20, fontweight="bold", color="#1e303f")
    summary = (f"{len(group):,} surveys  ·  {n.sum():,} eligible colonies" if not is_scenario
               else f"{len(group):,} locations from {year - 1}  ·  Only model year advanced")
    if year == max(years) - 1:
        summary += "  ·  Surveys through October 29"
    fig.text(0.055, 0.845, f"{stage_label}  ·  {summary}",
             fontsize=11, color=stage_color)

    for ax, title, values in zip(axes, ("Observed", "Multiple linear regression",
                                        "Grouped logistic regression"),
                                  (observed, linear, logistic)):
        ax.set_facecolor("#eef3f6")
        ax.set_ylim(24.36, 25.40)
        ax.set_aspect(1 / np.cos(np.deg2rad(25)), adjustable="box")
        ax.set_xticks([-82, -81, -80])
        ax.set_xlim(-82.14, -79.92)
        ax.set_yticks([24.5, 25.0])
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{abs(x):g}°W"))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:g}°N"))
        ax.grid(color="white", linewidth=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(labelsize=8, length=0)
        for spine in ax.spines.values():
            spine.set_color("#c3cdd5")

        valid = (values >= 0) & (values <= 100)
        outside = np.isfinite(values) & ~valid
        ax.scatter(longitude[valid], latitude[valid], c=values[valid], cmap=cmap,
                   norm=norm, s=20, edgecolors="#263746", linewidths=0.25)
        if outside.any():
            ax.scatter(longitude[outside], latitude[outside], marker="x", s=19,
                       color="#ad3c38", linewidths=0.9)
        if np.isfinite(values).any():
            average = np.average(values, weights=n)
            subtitle = f"{average:.1f}% across eligible colonies"
        else:
            subtitle = "No observations in this scenario"
            ax.text(0.5, 0.5, "No survey outcomes", transform=ax.transAxes,
                    ha="center", va="center", fontsize=10, color="#526273",
                    bbox={"facecolor": "#eef3f6", "edgecolor": "none", "pad": 5})
        ax.set_title(f"{title}\n{subtitle}", loc="left", fontsize=10, pad=9)

    fig.subplots_adjust(left=0.055, right=0.975, top=0.685, bottom=0.22, wspace=0.11)
    legend_axis = fig.add_axes([0.055, 0.095, 0.30, 0.032])
    colorbar = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap),
                            cax=legend_axis, orientation="horizontal",
                            ticks=[0, 25, 50, 75, 100])
    colorbar.ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}%"))
    colorbar.ax.tick_params(labelsize=8, length=0)
    fig.text(0.38, 0.105, "Each dot is a survey at its recorded coordinates.",
             fontsize=9, color="#526273")
    fig.text(0.72, 0.105, "×  Linear prediction outside 0–100%",
             fontsize=9, color="#ad3c38")

    fig.canvas.draw()
    frame = Image.fromarray(np.asarray(fig.canvas.buffer_rgba()).copy()).convert("RGB")
    frames.append(frame)
    if year == max(years) - 1:
        frame.save(folder / "bleaching_map_preview.png")
    plt.close(fig)

durations = [680 if by_year[year][0]["stage"] == "Fitted" else 1800 for year in years]
durations[-1] = 2800
frames[0].save(folder / "bleaching_survey_animation.gif", save_all=True,
               append_images=frames[1:], duration=durations, loop=0, optimize=True)
