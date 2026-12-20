# %% Setup
import sys, os, hashlib, json, subprocess, time, zipfile, shutil
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

USE_TPP = False  # Enable only for authorized use of the optional motion pack.
EPOCHS = 60
BATCH = 1024
RUN = 'specialists-v1'
SMOKE = os.environ.get('AP12_SMOKE') == '1'
if SMOKE:
    EPOCHS, BATCH = 2, 64
    folder = Path(os.environ['AP12_DATA'])
    out = Path(os.environ['AP12_TMP'])
else:
    from google.colab import drive
    drive.mount('/content/drive')
    folder = Path('/content/drive/MyDrive/AutoPose12')
    out = folder / (RUN + ('-tpp' if USE_TPP else '-main'))
    if not torch.cuda.is_available():
        raise RuntimeError('Select a GPU runtime and run again.')
try:
    import onnx, onnxruntime as ort
except ImportError:
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'onnx', 'onnxruntime'])
    import onnx, onnxruntime as ort
out.mkdir(exist_ok=True, parents=True)
device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
torch.manual_seed(812)
torch.set_float32_matmul_precision('high')
print(device, out)

# %% Check and load the local pose arrays
expected = __PACK_HASHES__
names = ['AutoPose12'] + (['TPP_optional'] if USE_TPP else [])
arrays = {k: [] for k in ('start','delta','lock','source','split','group')}
for name in names:
    path = folder / (name+'.npz')
    if not SMOKE:
        path = Path(shutil.copyfile(path, '/content/'+path.name))
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected[name], 'Wrong file or incomplete copy'
    with np.load(path, allow_pickle=False) as data:
        for key in arrays:
            arrays[key].append(data[key])
        if name == names[0]:
            meta = json.loads(str(data['metadata']))
            ref = {k[9:]:torch.from_numpy(data[k]).to(device) for k in data.files if k.startswith('baseline_')}
P,D,L,S,T,G = [torch.from_numpy(np.concatenate(v)).to(device) for v in arrays.values()]
del arrays
L = L.bool()
train, val, test = [torch.where(T==i)[0] for i in range(3)]
if SMOKE:
    train = train[torch.randperm(len(train),device=device)[:256]]
    val = val[:128]
    test = torch.cat([test[S[test]==i][:64] for i in range(3)])
print('Train, validation, test', len(train),len(val),len(test))
gain = torch.tensor([1,1,1,5,5,5,1.],device=device).repeat(17)

def inputs(p,d,l):
    return torch.cat((p,d*l.unsqueeze(-1),l.unsqueeze(-1).float()),2).flatten(1)

def pinned(x,y):
    c = x.reshape(-1,17,7)
    return torch.where(c[:,:,6:7]>.5,c[:,:,3:6],y)

def baseline(x):
    a = x*gain
    for i in range(4):
        h = (a@ref[f'w{i}']+ref[f'b{i}']).tanh()
        a = h if i==0 else h+a
    return pinned(x,(a@ref['w4']+ref['b4']).reshape(-1,17,3))

# %% Twelve connected pose regressors
def facing(p):
    side = p[:,11]-p[:,14]+p[:,5]-p[:,8]
    return F.normalize(torch.linalg.cross(side,p[:,3]-p[:,0]),dim=1,eps=1e-5)

def block(n, widths, m):
    layers = []
    for w in widths:
        layers.extend([nn.Linear(n,w), nn.SiLU()])
        n = w
    layers.append(nn.Linear(n,m))
    nn.init.zeros_(layers[-1].bias)
    return nn.Sequential(*layers)

