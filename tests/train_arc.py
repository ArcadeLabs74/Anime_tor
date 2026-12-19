"""Fit and benchmark cubic interpolation residuals. Input is a folder or track archive."""
import sys,json
from pathlib import Path
import numpy as np
import onnx,onnxruntime as ort
from onnx import helper as h,numpy_helper as nh,TensorProto as T
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'motion_tools'))
from arc import features,bounded,basis

source,out=map(Path,sys.argv[1:])
out.mkdir(parents=True,exist_ok=False)
if source.is_dir():
    tracks={}
    inventory={}
    for path in sorted(source.glob('mt??_??.npz')):
        d=np.load(path,allow_pickle=False)
        name=path.stem[2:]
        tracks[name]=d['xyz']
        inventory[name]=dict(sha=str(d['sha']),frames=len(d['xyz']))
    assert len(set(v['sha'] for v in inventory.values()))==len(tracks)
    np.savez_compressed(out/'arc-tracks.npz',**tracks)
    (out/'arc-sources.json').write_text(json.dumps(inventory,indent=2))
else:
    tracks=dict(np.load(source,allow_pickle=False))
durations=(6,9,12,18,24)


def windows(clip,span,stride):
    idx=np.arange(0,len(clip)-span,stride)
    seq=clip[idx[:,None]+np.arange(span+1)]
    a,b=seq[:,0],seq[:,-1]
    t=np.arange(1,span,dtype='f')/span
    basis_matrix=np.stack(basis(t),axis=-1)
    delta=b-a
    linear=a[:,None]+t[:,None,None]*delta[:,None]
    diff=seq[:,1:-1]-linear
    return features(a,b,span/30),delta,diff,basis_matrix


def test(name):
    return name[:2] in ('14','15')


samples=[]
for name,track in tracks.items():
    if test(name):
        continue
    for length in durations:
        x,delta,diff,mat=windows(track,length,3)
        target=np.einsum('ij,njkd->nkid',np.linalg.pinv(mat),diff)
        target[:,2::2,:,0]*=-1
        valid=(np.linalg.norm(delta,axis=-1)>.015)&(np.linalg.norm(delta,axis=-1)<1.8)
        samples.append(np.concatenate((x,target.reshape(*x.shape[:2],6)),axis=-1)[valid])
data=np.concatenate(samples)
assert np.isfinite(data).all() and len(data)>1000
rng=np.random.default_rng(120)
w=rng.normal(0,.23,(13,48)).astype('f')
b=np.zeros(48,'f')
v=rng.normal(0,.05,(48,6)).astype('f')
c=np.zeros(6,'f')
params=(w,b,v,c)
m=[np.zeros_like(p) for p in params]
s=[np.zeros_like(p) for p in params]
for i in range(1,3001):
    batch=data[rng.integers(0,len(data),384)]
    x,y=batch[:,:13],batch[:,13:]
    layer=np.tanh(x@w+b)
    err=layer@v+c-y
    g=err/np.sqrt(err**2+.015**2)/len(x)
    dh=(g@v.T)*(1-layer**2)
    for j,(p,grad) in enumerate(zip(params,(x.T@dh,dh.sum(0),layer.T@g,g.sum(0)))):
        grad+=.00008*p
        m[j]=.9*m[j]+.1*grad
        s[j]=.999*s[j]+.001*grad*grad
        p-=(.004 if i<2200 else .0007)*m[j]/(1-.9**i)/(np.sqrt(s[j]/(1-.999**i))+1e-8)
weights=dict(w=w,b=b,v=v,c=c)
np.savez_compressed(out/'arc.npz',**weights)
graph=h.make_graph([h.make_node('Gemm',['features','w','b'],['h']),
                    h.make_node('Tanh',['h'],['hidden']),
                    h.make_node('Gemm',['hidden','v','c'],['arc'])],
                    'MotionArc',[h.make_tensor_value_info('features',T.FLOAT,[None,13])],
                    [h.make_tensor_value_info('arc',T.FLOAT,[None,6])],
                    [nh.from_array(a,k) for k,a in weights.items()])
model=h.make_model(graph,opset_imports=[h.make_opsetid('',17)],ir_version=9)
onnx.checker.check_model(model)
onnx.save(model,out/'arc.onnx')
rt=ort.InferenceSession(model.SerializeToString(),providers=['CPUExecutionProvider'])
report={'training_joint_windows':len(data),'tests':{}}
worst=0.
for name,track in tracks.items():
    if not test(name):
        continue
    metrics={}
    for length in durations:
        x,delta,diff,mat=windows(track,length,3)
        y=np.tanh(x@w+b)@v+c
        check=rt.run(None,{'features':x.reshape(-1,13)})[0].reshape(y.shape)
        worst=max(worst,float(np.max(abs(check-y))))
        coeff=bounded(y,delta)
        residual=np.einsum('ji,nkid->njkd',mat,coeff)
        t=np.arange(1,length,dtype='f')/length
        eased=(t*t*(3-2*t)-t)[:,None,None]*delta[:,None]
        metrics[length]={'windows':len(x)}
        for method,change in [('linear',0.),('ease',eased),('learned',residual)]:
            metrics[length][method]=float(np.linalg.norm(diff-change,axis=-1).mean())
    report['tests'][name]=metrics
report['parity']=worst
assert worst<.00001
(out/'arc-metrics.json').write_text(json.dumps(report,indent=2))
print('PASS',len(data),worst)
