# Cleaning and merging guide

## Deliverables
- `data/processed/florida_keys_merged_final.csv`: main merged dataset; 2,871 rows, one site/date/event per row. Keeps the six unmatched surveys and explains why.
- `data/processed/florida_keys_model_ready.csv`: 2,865 surveys with usable prior-day satellite matches, positive depth and eligible observed colonies. This is ready for exploratory model development, not a claim that model assumptions have passed.
- `data/processed/florida_keys_colonies_merged.csv`: 180,214 original colony records within the selected subregions, with satellite joins, binary outcomes and quality flags. Use eligible, model-ready rows for colony-level logistic analysis and account for survey clustering.
- `scripts/clean_merge_coral.py`: complete, reproducible cleaning and merge code.
- `scripts/read_clean_data.R`: imports the final data into R and checks dates and counts; it does not fit models.
- `outputs/cleaning_audit`: excluded/unmatched survey list, source counts, coverage by year/region, missingness and verification summary.

## Run the code
From the project folder:

```sh
python3 scripts/clean_merge_coral.py
```

Requires Python 3, pandas, numpy and scipy. Optional `--project-dir` supplies a different project location. No network connection is needed. The script regenerates processed files and audits; originals are never changed.

## 1. Scope and observational unit
Select Upper Keys, Mid-Upper Keys Transition, Middle Keys and Lower Keys from both FRRP and DRM exports. Preserve the original subregion. Combine the transition category into Upper Keys in `region` because it was separated from Upper Keys in 2017. Survey IDs include source, event, site and date; a repeated site number across years is not assumed to identify a permanent reef site. No global BCO-DMO rows were appended, avoiding mixed definitions and duplicate observations.

Raw rows are individual coral colonies, not reef bleaching percentages. Survey-level aggregation combines both transects and preserves colony denominators and species counts. Observed prevalence describes the surveyed colonies, not a population-wide probability without sampling-design adjustment. Zero-colony transects/sites are not represented by synthetic zero-bleaching rows. Missing transects can mean no eligible-sized colonies; the protocol's surveyed area remains 20 square meters per site, but no abundance-per-area calculation is performed here.

## 2. Bleaching outcomes
Read the historical CSV with `keep_default_na=False` so a valid blank condition is not lost. Historical blanks map to N using the official FRRP in-water protocol. Current N already means normal tissue color. Preserve the original field in `bleaching_code_raw`.

- N: no bleaching.
- P: pale; a distinct stress category, not strict bleaching.
- PB: partially bleached.
- BL: fully bleached.

Primary colony binary: PB/BL = 1; N/P = 0. Alternative color-loss outcome: P/PB/BL = 1; N = 0. This preserves the option to analyze broad stress while labeling it accurately. Unknown codes remain ineligible rather than becoming zero (none found).

Primary survey outcome:

`bleaching_prevalence_pct = 100 * (n_partial + n_full) / n_outcome_eligible`

This is the percentage of eligible surveyed colonies showing partial or full bleaching, NOT percentage of tissue bleached. No arbitrary percentage was assigned to PB. Alternative `pale_or_bleached_prevalence_pct` includes P. The `bleaching_any` variable indicates at least one affected colony; its probability depends on colony sample size, so the preferred logistic analysis uses the colony table with clustered errors, or survey grouped-binomial counts `cbind(n_bleached, n_not_bleached)`.

Mortality fields are harmonized. Colonies estimated to have 100% combined old and recent mortality (306 records) have no living tissue to assess; retain them in the colony file but exclude them from prevalence denominators and logistic eligibility. Unknown/invalid mortality also fails eligibility. No such invalid values were found beyond the fully dead records.

## 3. Other cleaning
Depth is feet in both metadata dictionaries. Convert using `depth_m = depth_ft * 0.3048`. Survey depth averages the median recorded depth for each observed transect, giving transects equal weight rather than weighting depth by colony abundance. Two surveys have differing depth values within a transect; keep a conflict flag and use a median, without inventing a correction. Depth measurement collection changed in 2018: earlier exports use the maximum of two measurements; later transects have one. This limits strict comparability.

Trim string whitespace, parse historical dates explicitly as month/day/year and current dates as ISO year-month-day, and verify dates agree with event years. IDs remain strings. Keep apparently identical colony rows: colonies lack a unique biological ID and can have identical species, sizes and conditions. Do not remove them simply with `drop_duplicates`. Flag small/missing size entries rather than silently deleting outcomes; colony size needs its own quality filter if used as a predictor.