class Pose12(nn.Module):
    def __init__(self):
        super().__init__()
        self.register_buffer('gain',gain.clone())
        self.direction = block(119,[200,100],3)
        self.wrists = block(122,[150,200,150,100],6)
        self.pelvis = block(128,[200,250,200,150],3)
        self.neck = block(128,[200,250,200,150],3)
        self.hips = block(134,[128,30,10],6)
        self.spine = block(134,[128,30,10],6)
        self.shoulders = block(146,[64,32],6)
        self.feet = block(146,[64,32],6)
        self.head = block(146,[64,32],3)
        self.knees = block(152,[64,32],6)
        self.elbows = block(152,[64,32],6)
        self.hands = block(158,[64,32],6)

    def solve(self,x):
        z = x*self.gain
        turn = self.direction(z)
        w = self.wrists(torch.cat([z,turn],1))
        z = torch.cat([z,turn,w],1)
        root,neck = self.pelvis(z),self.neck(z)
        z = torch.cat([z,root,neck],1)
        hips = self.hips(z)+root.repeat(1,2)
        spine = self.spine(z)+torch.cat([(2*root+neck)/3,(root+2*neck)/3],1)
        z = torch.cat([z,hips,spine],1)
        sh = self.shoulders(z)+neck.repeat(1,2)
        feet = self.feet(z)
        head = self.head(z)+neck
        knees = self.knees(torch.cat([z,feet],1))+(hips+feet)*.5
        elbows = self.elbows(torch.cat([z,sh],1))+(sh+w)*.5
        hands = self.hands(torch.cat([z,sh,elbows],1))+w
        arms = torch.stack([sh,elbows,hands],2).reshape(-1,2,3,3).transpose(2,3)
        legs = torch.stack([hips,knees,feet],2).reshape(-1,2,3,3).transpose(2,3)
        raw = torch.cat([root,spine,neck,head,arms.flatten(1),legs.flatten(1)],1)
        return raw.reshape(-1,17,3)/5,turn,w/5

    def forward(self,x):
        return pinned(x,self.solve(x)[0]).flatten(1)

parents = [0,1,2,3,3,5,6,3,8,9,0,11,12,0,14,15]
def lengths(p):
    return (p[:,1:]-p[:,parents]).norm(dim=-1)

def objective(model,p,d,l):
    x = inputs(p,d,l)
    raw,turn,w = model.solve(x)
    pred = pinned(x,raw)
    error = (pred-d).norm(dim=2)
    bone = (lengths(p+pred)-lengths(p+d)).abs().mean()
    aux = F.smooth_l1_loss(turn,facing(p+d)-facing(p),beta=.1)
    aux = aux + F.smooth_l1_loss(w,d[:,[7,10]].flatten(1),beta=.03)
    loss = F.smooth_l1_loss(raw,d,beta=.03) + .15*error.mean() + .12*bone + .08*aux
    return loss,error.detach().amax(1)

# %% Train and resume automatically
@torch.no_grad()
def evaluate(fn,ids):
    e,b = [],[]
    for i in ids.split(2048):
        y = fn(inputs(P[i],D[i],L[i])).reshape(-1,17,3)
        assert torch.equal(y[L[i]],D[i][L[i]])
        e.append((y-D[i]).norm(dim=-1))
        b.append((lengths(P[i]+y)-lengths(P[i]+D[i])).abs().mean(1))
    return torch.cat(e),torch.cat(b)

def save(name,state):
    tmp = out/(name+'.tmp')
    torch.save(state,tmp)
    tmp.replace(out/name)

def read(name):
    return torch.load(out/name,map_location=device,weights_only=True)

config = dict(packs=[expected[k] for k in names],epochs=EPOCHS,batch=BATCH,version=1,smoke=SMOKE)
net = Pose12().to(device)
opt = torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.0001)
best,history,replay = float('inf'),[],train[:0]
if (out/'last.pt').exists():
    state = read('last.pt')
    if state['config'] != config:
        raise ValueError('Configuration changed. Pick a fresh RUN name.')
    net.load_state_dict(state['model'])
    opt.load_state_dict(state['opt'])
    best,history,replay = state['best'],state['history'],state['replay']
    print('Resuming after epoch',len(history))
    del state
