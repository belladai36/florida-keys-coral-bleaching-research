from pathlib import Path
import requests,csv,json,hashlib,shutil
from bs4 import BeautifulSoup
P=Path(__file__).resolve().parents[1]; log=[]
def save(url,path,session=None,method='get',data=None):
 s=session or requests.Session();r=s.request(method,url,data=data,timeout=180);r.raise_for_status();p=P/path;p.write_bytes(r.content)
 log.append(dict(file=str(path),url=url,bytes=len(r.content),sha256=hashlib.sha256(r.content).hexdigest()))
 (P/'docs/download_manifest.json').write_text(json.dumps(log,indent=2));print(path,len(r.content),r.headers.get('Content-Type'),flush=True);return r
for kind,url,action in [('frrp','https://coraldrm.org/DataDownload/FRRPTransectDataDownload?type=FRRP_TRANSECT_ONE_AND_TWO','/DataDownload/ExportRawCoralData'),('drm','https://coraldrm.org/DataDownload/DrmTransectDataDownload?type=TRANSECT_ONE_AND_TWO','/DataDownload/ExportDRMRawCoralData')]:
 s=requests.Session();r=s.get(url,timeout=60);r.raise_for_status();soup=BeautifulSoup(r.text,'html.parser');form=soup.find('form',action=action);data=[(i['name'],i.get('value','')) for i in form.find_all('input') if i.get('name')]
 save('https://coraldrm.org'+action,'data/raw/'+kind+'_transects_1_2.csv',s,'post',data)
 if kind=='frrp':save('https://coraldrm.org/DataDownload/DownloadMetadata?fileNamePattern=FRRP_TRANSECT_ONE_AND_TWO','docs/frrp_transects_1_2_metadata.pdf',s)
 else:save('https://coraldrm.org/DataDownload/DownloadMetadata?fileNamePattern=TRANSECT_ONE_AND_TWO','docs/drm_transects_1_2_metadata.pdf',s)
src=Path.home() / 'Downloads' / 'global_bleaching_environmental.csv'
if src.exists():shutil.copy2(src,P/'data/raw/global_bleaching_environmental_v2.csv')
