# Download inventory — 2026-11-17

- Florida FRRP Transects 1 & 2: 269,646 colony records, 2005-08-18 through 2024-11-16.
- Florida DRM Transects 1 & 2: 59,369 colony records, 2025-08-05 through 2026-11-11.
- Separate historical and recent survey metadata PDFs.
- NOAA daily DHW and CoralTemp v3.1 SST: 58 NetCDF files (29 annual chunks per product), 1998-01-01 through 2026-11-16. Native 0.05-degree resolution; requested Florida Keys box 24–26 N, 83.5–80 W.
- Previously downloaded global BCO-DMO Version 2 CSV copied as optional historical reference.
- Total raw data: 424.1 MB.

## Required preparation checks
NOAA source dates missing: DHW 16, SST 5. Exact dates and cross-file boundary duplicates are listed in satellite_coverage.json. No missing dates have been filled. Some year-end nearest-date selections include next January 1; deduplicate on timestamp and grid coordinate.

A Keys-labeled survey longitude lies outside the satellite box and needs coordinate review, not automatic relocation. Full Florida survey records are retained, but NOAA grids cover the Keys only.

Survey rows represent individual coral colonies. For the planned MLR, derive surveyed-colony bleaching prevalence at an appropriate survey/transect level; the raw Florida outcome is a condition code, not continuous bleaching percentage. For logistic regression, define the condition code consistently and account for survey clustering. Review both metadata PDFs before converting historical blank fields or newer N codes.

## Reproducibility
See download_manifest.json, noaa_download_manifest.json and file_inventory.json for sources, requests, bytes and SHA-256 checksums. Scripts are saved in ../scripts. No model fitting or imputation has been performed.
