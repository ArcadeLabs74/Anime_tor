"""Recover frame provenance, then derive backward differences for forward CMU tasks."""
from pathlib import Path
import numpy as np
import json
from more_data import HERE,CACHE,digest,write,scale
from dataset import tracks

def rotate(a,angle):
    b=a.copy()
    c,s=np.cos(angle)[:,None],np.sin(angle)[:,None]
    b[:,:,0]=a[:,:,0]*c+a[:,:,1]*s
    b[:,:,1]=a[:,:,1]*c-a[:,:,0]*s
    return b

def yaw(a):
    v=a[:,11]-a[:,14]
    return np.arctan2(v[:,1],v[:,0])

def recover(p,x,d):
    # Recreate the original frame-pair IDs. Accept only unique exact matches.
    i=np.arange(len(p))[:,None]
    j=i+np.r_[-24:0,1:25]
    u,v=np.where((j>=0)&(j<len(p)))
    t=j[u,v]
    theta=yaw(p[u])
    a=rotate(p[u],theta)
    b=rotate(p[t],theta)
    length=scale(a)[:,None,None]
    start=(a-a[:,:1])/length
    diff=(b-a)/length
    lookup={}
    for n,(q,r) in enumerate(zip(start,diff)):
        key=q.tobytes()+r.tobytes()
        lookup[key]=(u[n],t[n]) if key not in lookup else (-1,-1)
    return np.array([lookup.get(q.tobytes()+r.tobytes(),(-1,-1)) for q,r in zip(x,d)]).T

def build():
    table=[np.zeros((1,17,6),'f')]
    indices,gaps=[],[]
    offset=1
    old=tracks()
    metadata={}
    for pack in ['AutoPose12','AutoPose12-v3-data']:
        file=HERE/(pack+'.npz')
        assert digest(file)==json.loads(file.with_suffix('.json').read_text())['sha256']
        with np.load(file,allow_pickle=False) as data:
            s,split,ix,labels=[data[k] for k in ['source','split','clip_index','clip_keys']]
            x,d=data['start'],data['delta']
            frame,end=(data['frame'],data['end_frame']) if 'frame' in data else (None,None)
        index=np.zeros(len(s),'i4')
        gap=np.zeros(len(s),'u1')
        for k in np.unique(ix[s>0]):
            key=labels[k]
            rows=np.flatnonzero(ix==k)
            assert len(np.unique(split[rows]))==1
            if frame is None:
                p=old[key]
                i,j=recover(p,x[rows],d[rows])
            else:
                with np.load(CACHE/(key+'.npz'),allow_pickle=False) as z:
                    p=z['xyz']
                i,j=frame[rows],end[rows]
            keep=(i>=3)&(j>i)
            if not keep.any():
                continue
            rows,i,j=rows[keep],i[keep],j[keep]
            theta=yaw(p[i])
            a=rotate(p[i],theta)
            length=scale(a)[:,None,None]
            assert np.allclose((a-a[:,:1])/length,x[rows],atol=2e-6)
            assert np.allclose((rotate(p[j],theta)-a)/length,d[rows],atol=2e-6)
            assert np.all((j-i<=24)&((s[rows]==1)==(j-i<=12)))
            unique,inverse=np.unique(i,return_inverse=True)
            # Only starting and earlier frames contribute to the feature table.
            q=p[unique]
            hist=np.concatenate([rotate(q-p[unique-lag],yaw(q))/scale(q)[:,None,None]/lag
                                 for lag in (1,3)],axis=2)
            assert np.isfinite(hist).all()
            table.append(hist)
            index[rows]=offset+inverse
            gap[rows]=j-i
            offset+=len(unique)
        metadata[pack]={title:{name:int(((split==v)&(s==src)&(gap>0)).sum())
                               for src,name in [(1,'short'),(2,'long')]}
                        for v,title in enumerate(['train','val','test'])}
        print(pack,metadata[pack],flush=True)
        indices.append(index)
        gaps.append(gap)
    assert min(metadata['AutoPose12']['test'].values())>0
    dest=HERE/'AutoPose12-v4-history.npz'
    np.savez_compressed(dest,velocity=np.concatenate(table).astype('f2'),index=np.concatenate(indices),
                        horizon=np.concatenate(gaps))
    write(dest.with_suffix('.json'),dict(counts=metadata,bytes=dest.stat().st_size,sha256=digest(dest)))
if __name__=='__main__':
    build()
