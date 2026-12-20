"""Build a training-only supplement. The original validation and test arrays stay intact."""
import hashlib, json
from pathlib import Path
import numpy as np
from more_data import CACHE,HERE,BASE,choose,fetch,scale,encode,digest,GROUPS,write

def pairs(p,key):
    rng = np.random.default_rng(int(hashlib.sha256(key.encode()).hexdigest()[:12],16))
    for source,lo,hi,quotas in [(1,1,12,[140,110,80,65,65,90,150]),
                                (2,13,24,[240,60,50,40,40,60,300])]:
        # A frame pair can contribute at most one example per clip.
        j = np.arange(len(p))[:,None]+np.r_[-hi:1-lo,lo:hi+1]
        i,k = np.where((j>=0)&(j<len(p)))
        dst = j[i,k]
        a,b = p[i],p[dst]
        side = a[:,11]-a[:,14]
        angle = np.arctan2(side[:,1],side[:,0])[:,None]
        for q in (a,b):
            x,y = q[:,:,0].copy(),q[:,:,1].copy()
            q[:,:,0] = x*np.cos(angle)+y*np.sin(angle)
            q[:,:,1] = y*np.cos(angle)-x*np.sin(angle)
        move = np.linalg.norm(b-a,axis=-1)/scale(a)[:,None]
        good = (move.max(1)<.95)&(np.linalg.norm(side[:,:2],axis=1)>1e-5)
        if source==2:
            good &= move[:,[7,10]].max(1)>.08
        for group in (6,0,1,2,3,4,5):
            joints = np.array(list(GROUPS.values())[group])
            count = 2 if group==6 else 1
            moving = move[:,joints]>.02
            valid = np.flatnonzero(good & (moving.sum(1)>=count))
            idx = rng.permutation(valid)[:quotas[group]]
            if not len(idx):
                continue
            good[idx] = False
            scores = moving[idx]+rng.random((len(idx),len(joints)))
            if source==2 and group in (0,6):
                # Match the long-reach controls by revealing the more active hand.
                active = np.where(move[idx,7]>move[idx,10],7,10)
                scores[joints[None,:]==active[:,None]] = 3
            lock = np.zeros((len(idx),17),bool)
            lock[np.arange(len(idx))[:,None],joints[(-scores).argsort(1)[:,:count]]] = True
            yield encode(a[idx],b[idx],lock),group,source,i[idx],dst[idx]

def keys(x):
    clean = np.ascontiguousarray(x,dtype='<f4')
    clean[clean==0] = 0
    return (hashlib.blake2b(row,digest_size=16).digest() for row in clean)

def build():
    assert digest(BASE)==json.loads((HERE/'AutoPose12.json').read_text())['sha256']
    with np.load(BASE,allow_pickle=False) as data:
        p,d,l = data['start'],data['delta'],data['lock'][:,:,None]
        seen = set(keys(np.concatenate([p,d*l,l],2)))
        train = (data['source']==0)&(data['split']==0)
        # Mirror both the edits and their original controls in the pelvis frame.
        order = [0,1,2,3,4,8,9,10,5,6,7,14,15,16,11,12,13]
        a = p[train][:,order].copy()
        offset = d[train][:,order].copy()
        a[:,:,0] *= -1
        offset[:,:,0] *= -1
        mirrored = encode(a,a+offset,l[train][:,order,0])
        rig_groups = data['group'][train]
        del p,d,l
    batches = []
    clips = ['mirrored_manny']
    def add(rows,g,s,i,j):
        keep = []
        for n,h in enumerate(keys(rows[:,:119])):
            if h not in seen:
                seen.add(h)
                keep.append(n)
        if not keep:
            return
        batches.append((rows[keep],np.broadcast_to(g,len(rows))[keep],np.full(len(keep),s,'u1'),
                        np.full(len(keep),len(clips)-1,'i4'),i[keep],j[keep]))
    add(mirrored,rig_groups,0,np.flatnonzero(train),np.full(len(mirrored),-1))
    for n,item in enumerate(choose(500),1):
        path = fetch(item,True)
        assert int(path.stem.split('_')[0]) not in (6,14,15)
        with np.load(path.with_suffix('.npz'),allow_pickle=False) as track:
            assert str(track['source'])==digest(path)
            clips.append(path.stem)
            for batch in pairs(track['xyz'],path.stem):
                add(*batch)
        if n%100==0:
            print(n,'clips sampled',flush=True)
    del seen
    r,g,s,ix,i,j = [np.concatenate(v) for v in zip(*batches)]
    del batches
    x = r[:,:119].reshape(-1,17,7)
    d = r[:,119:].reshape(-1,17,3)
    assert np.isfinite(r).all() and np.max(abs(scale(x[:,:,:3])-1))<1e-4
    assert np.array_equal(d*x[:,:,6:7],x[:,:,3:6])
    assert np.array_equal(x[s>0,:,6].sum(1),1+(g[s>0]==6).astype(int))
    gap = abs(i-j)
    assert np.all((gap[s==1]>=1)&(gap[s==1]<=12)) and np.all((gap[s==2]>=13)&(gap[s==2]<=24))
    used = [clips[t] for t in np.unique(ix[s>0])]
    info = dict(total=len(r),cmu_clips=len(used),cmu_subjects=len(set(k.split('_')[0] for k in used)),
                cmu_start_frames=len(np.unique(ix[s>0].astype('i8')*1000000+i[s>0])),
                counts={name:dict(zip(GROUPS,np.bincount(g[s==k],minlength=7).tolist()))
                        for k,name in enumerate(['mirrored_manny','cmu','cmu_long'])})
    out = HERE/'AutoPose12-v3-data.npz'
    tmp = out.with_suffix('.partial')
    with tmp.open('wb') as f:
        np.savez_compressed(f,start=x[:,:,:3],delta=d,lock=x[:,:,6].astype('u1'),source=s,
            split=np.zeros(len(r),'u1'),group=g.astype('u1'),clip_index=ix,clip_keys=clips,
            frame=i.astype('i4'),end_frame=j.astype('i4'),metadata=json.dumps(info))
    tmp.replace(out)
    info.update(bytes=out.stat().st_size,sha256=digest(out))
    write(out.with_suffix('.json'),info)
    print(json.dumps(info,indent=2))

if __name__=='__main__':
    build()
