# Process log

## 2026-11-17 — Project setup and source acquisition
- Created the user-requested project folder in Documents.
- Exported all Florida FRRP/DRM Transects 1 & 2, retaining full geographic coverage for later filtering.
- Downloaded separate historical and recent survey metadata PDFs.
- Confirmed actual observations in 2025 and 2026, rather than inferring coverage from dropdown options.
- Copied the existing global Version 2 CSV as optional historical reference.
- Requested native daily NOAA DHW and CoralTemp v3.1 SST grids for the Florida Keys, annual chunks from 1998 onward.
- Initial combined NOAA server stalled; switched to NOAA Pacific Islands OceanWatch ERDDAP.
- No model fitting, bleaching recoding, imputation, or geographic exclusion performed.

Next step: review metadata and inventory together, select Keys subregions, and define survey-level bleaching prevalence and colony-level occurrence consistently.

Acquisition completed: 58 NOAA files validated as readable NetCDF; 424.1 MB total raw data. Actual NOAA date coverage: 1998-01-01 through 2026-11-16. Source date gaps and nearest-date annual boundary overlap documented in satellite_coverage.json. These require review before matching surveys.

## Cleaning and merge — 2026-11-17
- Selected Upper/Middle/Lower Keys plus transition: 180,214 colony records, 2,871 site surveys.
- Verified historical blank bleaching code against official protocol; P remains a separate pale category.
- Converted feet to meters, harmonized region boundaries, excluded 306 fully dead colonies from outcome denominators without deleting raw records.
- Produced exact prior-day and descriptive same-day satellite joins; 2,865 surveys matched, six coordinate anomalies retained and flagged.
- Exported main merged survey dataset, model-ready subset, colony dataset, data dictionary, cleaning guide, Python pipeline and R import code.
- Verified source counts, survey keys, outcome denominators and independent raw-pixel/date samples.
- No statistical models fitted.
