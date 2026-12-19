"""Train a bounded neural regressor and export identical CPU and ONNX weights."""
import sys,json
from pathlib import Path
import numpy as np
import onnx
from onnx import helper as h, numpy_helper as nh, TensorProto as T
import onnxruntime as ort

original=Path(__file__).resolve().parents[1]/'motion_tools'
folder=Path(sys.argv[2]) if len(sys.argv)>2 else Path(sys.argv[1]).with_suffix('.model')
data=np.load(sys.argv[1],allow_pickle=False)
if 'Vault' in data.files:
    train=np.concatenate([data[k] for k in data.files if k!='Vault'])
    tests={'Vault':data['Vault']}
else:
    if not all(k.startswith(('train_','test_')) for k in data.files):
        raise ValueError('Expected explicit train and test partitions')
    train=np.concatenate([data[k] for k in data.files if k.startswith('train_')])
    tests={k:data[k] for k in data.files if k.startswith('test_')}
if not tests or any(a.ndim!=2 or a.shape[1]!=37 or not len(a) or not np.isfinite(a).all()
                    for a in (train,*tests.values())):
    raise ValueError('Expected finite nonempty 37-column train and test sets')
folder.mkdir(parents=True,exist_ok=False)
report={}
x,y=train[:,:34],train[:,34:]
rng=np.random.default_rng(11)
w=rng.normal(0,.14,(34,24))
w[1:3]=0
b=np.zeros(24)
v=rng.normal(0,.12,(24,3))
c=np.zeros(3)
params=[w,b,v,c]
m=[np.zeros_like(p) for p in params]
s=[np.zeros_like(p) for p in params]
for i in range(1,401):
    hidden=np.tanh(x@w+b)
    gain=1/(1+np.exp(-(hidden@v+c)))
    residual=gain*x[:,3:6]-y
    # Smooth absolute loss keeps large unrelated body motion from dominating.
    g=residual/np.sqrt(residual**2+.02**2)*x[:,3:6]*gain*(1-gain)/len(x)
    dh=(g@v.T)*(1-hidden**2)
    for j,(p,grad) in enumerate(zip(params,[x.T@dh,dh.sum(0),hidden.T@g,g.sum(0)])):
        grad+=.00015*p
        m[j]=.9*m[j]+.1*grad
        s[j]=.999*s[j]+.001*grad**2
        p-=.01*m[j]/(1-.9**i)/(np.sqrt(s[j]/(1-.999**i))+1e-8)
    w[1:3]=0
w,b,v,c=[p.astype('f') for p in params]
np.savez(folder/'reach.npz',w=w,b=b,v=v,c=c)
constants=dict(w=w,b=b,v=v,c=c,indices=np.array([3,4,5],dtype='int64'))
nodes=[h.make_node('Gemm',['pose','w','b'],['h']),
       h.make_node('Tanh',['h'],['hidden']),
       h.make_node('Gemm',['hidden','v','c'],['logits']),
       h.make_node('Sigmoid',['logits'],['gain']),
       h.make_node('Gather',['pose','indices'],['delta'],axis=1),
       h.make_node('Mul',['gain','delta'],['shift'])]
def tensor(name,n):
    return h.make_tensor_value_info(name,T.FLOAT,[1,n])
graph=h.make_graph(nodes,'ZeroPointReach',[tensor('pose',34)],[tensor('shift',3)],
                   [nh.from_array(a,k) for k,a in constants.items()])
model=h.make_model(graph,opset_imports=[h.make_opsetid('',17)],ir_version=9)
onnx.checker.check_model(model)
onnx.save(model,folder/'reach.onnx')
session=ort.InferenceSession(model.SerializeToString(),providers=['CPUExecutionProvider'])
prev=np.load(original/'reach.npz',allow_pickle=False)
for name,rows in [('train',train),*tests.items()]:
    x,y=rows[:,:34],rows[:,34:]
    prediction=x[:,3:6]/(1+np.exp(-(np.tanh(x@w+b)@v+c)))
    actual=np.vstack([session.run(None,{'pose':a[None,:]})[0] for a in x])
    error=np.abs(prediction-actual).max()
    assert error<1e-6
    print(name,len(rows),'ONNX max discrepancy',error)
    old=x[:,3:6]/(1+np.exp(-(np.tanh(x@prev['w']+prev['b'])@prev['v']+prev['c'])))
    report[name]=dict(count=len(rows),max_backend_error=float(error))
    for method,val in [('geometry',.35*x[:,3:6]),('previous',old),('candidate',prediction)]:
        distance=float(np.linalg.norm(val-y,axis=1).mean())
        report[name][method]=distance
        print(method,'mean normalized distance',distance)
(folder/'metrics.json').write_text(json.dumps(report,indent=2))
