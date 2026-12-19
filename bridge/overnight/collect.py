"""Optional offline Cascadeur sessions, with resumable normalized training shards."""
from collections import Counter
import json
from pathlib import Path
import runpy
import time
import numpy as np
from dataset import ROOT,SEED,X,Y,MIX,GROUPS,save,digest,write

Local = runpy.run_path(str(ROOT/'bridge/train.py'))['Local']
MODULE = str(Path(__file__).with_name('controllers.py').resolve())


def offline():
    for line in Path('/proc/net/route').read_text().splitlines()[1:]:
        fields = line.split()
        if fields[0]!='lo' and fields[1]=='00000000' and int(fields[3],16)&1:
            raise RuntimeError('Disconnect Wi-Fi, wired internet and mobile tethering before live collection.')
    routes = Path('/proc/net/ipv6_route')
    if routes.exists():
        for line in routes.read_text().splitlines():
            parts = line.split()
            if parts[-1]!='lo' and parts[0]=='0'*32 and parts[1]=='00':
                raise RuntimeError('Disconnect IPv6 internet before live collection.')


def session(port):
    offline()
    local = Local(port)
    try:
        info = local.request('/health')
    except OSError as exc:
        raise RuntimeError('Start the local Cascadeur MCP server first. See bridge/overnight/README.md.') from exc
    if info.get('running') or info.get('modal_dialog') or not info.get('scenes'):
        raise RuntimeError('Close dialogs and leave Cascadeur idle.')
    rig = Path(info['exe']).parent/'samples/UE5_Manny.casc'
    if not rig.is_file():
        raise FileNotFoundError(rig)
    return local,dict(version=info['version'],rig=str(rig),sha256=digest(rig))


def start(local,info):
    local.run("""import runpy
module = runpy.run_path(ARGS['module'])
state = module['begin'](app,ARGS['rig'])
result = True""",module=MODULE,rig=info['rig'])


def stop(local):
    local.run("module['finish'](app,state)\nresult=True")


def assemble(folder,split,count,local):
    directory = folder/split
    directory.mkdir(exist_ok=True)
    remaining = np.array(MIX,dtype=int)*(count//100)
    rng = np.random.default_rng(SEED+int(split=='test'))
    seed = SEED+(1000000 if split=='test' else 0)
    samples,groups = [],[]
    attempts = np.zeros_like(remaining)
    index = 0
    t = time.monotonic()
    new = 0
    while remaining.sum():
        quota = np.repeat(np.arange(len(remaining)),remaining)
        wanted = rng.choice(quota,min(32,len(quota)),replace=False)
        path = directory/f'{index:06d}.npz'
        if path.exists():
            with np.load(path,allow_pickle=False) as f:
                if not np.array_equal(wanted,f['wanted']) or int(f['seed'])!=seed+index:
                    raise ValueError(f'Incompatible checkpoint {path}')
                rows,g = f['rows'],f['group']
        else:
            if local is None:
                raise RuntimeError(f'Missing saved batch {path}')
            offline()
            data = local.run("result=module['batch'](app,state,**ARGS)",groups=wanted.tolist(),seed=seed+index)
            rows = np.array(data['rows'],dtype='f').reshape(-1,X+Y)
            g = np.array(data['group'],dtype='u1')
            new += len(g)
        if (rows.shape!=(len(g),X+Y) or not np.isfinite(rows).all() or
                Counter(g.tolist())-Counter(wanted.tolist())):
            raise ValueError(f'Invalid batch {path}')
        if not path.exists():
            save(path,rows=rows,group=g,seed=seed+index,wanted=wanted)
        attempts += np.bincount(wanted,minlength=len(MIX))
        remaining -= np.bincount(g,minlength=len(MIX))
        failures = np.flatnonzero(attempts > 6*(np.array(MIX)*(count//100)-remaining)+96)
        if len(failures):
            raise RuntimeError('Too few valid trials for '+list(GROUPS)[failures[0]]+'. Check the rig.')
        samples.append(rows)
        groups.append(g)
        index += 1
        if new and (index%10==0 or index==1 or not remaining.sum()):
            eta = remaining.sum()*(time.monotonic()-t)/new/60
            print(f'{split} {count-remaining.sum():,}/{count:,} accepted · {eta:.0f} min left for split',flush=True)
    return np.concatenate(samples),np.concatenate(groups)


def gather(out,port):
    cache = out/'live'
    cache.mkdir(exist_ok=True)
    manifest = cache/'rig.json'
    done = cache/'complete.json'
    local = None
    if not done.exists():
        local,info = session(port)
        if manifest.exists() and json.loads(manifest.read_text())!=info:
            raise ValueError('Different Cascadeur rig or version. Use a separate output directory.')
        write(manifest,info)
        start(local,info)
    try:
        data = {s:assemble(cache,s,n,local) for s,n in [('train',100000),('test',5000)]}
        if not done.exists():
            write(done,{'train':100000,'test':5000})
        return data
    finally:
        if local is not None:
            stop(local)
