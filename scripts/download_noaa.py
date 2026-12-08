from pathlib import Path
import requests,json,hashlib,concurrent.futures,time,re
P=Path(__file__).resolve().parents[1];D=P/'data/raw/noaa';D.mkdir(exist_ok=True)
base='https://oceanwatch.pifsc.noaa.gov/erddap/griddap/'
configs=[('dhw','CRW_dhw_v1_0','degree_heating_week','[(26):1:(24)]'),('sst','CRW_sst_v3_1','analysed_sst','[(24):1:(26)]')]
for label,ds,var,lat in configs:
 r=requests.get(base+ds+'.das',timeout=40);r.raise_for_status();(P/f'docs/noaa_{label}_metadata.das').write_text(r.text)
 print(label,re.findall(r'time_coverage_end[^;]+',r.text),flush=True)
def job(task):
 year,c=task;label,ds,var,lat=c
 t=f'[({year}-01-01T12:00:00Z):1:({year}-12-31T12:00:00Z)]' if year<2026 else '[(2026-01-01T12:00:00Z):1:last]'
 url=base+ds+'.nc?'+var+t+lat+'[(276.5):1:(280)]'
 p=D/f'florida_keys_daily_{label}_{year}.nc'
 for attempt in range(3):
  try:
   with requests.get(url,stream=True,timeout=(20,90)) as r:
    r.raise_for_status();h=hashlib.sha256()
    with p.with_suffix('.partial').open('wb') as f:
     for chunk in r.iter_content(1048576):f.write(chunk);h.update(chunk)
   tmp=p.with_suffix('.partial')
   with tmp.open('rb') as f:
    if f.read(3)!=b'CDF':raise ValueError('Not NetCDF')
   tmp.rename(p);print(year,label,p.stat().st_size,flush=True)
   return {'file':str(p.relative_to(P)),'url':url,'bytes':p.stat().st_size,'sha256':h.hexdigest()}
  except Exception as e:
   if attempt==2:return {'year':year,'product':label,'error':str(e),'url':url}
   time.sleep(1)
result=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 for item in pool.map(job,[(y,c) for y in range(1998,2027) for c in configs]):
  result.append(item);(P/'docs/noaa_download_manifest.json').write_text(json.dumps(result,indent=2))
print('DONE',flush=True)
