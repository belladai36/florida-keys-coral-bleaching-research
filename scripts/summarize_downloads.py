from pathlib import Path
from scipy.io import netcdf_file
import datetime,json,collections,shutil
P=Path(__file__).resolve().parents[1];coverage={};bounds=[]
for prod in ['dhw','sst']:
 dates=[]
 for f in sorted((P/'data/raw/noaa').glob(f'florida_keys_daily_{prod}_*.nc')):
  with netcdf_file(f,mmap=False) as n:
   dates.extend(datetime.datetime.fromtimestamp(float(t),datetime.timezone.utc).date() for t in n.variables['time'].data)
 c=collections.Counter(dates);start=min(c);end=max(c);missing=[];day=start
 while day<=end:
  if day not in c:missing.append(str(day))
  day+=datetime.timedelta(days=1)
 coverage[prod]={'first_date':str(start),'last_date':str(end),'unique_dates':len(c),'missing_dates':missing,'duplicate_dates_across_chunks':[str(d) for d,n in sorted(c.items()) if n>1],'action':'Preserve raw files; filter by timestamp and deduplicate chunk boundaries in preparation. Missing source dates are not zero stress and must not be silently interpolated.'}
(P/'docs/satellite_coverage.json').write_text(json.dumps(coverage,indent=2))
manifest=json.loads((P/'docs/noaa_download_manifest.json').read_text());assert len(manifest)==58 and not any('error' in x for x in manifest)
inv=json.loads((P/'docs/file_inventory.json').read_text())
size=sum(x['bytes'] for x in inv)
(P/'docs/DOWNLOAD_SUMMARY.md').write_text(f'''# Download inventory — 2026-11-17

- Florida FRRP Transects 1 & 2: 269,646 colony records, 2005-08-18 through 2024-11-16.
- Florida DRM Transects 1 & 2: 59,369 colony records, 2025-08-05 through 2026-11-11.
- Separate historical and recent survey metadata PDFs.
- NOAA daily DHW and CoralTemp v3.1 SST: 58 NetCDF files (29 annual chunks per product), 1998-01-01 through 2026-11-16. Native 0.05-degree resolution; requested Florida Keys box 24–26 N, 83.5–80 W.
- Previously downloaded global BCO-DMO Version 2 CSV copied as optional historical reference.
- Total raw data: {size/1000000:.1f} MB.

## Required preparation checks
NOAA source dates missing: DHW {len(coverage['dhw']['missing_dates'])}, SST {len(coverage['sst']['missing_dates'])}. Exact dates and cross-file boundary duplicates are listed in satellite_coverage.json. No missing dates have been filled. Some year-end nearest-date selections include next January 1; deduplicate on timestamp and grid coordinate.

A Keys-labeled survey longitude lies outside the satellite box and needs coordinate review, not automatic relocation. Full Florida survey records are retained, but NOAA grids cover the Keys only.

Survey rows represent individual coral colonies. For the planned MLR, derive surveyed-colony bleaching prevalence at an appropriate survey/transect level; the raw Florida outcome is a condition code, not continuous bleaching percentage. For logistic regression, define the condition code consistently and account for survey clustering. Review both metadata PDFs before converting historical blank fields or newer N codes.

## Reproducibility
See download_manifest.json, noaa_download_manifest.json and file_inventory.json for sources, requests, bytes and SHA-256 checksums. Scripts are saved in ../scripts. No model fitting or imputation has been performed.
''')
with (P/'docs/PROCESS_LOG.md').open('a') as f:f.write(f'\nAcquisition completed: 58 NOAA files validated as readable NetCDF; {size/1000000:.1f} MB total raw data. Actual NOAA date coverage: 1998-01-01 through 2026-11-16. Source date gaps and nearest-date annual boundary overlap documented in satellite_coverage.json. These require review before matching surveys.\n')
print(json.dumps(coverage,indent=2));print('Raw data MB',size/1000000)
