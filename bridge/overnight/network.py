"""CPU residual MLP for free-joint displacement. Pinned targets pass through exactly."""
from pathlib import Path
import time
import numpy as np
from dataset import X,Y,N,SEED,GROUPS,JOINTS,save,write,digest

WIDTH = 256
HIDDEN = 4
BATCH = 256
EPOCHS = 36
# Increase sensitivity to the requested displacement, especially small hand drags.
GAIN = np.tile(np.array([1.,1.,1.,5.,5.,5.,1.],dtype='f'),N)


def initialize(seed=SEED):
    rng = np.random.default_rng(seed)
    params = {}
    for i in range(HIDDEN+1):
        a = X if i==0 else WIDTH
        b = WIDTH if i<HIDDEN else Y
        scale = (.05 if i==HIDDEN else .7)/np.sqrt(a)
        params[f'w{i}'] = (rng.normal(size=(a,b))*scale).astype('f')
        params[f'b{i}'] = np.zeros(b,'f')
    return params


def forward(x,p):
    values = [x*GAIN]
    activations = []
    for i in range(HIDDEN):
        act = np.tanh(values[-1]@p[f'w{i}']+p[f'b{i}'])
        activations.append(act)
        values.append(act if i==0 else act+values[-1])
    raw = values[-1]@p[f'w{HIDDEN}']+p[f'b{HIDDEN}']
    controls = x.reshape(-1,N,7)
    mask = np.repeat(controls[:,:,6],3,axis=1)
    target = controls[:,:,3:6].reshape(-1,Y)
    return raw*(1-mask)+target*mask,(values,activations,mask)


def gradients(rows,p,joint_weights=None):
    pred,(values,acts,mask) = forward(rows[:,:X],p)
    err = (pred-rows[:,X:])*(1-mask)
    grad = err/np.sqrt(err**2+.02**2)/len(rows)
    if joint_weights is not None:
        grad *= joint_weights
    out = {}
    for i in range(HIDDEN,-1,-1):
        delta = grad if i==HIDDEN else grad*(1-acts[i]**2)
        out[f'w{i}'] = values[i].T@delta
        out[f'b{i}'] = delta.sum(axis=0)
        if i:
            grad = delta@p[f'w{i}'].T + (grad if i<HIDDEN else 0)
    return out


def fit(folder,rows,epochs=EPOCHS,seed=SEED,stop_at=None,focus=None):
    key = folder/'checkpoint.npz'
    params = initialize(seed)
    avg = {k:np.zeros_like(v) for k,v in params.items()}
    var = {k:np.zeros_like(v) for k,v in params.items()}
    first = step = 0
    if key.exists():
        with np.load(key,allow_pickle=False) as f:
            first,step = int(f['epoch']),int(f['step'])
            for d,prefix in [(params,''),(avg,'m'),(var,'v')]:
                for k in d:
                    d[k][:] = f[prefix+k]
            if focus is not None:
                focus.restore(f,first)
        print('Restored epoch',first,flush=True)
    elapsed = 0
    for epoch in range(first,epochs):
        start = time.monotonic()
        if stop_at is not None and start+max(2,1.4*elapsed)>=stop_at:
            if epoch==0:
                raise RuntimeError('No time for the first epoch. Resume from the saved examples.')
            print('Stopped after epoch',epoch,'to allow time for validation and export.',flush=True)
            break
        epoch_rows = rows
        if focus is not None and epoch:
            epoch_rows = focus.augment(rows,params,seed+epoch)
        order = np.random.default_rng(seed+epoch).permutation(len(epoch_rows))
        rate = .0007*(.1+.9*(1+np.cos(np.pi*epoch/epochs))*.5)
        for offset in range(0,len(order),BATCH):
            grad = gradients(epoch_rows[order[offset:offset+BATCH]],params,
                             focus.weights if focus is not None else None)
            step += 1
            for k,v in params.items():
                g = grad[k]
                avg[k] *= .9
                avg[k] += .1*g
                var[k] *= .999
                var[k] += .001*g*g
                v -= rate*(avg[k]/(1-.9**step))/(np.sqrt(var[k]/(1-.999**step))+1e-8)
        if not all(np.isfinite(v).all() for v in params.values()):
            raise ArithmeticError('Nonfinite weights. Previous checkpoint retained.')
        selected = {} if focus is None else focus.select(params,epoch+1,len(epoch_rows)-len(rows))
        save(key,epoch=epoch+1,step=step,**params,**selected,**{'m'+k:v for k,v in avg.items()},
             **{'v'+k:v for k,v in var.items()})
        elapsed = time.monotonic()-start
        print(f'Epoch {epoch+1}/{epochs} · {len(epoch_rows):,} rows · {elapsed:.1f}s · '
              f'about {(epochs-epoch-1)*elapsed/60:.1f} min left',flush=True)
        del epoch_rows
    return params if focus is None else focus.finish(folder)