## 4. Spatial matching
Use the nearest ocean pixel within 7.5 km, subject to the survey lying inside the downloaded box (24–26 N, 83.5–80 W). The fixed eligible-ocean mask is the intersection of finite SST and DHW on the initial reference date in 1998; the mask does not use bleaching outcomes. Match using spherical distance. The largest accepted distance is 4.718 km. Convert NOAA longitude from 0–360 to -180–180, sort differing latitude axes, and verify SST/DHW grid alignment.

Six surveys have Keys subregion labels but coordinates east of the downloaded box. Keep them flagged and retain missing satellite values. The code does not move coordinates, guess a longitude correction, or extrapolate from the grid edge. See `unmatched_or_ineligible_surveys.csv`.

## 5. Exact time matching
The survey records provide a date, not a dive timestamp. NOAA daily products are indexed at 12:00 UTC. Do not claim an exact hour-by-hour match.

For modeling, use the EXACT previous calendar date:

` satellite_prior_date = survey_date - 1 day `

Examples: a 2026-10-29 survey uses 2026-10-28 SST and DHW. `prior_date_lag_days` is always 1. The code never chooses a future date, nearest date, next available date, or another year. All 2,865 spatially accepted surveys have finite SST and DHW on that exact prior date. This is retrospective prediction; operational availability/publication latency is not established.

Also retain exact same-calendar-day SST/DHW for descriptive analysis. The `*_same_day_*` columns are not recommended for the primary pre-survey prediction model, since dive time and daily-product availability are unknown.

Optional SST mean uses all 28 days ending on the previous date; all 28 must exist. Optional DHW maximum uses all 84 days ending on the previous date; all 84 must exist. No interpolation is performed. Nineteen matched surveys have missing optional 84-day maxima because source days are missing; their immediate prior-day DHW is available. `model_ready` does not require this optional feature. If using it, choose complete cases BEFORE model selection and keep the analysis sample constant across candidate models.

Raw NOAA year chunks sometimes overlap at January 1 due to nearest-date download behavior. Verify duplicate pixel values agree, then remove duplicate timestamps in memory. Retain the downloaded originals. No missing source date is treated as zero heat stress.

## 6. Recommended initial variables
MLR outcome: `bleaching_prevalence_pct`.
Candidate predictors: `dhw_prior_day_c_weeks`, `depth_m`, `region`, `year`, and potentially `sst_mean_prior_28d_c`. SST and DHW can overlap strongly; inspect collinearity before selection. Do not use `n_bleached`, `n_partial`, `n_full`, alternative outcome percentages or mortality measured at the same survey as predictors of the bleaching outcome. Satellite values are shared by many nearby surveys, and colonies are clustered within surveys; use appropriate validation and uncertainty methods.

Do not fit models automatically to all columns or rely on model_ready as an assumption check. Reserve later years before backward elimination. MLR percentages remain bounded and zero-heavy; check residuals, uncertainty, denominator effects and predictions outside 0–100. For logistic analysis, grouped binomial counts preserve sample-size information; `bleaching_any` is an alternative site-level question, not equivalent to colony bleaching probability.

## 7. Verification performed
- Row counts reconcile between sources, selected colonies and survey aggregates.
- Survey keys unique; many-to-one colony merge does not expand rows.
- Primary counts reconcile to eligible denominator; percentages are within 0–100.
- Every modeling satellite date is exactly one day earlier than the survey.
- Native grids, satellite units and duplicate-boundary values checked.
- First, middle and most recent matched survey values independently checked against raw NetCDF pixels and dates.
- Six coordinate anomalies retained in audit; no value imputation.

## Sources
Acknowledge FWC-FWRI for the survey data. See both saved metadata PDFs.
- Florida DRM portal: https://coraldrm.org/DataDownload/DrmDataDownload
- Historical blank-code rule: https://ocean.floridamarine.org/FRRP/TrainingDocs/FRRP%20DRM%20In-Water%20Protocol%202021.pdf (saved in docs)
- NOAA DHW: https://oceanwatch.pifsc.noaa.gov/erddap/griddap/CRW_dhw_v1_0.html
- NOAA CoralTemp v3.1 SST: https://oceanwatch.pifsc.noaa.gov/erddap/griddap/CRW_sst_v3_1.html

Code and cleaning assumptions are inspectable; no models have yet been fitted.
