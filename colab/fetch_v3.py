"""Cache the V3 selection. Run --extract separately for background Blender conversion."""
from more_data import CACHE, HERE, choose, fetch
from concurrent.futures import ThreadPoolExecutor
import subprocess,sys,os
from pathlib import Path

items = choose(500)
CACHE.mkdir(parents=True,exist_ok=True)

def download(item):
    try:
        fetch(item,False)
        return 1
    except (ValueError,subprocess.CalledProcessError) as e:
        print(item[0],e,flush=True)
        return 0

if '--extract' in sys.argv:
    todo = [fetch(i,True) for i in items if (CACHE/Path(i[0]).name).is_file()
            and not (CACHE/(Path(i[0]).stem+'.npz')).exists()]
    def extract(batch):
        try:
            subprocess.run(['blender','-noaudio','-b','-t','2','--factory-startup','--python-exit-code','1',
                            '--python',str(HERE/'more_data.py'),'--',*map(str,batch)],
                            stdout=subprocess.DEVNULL,check=True,timeout=70,env=dict(os.environ,ALSOFT_DRIVERS="null"))
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
            if len(batch)==1:
                print('Skipped',batch[0],flush=True)
            else:
                for p in batch:
                    if not p.with_suffix('.npz').exists():
                        extract([p])
    with ThreadPoolExecutor(4) as pool:
        for n,_ in enumerate(pool.map(extract,[todo[j:j+10] for j in range(0,len(todo),10)])):
            print('Processed',min((n+1)*10,len(todo)),len(todo),flush=True)
else:
    with ThreadPoolExecutor(6) as pool:
        count = 0
        for n,result in enumerate(pool.map(download,items),1):
            count += result
            if n%25==0:
                print('Verified',count,'of',n,flush=True)
