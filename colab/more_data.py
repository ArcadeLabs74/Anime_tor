"""Expand AutoPose12 from a verified CMU BVH index. Default is a dry run."""
from pathlib import Path
from collections import defaultdict
import argparse, hashlib, json, random, shutil, subprocess, sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_data import HERE, ROOT, DATA
from dataset import CMU, GROUPS, MIX, encode, scale, digest, save, write

CACHE = DATA/'extra-cmu'
URL = 'https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/master/'
PACK = 'CMU_extra'
BASE = HERE/'AutoPose12.npz'


def choose(count):
    used = {k for split in json.loads((DATA/'manifest.json').read_text()).values()
            for k in split['clips']}
    subjects = defaultdict(list)
    files = [line.split() for line in (HERE/'cmu-index.tsv').read_text().splitlines()]
    excluded = {h for path,_,h in files if Path(path).stem in used}
    for path,size,h in files:
        key = Path(path).stem
        person = int(key.split('_')[0])
        if person in (6,14,15) or key in used or h in excluded:
            continue
        excluded.add(h)
        if 200000 <= int(size) <= 3000000:
            subjects[person].append((path,int(size),h))
    rng = random.Random(17012)
    for clips in subjects.values():
        rng.shuffle(clips)
    result = []
    while len(result)<count:
        active = [s for s in subjects if subjects[s]]
        if not active:
            raise SystemExit(f'Only {len(result)} eligible files. Reduce --clips.')
        rng.shuffle(active)
        result.extend(subjects[s].pop() for s in active)
    return result[:count]


def fetch(item, offline):
    path,size,h = item
    dest = CACHE/Path(path).name
    blob = dest.read_bytes() if dest.exists() else None
    if blob is None:
        if offline:
            raise ValueError('Missing cached file '+dest.name)
        blob = subprocess.check_output(['curl','-fsSL','--retry','2','--max-time','60',
                                        '--max-filesize',str(size),URL+path])
    if (len(blob)!=size or not blob.strip().startswith(b'HIERARCHY') or
        hashlib.sha1(f'blob {size}\0'.encode()+blob).hexdigest()!=h):
        raise ValueError('BVH verification failed '+dest.name)
    if not dest.exists():
        tmp = dest.with_suffix('.partial')
        tmp.write_bytes(blob)
        tmp.replace(dest)
    return dest


def extract(paths):
    import bpy
    assert bpy.app.background
    for path in paths:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.fps = 30
        bpy.ops.import_anim.bvh(filepath=str(path),axis_forward='-Z',axis_up='Y',
                                use_fps_scale=True,update_scene_duration=False)
        rig, = [o for o in scene.objects if o.type=='ARMATURE']
        first,last = rig.animation_data.action.frame_range
        points = []
        for frame in range(int(np.ceil(first))+3,int(last)+1):
            scene.frame_set(frame)
            points.append([tuple(rig.matrix_world@rig.pose.bones[n].head) for n in CMU])
        p = np.asarray(points,dtype='f')
        if len(p)<6 or not np.isfinite(p).all() or scale(p).min()<1e-6:
            raise ValueError('Invalid track '+path.name)
        chest = (p[:,5]+p[:,8])*.5
        p[:,1] = .65*p[:,0]+.35*chest
        p[:,2] = .15*p[:,0]+.85*chest
        save(path.with_suffix('.npz'),xyz=p,source=digest(path))


