"""Fetch only selected CMU clips. Subsequent runs verify the saved manifest."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,subprocess
base=Path(__file__).resolve().parent
folder=base/'raw'
folder.mkdir(exist_ok=True)
manifest=base/'sources.json'
pins={'02_01':'cf56db43157acc3d200b3d4215523f54d354a8926bea67e1f6c8031bd335ba7e',
      '02_03':'6f4d38b92b041221030de2e1058903e0f7a8fa08f9c6c9efabf7df9a128011ac',
      '13_10':'0cae88c2ae622232040f4ea7a8251ea9b2c02f4c9e0d88610f6f5e05368a838d'}
if manifest.exists():
    pins.update({k:v['sha256'] for k,v in json.loads(manifest.read_text()).items()})
def fetch(k):
    url=f'https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/master/data/{int(k.split("_")[0]):03}/{k}.bvh'
    p=folder/f'ref{k}.bvh'
    raw=p.read_bytes() if p.exists() else subprocess.check_output(['curl','-fsSL','--retry','2','--max-time','40',url])
    digest=hashlib.sha256(raw).hexdigest()
    if not raw.strip().startswith(b'HIERARCHY') or digest!=pins.get(k,digest):
        raise ValueError(k)
    if not p.exists():
        p.write_bytes(raw)
    print(k,len(raw),flush=True)
    return k,dict(url=url,sha256=digest,description=labels[k])
if __name__=='__main__':
    labels=json.loads((base/'selection.json').read_text())
    with ThreadPoolExecutor(3) as pool:
        result=dict(pool.map(fetch,labels))
    manifest.write_text(json.dumps(result,indent=2)+'\n')
