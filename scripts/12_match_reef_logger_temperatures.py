"""Match NOAA accession 0126994 v9.9 reef loggers to Upper Keys surveys.

Pass a folder containing the NOAA CSVs and InventorySitesDates.csv
(or inventory.csv), the model-ready surveys CSV, and an output path.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("logger_directory", type=Path)
parser.add_argument("survey_csv", type=Path)
parser.add_argument("output_csv", type=Path)
args = parser.parse_args()
directory = args.logger_directory
inventory_file = directory / "InventorySitesDates.csv"
if not inventory_file.exists():
    inventory_file = directory / "inventory.csv"
inventory = pd.read_csv(inventory_file).set_index("Site", verify_integrity=True)
stations = {}
for path in sorted(directory.glob("*.csv")):
    if path == inventory_file:
        continue
    raw = pd.read_csv(path, usecols=["Site", "DateTimeEST", "TempC"])
    site = raw["Site"].unique()
    if len(site) != 1 or site[0] not in inventory.index:
        raise ValueError(f"Unknown or ambiguous site in {path.name}")
    # Average duplicate timestamps from overlapping logger deployments.
    time = pd.to_datetime(raw["DateTimeEST"], format="%m/%d/%Y %H:%M", errors="raise")
    temperatures = pd.Series(raw["TempC"].to_numpy(), index=time).dropna()
    by_time = temperatures.groupby(level=0).mean()
    daily = by_time.resample("D").agg(["mean", "count"])
    daily["adequate_daily_mean"] = daily["mean"].where(daily["count"] >= 36)
    # The stamp is the survey date. Shift to exclude that date.
    # Keep dates after the logger's last day when the preceding window still
    # meets the coverage criterion.
    extension = pd.date_range(daily.index[-1] + pd.Timedelta(days=1), periods=5)
    complete = daily["adequate_daily_mean"].reindex(daily.index.union(extension))
    stations[site[0]] = complete.rolling(28, min_periods=24).mean().shift(1)

surveys = pd.read_csv(args.survey_csv, parse_dates=["survey_date"])
surveys = surveys[surveys["region"] == "Upper Keys"]
logger_sites = inventory.loc[list(stations)].dropna(subset=["Lat", "Lon", "Depth (m)"])

def match(survey):
    latitude = np.deg2rad(logger_sites["Lat"].to_numpy())
    target_latitude = np.deg2rad(survey.latitude)
    delta_latitude = latitude - target_latitude
    delta_longitude = np.deg2rad(logger_sites["Lon"].to_numpy() - survey.longitude)
    a = (np.sin(delta_latitude/2)**2 +
         np.cos(latitude)*np.cos(target_latitude)*np.sin(delta_longitude/2)**2)
    distance = pd.Series(2*6371*np.arcsin(np.sqrt(a)), index=logger_sites.index)
    depth_gap = (logger_sites["Depth (m)"] - survey.depth_m).abs()
    for site, km in distance[(distance <= 2) & (depth_gap <= 5)].sort_values().items():
        temperature = stations[site].get(survey.survey_date, np.nan)
        if pd.notna(temperature):
            return {"survey_id": survey.survey_id, "logger_site": site,
                    "logger_distance_km": km, "logger_depth_difference_m": depth_gap[site],
                    "logger_temp_28d_c": temperature}
    return None

matches = [m for survey in surveys.itertuples(index=False) if (m := match(survey))]
result = surveys.merge(pd.DataFrame(matches), on="survey_id", validate="one_to_one")
result.to_csv(args.output_csv, index=False)
print(f"{len(stations)} logger sites. Matched {len(result)} of {len(surveys)} Upper Keys surveys.")
print(result.groupby("year").size().to_string())
print(result[["logger_distance_km","logger_depth_difference_m"]].describe().to_string())
