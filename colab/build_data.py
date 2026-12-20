"""Package normalized motion supervision. No network, cloud account or raw game assets needed."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'bridge/overnight'))
from dataset import DATA,JOINTS,GROUPS,tracks,digest,encode,scale
OLD=ROOT/'overnight-runs/full'
RNG=np.random.default_rng(12406)
META=dict(joints=JOINTS,groups=list(GROUPS),splits=['train','val','test'],
          sources=['cascadeur','cmu','cmu_long','tpp'],axes='X left, Y back, Z up',
          units='left arm lengths',format_version=1)


def tasks(clips,count,optional=False):
    batches=[]
    for key,p in sorted(clips.items()):
        lo,hi=(1,10) if optional else (13,24)
        i=np.arange(len(p))[:,None]
        j=i+np.r_[-hi:-lo+1 if lo>1 else 0,lo:hi+1]
        u,k=np.where((j>=0)&(j<len(p)))
        a,b=p[u],p[j[u,k]]
        lateral=a[:,11]-a[:,14]
        yaw=np.arctan2(lateral[:,1],lateral[:,0])[:,None]
        for q in (a,b):
            x,y=q[:,:,0].copy(),q[:,:,1].copy()
            q[:,:,0]=x*np.cos(yaw)+y*np.sin(yaw)
            q[:,:,1]=y*np.cos(yaw)-x*np.sin(yaw)
        movement=np.linalg.norm(b-a,axis=-1)/np.maximum(scale(a)[:,None],1e-6)
        eligible=(movement.max(1)<.95)&(movement[:,[7,10]].max(1)>(.025 if optional else .08))
        ids=np.flatnonzero(eligible)
        if optional and len(ids)>160:
            ids=RNG.choice(ids,160,replace=False)
        if not len(ids): continue
        a,b,movement=a[ids],b[ids],movement[ids]
        masks=np.zeros((len(a),17),bool)
        idx=np.arange(len(a))
        active=np.where(movement[:,7]>movement[:,10],7,10)
        masks[idx,active]=True
        # Most new exercises reveal two moving targets including a hand.
        multi=RNG.random(len(a))<.65
        choices=np.array([0,4,7,10,13,16])
        rank=RNG.random((len(a),len(choices)))+(movement[:,choices]>.02)
        rank[choices[None,:]==active[:,None]]=-1
        other=choices[rank.argmax(1)]
        masks[idx[multi],other[multi]]=True
        batches.append((encode(a,b,masks),np.where(multi,6,0),np.full(len(a),key)))
    if not batches: raise ValueError('No qualifying movements')
    rows,groups,keys=[np.concatenate(v) for v in zip(*batches)]
    if optional:
        # Adapted movement loops can have identical skeleton samples.
        _,keep=np.unique(rows.round(5),axis=0,return_index=True)
        ids=RNG.permutation(keep)
    else:
        ids=RNG.choice(len(rows),count,replace=False)
    return rows[ids],groups[ids],keys[ids]


def store(name,parts,meta):
    r,g,s,d,clip=[np.concatenate(col) for col in zip(*parts)]
    assert r.shape==(len(g),170) and np.isfinite(r).all()
    ctrl=r[:,:119].reshape(-1,17,7)
    start=ctrl[:,:,:3].copy()
    delta=r[:,119:].reshape(-1,17,3)
    lock=ctrl[:,:,6].astype('u1')
    assert np.array_equal(ctrl[:,:,3:6],lock[:,:,None]*delta)
    assert np.max(abs(scale(start)-1))<1e-4
    assert np.all((lock.sum(1)>0)&(lock.sum(1)<17))
    labels,ix=np.unique(clip,return_inverse=True)
    stats={source:{title:int(((s==i)&(d==j)).sum()) for j,title in enumerate(META['splits'])}
           for i,source in enumerate(META['sources']) if np.any(s==i)}
    # Check disjoint supervision at the actual model input, keeping test ordering intact.
    seen={}
    for split in (2,1,0):
        inputs=r[d==split,:119].copy()
        inputs[inputs==0]=0
        keys={hashlib.blake2b(v,digest_size=16).digest() for v in inputs}
        if any(keys.intersection(old) for old in seen.values()):
            raise ValueError('Duplicate input across splits')
        seen[split]=keys
    info={**META,'counts':stats,'total':len(r),'clips':len(labels),'provenance':meta}
    extra={}
    if name=='AutoPose12':
        with np.load(OLD/'autopose17.npz',allow_pickle=False) as f:
            extra={'baseline_'+k:f[k] for k in f.files}
    dest=HERE/(name+'.npz')
    np.savez_compressed(dest,start=start,delta=delta,lock=lock,split=d.astype('u1'),source=s.astype('u1'),
                        group=g.astype('u1'),clip_index=ix.reshape(-1).astype('i4'),clip_keys=labels,
                        metadata=json.dumps(info),**extra)
    info.update(sha256=digest(dest),bytes=dest.stat().st_size)
    (HERE/(name+'.json')).write_text(json.dumps(info,indent=2)+'\n')
    print(name,len(r),stats,info['bytes'],info['sha256'],flush=True)


def part(r,g,s,d,key):
    return r,g,np.broadcast_to(s,len(g)),np.broadcast_to(d,len(g)),np.broadcast_to(key,len(g))


def main():
    manifest=json.loads((DATA/'manifest.json').read_text())
    assert digest(OLD/'autopose17.npz')==json.loads((OLD/'COMPLETE.json').read_text())['hashes']['autopose17.npz']
    old=[]
    for title in ['train','test']:
        path=DATA/(title+'.npz')
        assert digest(path)==manifest[title]['sha256']
        with np.load(path,allow_pickle=False) as f:
            r,g,k=f['rows'],f['group'],f['clip']
            d=2 if title=='test' else np.char.startswith(k,'06_').astype('u1')
            old.append(part(r,g,1,d,k))
        for idx,shard in enumerate(sorted((OLD/'live'/title).glob('*.npz'))):
            with np.load(shard,allow_pickle=False) as f:
                old.append(part(f['rows'],f['group'],0,2 if title=='test' else int(idx%20==0),
                                f'Manny_{title}_{idx:05d}'))
    ref=np.concatenate(
        [p[0] for p in old if len(p[0]) and p[3][0]!=2])
    assert hashlib.sha256(ref.tobytes()).hexdigest()==json.loads((OLD/'training-data.json').read_text())['sha256']
    by_clip=tracks()
    for test,n in [(False,50000),(True,2500)]:
        selected={k:p for k,p in by_clip.items() if (k.split('_')[0] in ('14','15'))==test}
        r,g,k=tasks(selected,n)
        old.append(part(r,g,2,2 if test else np.char.startswith(k,'06_').astype('u1'),k))
    store('AutoPose12',old,'Manny controller responses and normalized CMU motion. Subject 06 reserved for validation, 14 and 15 for testing. Long intervals are additional tasks from the same clips.')


def optional():
    folder=DATA/'tpp'
    keys={v for v in json.loads((folder/'index.json').read_text()).values() if len(v)==64}
    clips={}
    for key in keys:
        with np.load(folder/(key+'.npz'),allow_pickle=False) as f:
            clips[key]=f['xyz']
    r,g,k=tasks(clips,None,True)
    store('TPP_optional',[part(r,g,3,0,k)],'Optional training only. Normalized movement from user-supplied retargeted third-person FBX files. Includes adapted takes. No independent test claims.')


if __name__=='__main__':
    optional() if '--tpp' in sys.argv else main()