def sample(p,key,limit):
    rng = np.random.default_rng(int(hashlib.sha256(key.encode()).hexdigest()[:8],16))
    i = np.arange(len(p))[:,None]
    j = i+np.r_[-24:0,1:25]
    src,col = np.where((j>=0)&(j<len(p)))
    a,b = p[src],p[j[src,col]]
    side = a[:,11]-a[:,14]
    yaw = np.arctan2(side[:,1],side[:,0])[:,None]
    for q in (a,b):
        x,y = q[:,:,0].copy(),q[:,:,1].copy()
        q[:,:,0] = x*np.cos(yaw)+y*np.sin(yaw)
        q[:,:,1] = y*np.cos(yaw)-x*np.sin(yaw)
    move = np.linalg.norm(b-a,axis=2)/scale(a)[:,None]
    good = move.max(1)<.95
    for g,joints in enumerate(GROUPS.values()):
        n = 2 if g==6 else 1
        moving = move[:,joints]>.02
        eligible = np.flatnonzero(good & (moving.sum(1)>=n))
        idx = rng.permutation(eligible)[:limit*MIX[g]//100]
        if not len(idx):
            continue
        good[idx] = False
        rank = rng.random((len(idx),len(joints)))+moving[idx]
        lock = np.zeros((len(idx),17),bool)
        lock[np.arange(len(idx))[:,None],np.array(joints)[(-rank).argsort(1)[:,:n]]] = True
        yield encode(a[idx],b[idx],lock),g,src[idx]


def fingerprint(x):
    return hashlib.blake2b(np.where(x==0,np.float32(0),x).tobytes(),digest_size=16).digest()


def package(paths,limit):
    if digest(BASE)!=json.loads((HERE/'AutoPose12.json').read_text())['sha256']:
        raise ValueError('Main pack changed')
    with np.load(BASE,allow_pickle=False) as base:
        meta = json.loads(str(base['metadata']))
        p,d,l = base['start'],base['delta'],base['lock'][:,:,None]
        seen = set(map(fingerprint,np.concatenate([p,d*l,l],2)))
        del p,d,l
    rows,groups,clips,frames = [],[],[],[]
    for path in paths:
        with np.load(path.with_suffix('.npz'),allow_pickle=False) as track:
            if str(track['source'])!=digest(path):
                raise ValueError('Stale cache '+path.name)
            for batch,g,src in sample(track['xyz'],path.stem,limit):
                for row,f in zip(batch,src):
                    h = fingerprint(row[:119])
                    if h in seen:
                        continue
                    seen.add(h)
                    rows.append(row)
                    groups.append(g)
                    clips.append(path.stem)
                    frames.append(f)
    if not rows:
        raise ValueError('No eligible motion')
    n = len(rows)
    keys,ix = np.unique(clips,return_inverse=True)
    r = np.stack(rows)
    x = r[:,:119].reshape(-1,17,7)
    info = dict(total=n,clips=len(keys),subjects=len({k.split('_')[0] for k in clips}),
                starting_frames=len(set(zip(clips,frames))),groups=dict(zip(meta['groups'],
                np.bincount(groups,minlength=7).tolist())),source='CMU additional training only')
    tmp = HERE/(PACK+'.partial')
    with tmp.open('wb') as stream:
        np.savez_compressed(stream,start=x[:,:,:3],lock=x[:,:,6].astype('u1'),
            delta=r[:,119:].reshape(-1,17,3),source=np.ones(n,'u1'),split=np.zeros(n,'u1'),
            group=np.array(groups,'u1'),clip_keys=keys,clip_index=ix.reshape(-1).astype('i4'),
            frame=np.array(frames,'i4'),metadata=json.dumps(info))
    dest = HERE/(PACK+'.npz')
    tmp.replace(dest)
    info.update(sha256=digest(dest),bytes=dest.stat().st_size)
    write(HERE/(PACK+'.json'),info)
    doc = json.loads((HERE/'AutoPose12.ipynb').read_text())
    for cell in doc['cells']:
        code = ''.join(cell['source'])
        code = code.replace("RUN = 'specialists-v1'",f"RUN = 'expanded-{info['sha256'][:12]}'")
        code = code.replace("names = ['AutoPose12']",
            f"expected['CMU_extra'] = '{info['sha256']}'\nnames = ['AutoPose12','CMU_extra']")
        code = code.replace('Put **AutoPose12.npz**','Put **AutoPose12.npz** and **CMU_extra.npz**')
        cell['source'] = code.splitlines(True)
    if "names = ['AutoPose12','CMU_extra']" not in str(doc):
        raise ValueError('Notebook template changed')
    write(HERE/'AutoPose12-expanded.ipynb',doc)
    print(json.dumps(info,indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clips',type=int,default=500)
    parser.add_argument('--per-clip',type=int,default=600)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--offline',action='store_true')
    args = parser.parse_args()
    if not 1<=args.clips or not 100<=args.per_clip<=2000:
        parser.error('Use positive clips and 100–2000 tasks per clip')
    items = choose(args.clips)
    missing = sum(size for path,size,_ in items if not (CACHE/Path(path).name).exists())
    budget = args.clips*args.per_clip
    print(f'{len(items)} clips, {missing/1e6:.1f} MB to download, up to {budget:,} new tasks',flush=True)
    if not args.run:
        return
    if not shutil.which('blender'):
        raise SystemExit('Blender required on PATH')
    if shutil.disk_usage(ROOT).free < missing*1.2+budget*500+500_000_000:
        raise SystemExit('Insufficient free space. Reduce --clips.')
    CACHE.mkdir(exist_ok=True,parents=True)
    paths = []
    for start in range(0,len(items),20):
        batch = [fetch(item,args.offline) for item in items[start:start+20]]
        todo = [p for p in batch if not p.with_suffix('.npz').exists()]
        if todo:
            subprocess.run(['blender','-b','--factory-startup','--python-exit-code','1',
                            '--python',str(Path(__file__).resolve()),'--',*map(str,todo)],check=True)
        paths.extend(batch)
        print(f'Processed {len(paths)}/{len(items)}',flush=True)
    package(paths,args.per_clip)


if __name__=='__main__':
    if 'bpy' in sys.modules:
        extract([Path(p) for p in sys.argv[sys.argv.index('--')+1:]])
    else:
        main()
