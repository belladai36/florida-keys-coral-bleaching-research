from pathlib import Path
from scipy.io import netcdf_file
import numpy as np,json,datetime,hashlib,csv
P=Path(__file__).resolve().parents[1]
checks=[]
for p in sorted((P/'data/raw/noaa').glob('*.nc')):
 with netcdf_file(p,mmap=False) as n:
  t=n.variables['time'].data.copy();lat=n.variables['latitude'].data.copy();lon=n.variables['longitude'].data.copy()
  v='degree_heating_week' if '_dhw_' in p.name else 'analysed_sst'
  a=n.variables[v].data;fill=getattr(n.variables[v],'_FillValue',None);ok=np.isfinite(a)
  if fill is not None:ok &= a!=fill
  valid=a[ok]
  checks.append({'file':p.name,'days':len(t),'first_date':str(datetime.datetime.fromtimestamp(float(t[0]),datetime.timezone.utc).date()),'last_date':str(datetime.datetime.fromtimestamp(float(t[-1]),datetime.timezone.utc).date()),'daily_time_steps':bool(np.all(np.diff(t)==86400)),'shape':list(a.shape),'latitude_range':[float(lat.min()),float(lat.max())],'longitude_range':[float(lon.min()),float(lon.max())],'units':getattr(n.variables[v],'units',b'').decode(),'valid_min':float(valid.min()) if valid.size else None,'valid_max':float(valid.max()) if valid.size else None,'valid_cells':int(ok.sum())})
(P/'docs/satellite_validation.json').write_text(json.dumps(checks,indent=2))
manifest=[]
for p in sorted((P/'data/raw').rglob('*')):
 if p.is_file() and p.suffix in ['.nc','.csv']:
  h=hashlib.sha256()
  with p.open('rb') as f:
   for b in iter(lambda:f.read(1048576),b''):h.update(b)
  manifest.append({'file':str(p.relative_to(P)),'bytes':p.stat().st_size,'sha256':h.hexdigest()})
(P/'docs/file_inventory.json').write_text(json.dumps(manifest,indent=2))
print('Satellite files:',len(checks),'All daily:',all(c['daily_time_steps'] for c in checks),'Total raw bytes:',sum(c['bytes'] for c in manifest))
print('Latest dates:',sorted(set(c['last_date'] for c in checks))[-3:])