print('Parameters',sum(p.numel() for p in net.parameters()))
for epoch in range(len(history),EPOCHS):
    torch.manual_seed(812+epoch)
    net.train()
    t = time.monotonic()
    opt.param_groups[0]['lr'] = .00008+.00192*.5*(1+np.cos(np.pi*epoch/EPOCHS)).item()
    ids = torch.cat([train,replay])
    ids = ids[torch.randperm(len(ids),device=device)]
    hard = torch.zeros(len(P),device=device)
    for i in ids.split(BATCH):
        opt.zero_grad(set_to_none=True)
        loss,errors = objective(net,P[i],D[i],L[i])
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1.)
        opt.step()
        hard[i] = errors
    replay = train[hard[train].topk(len(train)//10).indices]
    net.eval()
    err,_ = evaluate(net,val)
    per_pose = err.sum(1)/(~L[val]).sum(1)
    scores = [per_pose[S[val]==k].mean() for k in S[val].unique()]
    score = torch.stack(scores).mean().item()
    if not np.isfinite(score):
        raise ArithmeticError('Nonfinite validation score')
    history.append(score)
    if score < best:
        best = score
        save('best.pt',dict(model=net.state_dict(),epoch=epoch+1,score=score,config=config))
    save('last.pt',dict(model=net.state_dict(),opt=opt.state_dict(),best=best,
                        history=history,replay=replay,config=config))
    print(f'{epoch+1}/{EPOCHS}  validation error {100*score:.3f}% of arm length  {time.monotonic()-t:.1f}s',flush=True)
    if SMOKE and os.environ.get('AP12_INTERRUPT') == '1':
        break

# %% Compare both networks on held-out tasks
saved = read('best.pt')
assert saved['config']==config
net.load_state_dict(saved['model'])
net.eval()
report = dict(best_epoch=saved['epoch'],validation=history,config=config)
for label,fn in [('previous',baseline),('new',net)]:
    e,b = evaluate(fn,test)
    metrics = {}
    for k in range(3):
        for group in [None,0,6]:
            mask = S[test]==k
            if group is not None:
                mask &= G[test]==group
            if not mask.any():
                continue
            free = ~L[test[mask]]
            dist = e[mask][free]
            key = meta['sources'][k]+'/'+('all' if group is None else meta['groups'][group])
            metrics[key] = dict(n=int(mask.sum()),mean_free_error=float(dist.mean()),
                free_within_02=float((dist<=.02).float().mean()),
                free_within_05=float((dist<=.05).float().mean()),
                whole_within_05=float((e[mask].amax(1)<=.05).float().mean()),
                mean_bone_error=float(b[mask].mean()))
            print(label,key,metrics[key])
    report[label] = metrics

# %% Verify and export a single ONNX graph
torch.set_float32_matmul_precision('highest')
sample = inputs(P[test[:32]],D[test[:32]],L[test[:32]]).cpu()
model = Pose12().cpu()
model.load_state_dict(net.state_dict())
model.eval()
work = Path('/content') if not SMOKE else out
file = work/'AutoPose12.onnx'
torch.onnx.export(model,sample[:2],str(file),opset_version=17,dynamo=False,
    input_names=['pose'],output_names=['response'],dynamic_axes={'pose':{0:'batch'},'response':{0:'batch'}})
onnx.checker.check_model(str(file))
session = ort.InferenceSession(str(file),providers=['CPUExecutionProvider'])
with torch.no_grad():
    for x in [sample[:1],sample]:
        result = session.run(None,{'pose':x.numpy()})[0]
        np.testing.assert_allclose(result,model(x).numpy(),atol=2e-5,rtol=1e-4)
        c = x.numpy().reshape(-1,17,7)
        pinned_rows = c[:,:,6]==1
        np.testing.assert_array_equal(result.reshape(-1,17,3)[pinned_rows],c[:,:,3:6][pinned_rows])
schema = dict(joints=meta['joints'],axes=meta['axes'],units=meta['units'],
    pose='float32 [B,119], 17 rows of starting XYZ relative to starting pelvis, requested XYZ displacement (zero for free joints), pin flag 0 or 1',
    response='float32 [B,51], add reshaped displacements times starting left arm length to original positions in the same coordinate system')
with zipfile.ZipFile(out/'AutoPose12-result.zip','w',zipfile.ZIP_DEFLATED) as bundle:
    bundle.write(file,file.name)
    bundle.write(out/'best.pt','best.pt')
    bundle.writestr('schema.json',json.dumps(schema,indent=2))
    bundle.writestr('report.json',json.dumps(report,indent=2))
print('Verified',out/'AutoPose12-result.zip')
