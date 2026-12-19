"""Shared 17-point representation and deterministic synthetic controller masks for CMU."""
from pathlib import Path
import hashlib
import json
import os
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT/'training-data/overnight'
JOINTS = ('pelvis','spine_02','spine_04','neck_01','head',
          'upperarm_l','lowerarm_l','hand_l','upperarm_r','lowerarm_r','hand_r',
          'thigh_l','calf_l','foot_l','thigh_r','calf_r','foot_r')
CMU = ('Hips','LowerBack','Spine','Neck','Head',
       'LeftArm','LeftForeArm','LeftHand','RightArm','RightForeArm','RightHand',
       'LeftUpLeg','LeftLeg','LeftFoot','RightUpLeg','RightLeg','RightFoot')
GROUPS = {'hands':[7,10], 'feet':[13,16], 'pelvis':[0], 'head':[4,3],
          'spine':[1,2], 'elbows_knees':[6,9,12,15], 'multiple':[7,10,13,16,0,4]}
MIX = (20,20,15,10,10,10,15)
N = len(JOINTS)
X,Y = 7*N,3*N
SEED = 62591


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, **data):
    temp = path.with_suffix('.partial')
    with temp.open('wb') as stream:
        np.savez(stream,**data)
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(path)


def write(path, obj):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,indent=2)+'\n')
    tmp.replace(path)


def scale(points):
    return (np.linalg.norm(points[...,5,:]-points[...,6,:],axis=-1)+
            np.linalg.norm(points[...,6,:]-points[...,7,:],axis=-1))


def encode(start, end, locked):
    """All arrays have a batch dimension. Inputs use pelvis-relative, Z-up coordinates."""
    length = scale(start)[:,None,None]
    if np.any(length < 1e-6):
        raise ValueError('Degenerate skeleton')
    pos = (start-start[:,0:1])/length
    shift = (end-start)/length
    x = np.concatenate([pos,shift*locked[...,None],locked[...,None]],axis=-1)
    rows = np.concatenate([x.reshape(len(x),X),shift.reshape(len(x),Y)],axis=1).astype('f')
    if not np.isfinite(rows).all():
        raise ValueError('Nonfinite motion')
    return rows


def tracks():
    expected = {k.split('_',1)[1]:v['sha256'] for k,v in
                json.loads((ROOT/'evidence/body-sources.json').read_text()).items()}
    expected.update({k:v['sha256'] for k,v in
                     json.loads((ROOT/'motion-library/sources.json').read_text()).items()})
    result = {}
    for k,sha in sorted(expected.items()):
        with np.load(DATA/'tracks'/(k+'.npz'),allow_pickle=False) as f:
            if str(f['source'])!=sha:
                raise ValueError('Source changed '+k)
            points = f['xyz'][:,[list(f['names']).index(j) for j in CMU]].copy()
        # Coincident BVH spine pivots are replaced with two chest landmarks.
        chest = (points[:,5]+points[:,8])*.5
        points[:,1] = .65*points[:,0]+.35*chest
        points[:,2] = .15*points[:,0]+.85*chest
        result[k] = points
    return result


def pairs(clips, count, seed):
    rng = np.random.default_rng(seed)
    starts, ends, ids = [],[],[]
    for k,pose in clips.items():
        i = np.arange(len(pose))[:,None]
        j = i+np.r_[-12:0,1:13]
        a,b = np.where((j>=0)&(j<len(pose)))
        starts.append(pose[a])
        ends.append(pose[j[a,b]])
        ids.extend([k]*len(a))
    a,b = np.concatenate(starts),np.concatenate(ends)
    # Use the same starting yaw for both poses, retaining relative rotation.
    lateral = a[:,11]-a[:,14]
    yaw = np.arctan2(lateral[:,1],lateral[:,0])[:,None]
    for pose in (a,b):
        xx,yy = pose[:,:,0].copy(),pose[:,:,1].copy()
        pose[:,:,0] = xx*np.cos(yaw)+yy*np.sin(yaw)
        pose[:,:,1] = yy*np.cos(yaw)-xx*np.sin(yaw)
    movement = np.linalg.norm(b-a,axis=2)/scale(a)[:,None]
    valid = (movement.max(axis=1)<.95)
    result, labels, sources = [],[],[]
    for g,(group,eligible) in enumerate(GROUPS.items()):
        wanted = count*MIX[g]//100
        ok = valid & (movement[:,eligible].max(axis=1)>.02)
        idx = rng.choice(np.flatnonzero(ok),wanted,replace=False)
        lock = np.zeros((wanted,N),dtype=bool)
        choices = movement[idx][:,eligible]>.02
        ranks = rng.random(choices.shape)+choices
        chosen = np.argsort(-ranks,axis=1)[:,:2 if group=='multiple' else 1]
        lock[np.arange(wanted)[:,None],np.array(eligible)[chosen]] = True
        result.append(encode(a[idx],b[idx],lock))
        labels.extend([g]*wanted)
        sources.extend(np.array(ids)[idx])
    return dict(rows=np.concatenate(result),group=np.array(labels,dtype='u1'),clip=np.array(sources))


def prepare():
    data = tracks()
    info = {}
    for split,count in [('train',100000),('test',5000)]:
        clips = {k:v for k,v in data.items() if (k.split('_')[0] in ('14','15'))==(split=='test')}
        values = pairs(clips,count,SEED+int(split=='test'))
        path = DATA/(split+'.npz')
        save(path,**values)
        info[split] = dict(count=count,sha256=digest(path),
                           clips={k:int((values['clip']==k).sum()) for k in clips})
        if min(info[split]['clips'].values())==0:
            raise ValueError('Unused clip')
        print(split,info[split],flush=True)
    write(DATA/'manifest.json',info)


if __name__=='__main__':
    prepare()
