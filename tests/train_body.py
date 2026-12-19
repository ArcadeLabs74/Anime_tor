"""Train 13 coordinated reach outputs. Use participant-level held-out splits."""
import sys,json,hashlib
from pathlib import Path
import numpy as np

def mirror(x):
    y=x.copy()
    y[:,0]=1-x[:,0]
    for i in (6,12,18,24):
        y[:,i:i+6]=x[:,[i+3,i+4,i+5,i,i+1,i+2]]
    y[:,30:34]=x[:,[31,30,33,32]]
    y[:,3:30:3]*=-1
    y[:,34]*=-1
    # Rotations are axial vectors, reflected bend angles change sign.
    y[:,[38,39,41,42]]*=-1
    y[:,43:47]=-x[:,[44,43,46,45]]
    return y


def collect(folder):
    result={}
    audit={}
    seen=set()
    used=set()
    for path in sorted(folder.glob('mt??_??.npz'),key=lambda p:(p.stem[2:4] not in ('15','14'),p.name)):
        data=np.load(path,allow_pickle=False)
        sha=str(data['sha'])
        if sha in seen:
            raise ValueError('Duplicate clip')
        seen.add(sha)
        split='test' if path.stem[2:4] in ('15','14') else 'train'
        key=split+'_'+path.stem[2:]
        x=data['rows']
        assert x.shape[1]==47 and np.isfinite(x).all()
        count=len(x)
        if split=='train':
            x=np.concatenate((x,mirror(x)))
        keep=[]
        for i,row in enumerate(x):
            signature=hashlib.sha256(row[:34].round(5).tobytes()).digest()
            if signature not in used:
                keep.append(i)
                used.add(signature)
        result[key]=x[keep]
        audit[key]=dict(sha256=sha,frames=int(data['frames']),pairs=count,saved=len(keep))
    return result,audit


def inputs(x):
    norm=np.maximum(np.linalg.norm(x[:,3:6],axis=1,keepdims=True),.01)
    u=x.copy()
    u[:,1:3]=0
    u[:,3:6]/=norm
    return u,norm


def train(data, *, seed=112, live=None, full_epochs=0):
    # Keep the reference bank restricted to the original motion capture data.
    reference_count=len(data)
    if live is not None:
        if not len(live):
            raise ValueError('No accepted AutoPosing examples')
        data=np.concatenate([data,live])
    u,d=inputs(data[:,:34])
    target=data[:,34:]
    rng=np.random.default_rng(seed)
    w=rng.normal(0,.16,(34,48)).astype('f')
    b=np.zeros(48,'f')
    v=rng.normal(0,.06,(48,13)).astype('f')
    c=np.zeros(13,'f')
    params=(w,b,v,c)
    m=[np.zeros_like(p) for p in params]
    s=[np.zeros_like(p) for p in params]
    batches=(len(u)+255)//256
    steps=batches*full_epochs if full_epochs else 1800
    for step in range(1,steps+1):
        if full_epochs:
            offset=((step-1)%batches)*256
            if offset==0:
                order=rng.permutation(len(u))
            idx=order[offset:offset+256]
        elif live is None:
            idx=rng.integers(0,len(u),256)
        else:
            idx=np.r_[rng.integers(0,reference_count,192),rng.integers(reference_count,len(u),64)]
        x=u[idx]
        hidden=np.tanh(x@w+b)
        diff=(hidden@v+c)*d[idx]-target[idx]
        g=diff/np.sqrt(diff**2+.012**2)*d[idx]/len(idx)
        dh=(g@v.T)*(1-hidden**2)
        for i,(p,grad) in enumerate(zip(params,[x.T@dh,dh.sum(0),hidden.T@g,g.sum(0)])):
            grad+=.00008*p
            m[i]=.9*m[i]+.1*grad
            s[i]=.999*s[i]+.001*grad*grad
            p-=(.004 if step*1800<1400*steps else .001)*m[i]/(1-.9**step)/(np.sqrt(s[i]/(1-.999**step))+1e-8)
    anchors=u[rng.choice(reference_count,min(512,reference_count),replace=False),6:30]
    return dict(w=w,b=b,v=v,c=c,anchors=anchors)


def export(folder,weights):
    import onnx,onnxruntime as ort
    from onnx import helper as h,numpy_helper as nh,TensorProto as T
    np.savez_compressed(folder/'body.npz',**weights)
    params={k:a for k,a in weights.items() if k!='anchors'}
    nodes=[h.make_node('Gemm',['pose','w','b'],['h']),
           h.make_node('Tanh',['h'],['hidden']),
           h.make_node('Gemm',['hidden','v','c'],['response'])]
    graph=h.make_graph(nodes,'CoordinatedReach',[h.make_tensor_value_info('pose',T.FLOAT,[None,34])],
                       [h.make_tensor_value_info('response',T.FLOAT,[None,13])],
                       [nh.from_array(a,k) for k,a in params.items()])
    model=h.make_model(graph,opset_imports=[h.make_opsetid('',17)],ir_version=9)
    onnx.checker.check_model(model)
    onnx.save(model,folder/'body.onnx')
    return ort.InferenceSession(model.SerializeToString(),providers=['CPUExecutionProvider'])


if __name__=='__main__':
    source,out=map(Path,sys.argv[1:])
    out.mkdir(parents=True,exist_ok=False)
    if source.is_dir():
        sets,audit=collect(source)
        np.savez_compressed(out/'body-pairs.npz',**sets)
        (out/'body-sources.json').write_text(json.dumps(audit,indent=2))
    else:
        sets=dict(np.load(source,allow_pickle=False))
    train_rows=np.concatenate([v for k,v in sets.items() if k.startswith('train_')])
    weights=train(train_rows)
    runtime=export(out,weights)
    report={}
    for name,rows in sets.items():
        if len(rows)==0:
            continue
        x,d=inputs(rows[:,:34])
        y=rows[:,34:]
        actual=runtime.run(None,{'pose':x})[0]*d
        pred=(np.tanh(x@weights['w']+weights['b'])@weights['v']+weights['c'])*d
        error=float(abs(pred-actual).max())
        assert error<1e-5
        def mean(delta):
            return float(np.linalg.norm(delta,axis=1).mean())
        report[name]=dict(count=len(x),parity=error,geometry=mean(.35*rows[:,3:6]-y[:,:3]),
                          body=mean(pred[:,:3]-y[:,:3]),torso=mean(pred[:,3:6]-y[:,3:6]),
                          shoulder=mean(pred[:,6:9]-y[:,6:9]),bend_mae=float(abs(pred[:,9:]-y[:,9:]).mean()))
    (out/'body-metrics.json').write_text(json.dumps(report,indent=2))
    print('PASS',len(train_rows),'train',sum(len(v) for k,v in sets.items() if k.startswith('test_')),'test')