def export(folder,p):
    import onnx
    from onnx import TensorProto as T, helper as h, numpy_helper as nh
    import onnxruntime as ort
    params = dict(p,gain=GAIN,one=np.ones(1,'f'),
                  targets=np.array([7*j+i for j in range(N) for i in (3,4,5)],'int64'),
                  locks=np.repeat(np.arange(6,X,7,dtype='int64'),3))
    def op(kind,inputs,out,**kwargs):
        return h.make_node(kind,inputs,[out],**kwargs)
    nodes = [op('Mul',['pose','gain'],'scaled')]
    a = 'scaled'
    for i in range(HIDDEN+1):
        b = f'layer{i}'
        nodes.append(op('Gemm',[a,f'w{i}',f'b{i}'],b))
        if i==HIDDEN:
            break
        nodes.append(op('Tanh',[b],f'act{i}'))
        if i:
            nodes.append(op('Add',[a,f'act{i}'],f'sum{i}'))
        a = f'sum{i}' if i else f'act{i}'
    nodes.extend([op('Gather',['pose','locks'],'mask',axis=1),
                  op('Gather',['pose','targets'],'delta',axis=1),
                  op('Sub',['one','mask'],'free'),op('Mul',['free',b],'answer'),
                  op('Mul',['mask','delta'],'pinned'),op('Add',['answer','pinned'],'response')])
    graph = h.make_graph(nodes,'AutoPose17',[h.make_tensor_value_info('pose',T.FLOAT,[None,X])],
                         [h.make_tensor_value_info('response',T.FLOAT,[None,Y])],
                         [nh.from_array(v,k) for k,v in params.items()])
    model = h.make_model(graph,opset_imports=[h.make_opsetid('',17)],ir_version=9)
    onnx.checker.check_model(model)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    runtime = ort.InferenceSession(model.SerializeToString(),options,providers=['CPUExecutionProvider'])
    return model.SerializeToString(),runtime


def evaluate(p,runtime,rows,groups):
    x,y = rows[:,:X],rows[:,X:]
    pred = np.concatenate([forward(v,p)[0] for v in np.array_split(x,max(1,len(x)//512))])
    error = np.max(np.abs(pred-runtime.run(None,{'pose':x})[0]))
    if not error < 1e-5:
        raise ValueError('ONNX predictions disagree')
    free = (x[:,6::7]==0)
    def distances(d):
        return np.linalg.norm(d.reshape(-1,N,3),axis=2)
    if not np.allclose(pred.reshape(-1,N,3)[~free],x.reshape(-1,N,7)[:,:,3:6][~free],atol=1e-6):
        raise ValueError('Pin mismatch')
    errors,base = distances(pred-y),distances(y)
    def metric(idx):
        remaining = free[idx]
        e = errors[idx][remaining]
        return dict(examples=int(idx.sum()),mean=float(e.mean()),p95=float(np.percentile(e,95)),
                    hold_pose=float(base[idx][remaining].mean()))
    return dict(max_onnx_difference=float(error),all=metric(np.ones(len(rows),bool)),
                groups={name:metric(groups==i) for i,name in enumerate(GROUPS) if (groups==i).any()})


def publish(folder,params,tests,train_size):
    binary,runtime = export(folder,params)
    scores = {k:evaluate(params,runtime,rows,labels) for k,(rows,labels) in tests.items()}
    save(folder/'autopose17.npz',**params)
    tmp = folder/'model.tmp'
    tmp.write_bytes(binary)
    tmp.replace(folder/'autopose17.onnx')
    write(folder/'schema.json',dict(joints=JOINTS,input='pose [batch,119], per joint xyz, requested dxyz, lock',
          output='response [batch,51], per joint dxyz',units='left arm lengths, X left, Y back, Z up, pelvis origin'))
    report = dict(training_rows=train_size,tests=scores,units='left arm lengths, free joints only',
                  hashes={name:digest(folder/name) for name in ('autopose17.npz','autopose17.onnx','schema.json')})
    write(folder/'metrics.json',report)
    return report
