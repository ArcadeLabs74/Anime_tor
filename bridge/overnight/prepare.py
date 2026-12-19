"""One-time online preparation. Nothing in the trainer imports this file."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'training-data/overnight'
clips = {k.split('_',1)[1]:v['sha256'] for k,v in
         json.loads((ROOT/'evidence/body-sources.json').read_text()).items()}
clips.update({k:v['sha256'] for k,v in json.loads((ROOT/'motion-library/sources.json').read_text()).items()})


def fetch(key):
    local = ROOT/'motion-library/raw'/f'ref{key}.bvh'
    dest = OUT/'raw'/f'ref{key}.bvh'
    url = f'https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/master/data/{int(key.split("_")[0]):03}/{key}.bvh'
    try:
        source = local if local.exists() else dest
        data = source.read_bytes() if source.exists() else subprocess.check_output(
            ['curl','-fsSL','--retry','2','--max-time','45',url])
        if sha256(data).hexdigest() != clips[key] or not data.startswith(b'HIERARCHY'):
            raise ValueError(f'Invalid source {key}')
        if not dest.exists() or sha256(dest.read_bytes()).hexdigest()!=clips[key]:
            dest.write_bytes(data)
        print('Verified',key,len(data),flush=True)
        return key
    except (OSError,ValueError,subprocess.CalledProcessError) as exc:
        print(key,exc,flush=True)
        return None


if __name__ == '__main__':
    (OUT/'raw').mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        got = set(pool.map(fetch, sorted(clips)))
    print('Missing',sorted(set(clips)-got))
    if set(clips)-got:
        raise SystemExit(1)
