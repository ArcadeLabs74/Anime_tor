# %% Verify history and cache frozen V2 predictions
import copy
history_file = folder/'AutoPose12-v4-history.npz'
assert hashlib.sha256(history_file.read_bytes()).hexdigest()==history_hash
with np.load(history_file,allow_pickle=False) as z:
    H = torch.from_numpy(z['horizon']).to(device).float()
    IX = torch.from_numpy(z['index']).to(device).long()
    V = torch.from_numpy(z['velocity']).to(device).float()
assert len(P)==len(H)==len(IX) and torch.equal(IX>0,H>0)
assert ((H==0)|((H<=12)&(S==1))|((H>12)&(H<=24)&(S==2))).all()
assert torch.isfinite(V).all()
if SMOKE:
    def small(ids):
        return torch.cat([ids[(S[ids]==k)&((H[ids]>0)==flag)][:48]
                          for k in (1,2) for flag in (False,True)])
    train,val,test = map(small,(train,val,test))

def context(i):
    return torch.cat([V[IX[i]].flatten(1),H[i,None]],1)

def original(model,x):
    prior = model.prior(x)
    return pinned(x,prior+model.strength*model.solve(x,prior)[0])

# The test inputs are only evaluated after all checkpoints have been selected.
cache = torch.zeros_like(D)
@torch.no_grad()
def cache_prior(ids):
    for i in ids[S[ids]>0].split(2048):
        x = inputs(P[i],D[i],L[i])
        cache[i] = original(v2,x)
cache_prior(torch.cat([train,val]))
for k in [1,2]:
    print(meta['sources'][k], 'train, validation, test (all / with history)',
          [(int((S[i]==k).sum()),int(((S[i]==k)&(H[i]>0)).sum())) for i in [train,val,test]])

# %% Joint transformer
class AttentionBlock(nn.Module):
    def __init__(self,width=96):
        super().__init__()
        self.norm = nn.LayerNorm(width)
        self.qkv = nn.Linear(width,width*3)
        self.out = nn.Linear(width,width)
        self.ff = nn.Sequential(nn.LayerNorm(width),nn.Linear(width,192),nn.GELU(),
                                nn.Dropout(.05),nn.Linear(192,width))
    def forward(self,z):
        q,k,v = self.qkv(self.norm(z)).reshape(-1,17,3,4,24).permute(2,0,3,1,4).unbind(0)
        weights = ((q@k.transpose(-1,-2))*(24**-.5)).softmax(-1)
        z = z+self.out((weights@v).transpose(1,2).reshape(-1,17,96))
        return z+self.ff(z)

class Correction(nn.Module):
    def __init__(self):
        super().__init__()
        self.embed = nn.Linear(17,96)
        self.joints = nn.Parameter(torch.randn(1,17,96)*.08)
        self.layers = nn.Sequential(*[AttentionBlock() for _ in range(3)])
        self.pos = nn.Sequential(nn.LayerNorm(96),nn.Linear(96,3))
        self.past = nn.Linear(10,96,bias=False)
        self.blend = nn.Linear(96,1,bias=False)
        for layer in [self.pos[-1],self.past,self.blend]:
            nn.init.zeros_(layer.weight)
        nn.init.zeros_(self.pos[-1].bias)

    def forward(self,x,base,hist=None):
        c = x.reshape(-1,17,7)
        p,request,lock = c[:,:,:3],c[:,:,3:6],c[:,:,6:]
        avg = request.sum(1,keepdim=True)/lock.sum(1,keepdim=True).clamp_min(1.)
        amp = request.norm(dim=2,keepdim=True).amax(1,keepdim=True)
        anchor = avg.expand_as(p)
        z = self.embed(torch.cat([p,request*5,lock,base*5,anchor*5,
                     (p-p[:,[0]+parents]),amp.expand_as(lock)*5],2))+self.joints
        if hist is not None:
            vel = hist[:,:102].reshape(-1,17,6)
            horizon = hist[:,102:].reshape(-1,1,1)
            estimate = (vel[:,:,:3]*horizon).clamp(-1.,1.)
            z = z+self.past(torch.cat([vel*20,estimate*3,horizon.expand_as(lock)/24],2))
        z = self.layers(z)
        offset = self.pos(z)*.12
        if hist is not None:
            offset = offset+self.blend(z).tanh()*(estimate-base)
        return project(x,pinned(x,base+offset))

def predict(net,i,temporal):
    x = inputs(P[i],D[i],L[i])
    return net(x,cache[i],context(i) if temporal else None)

def objective4(net,i,temporal):
    y = predict(net,i,temporal)
    err = (y-D[i]).norm(dim=2)
    penalty = err+.05*torch.sigmoid((err-.05)/.012)
    bone = (lengths(P[i]+y)-lengths(P[i]+D[i])).abs().mean()
    return ((penalty*(~L[i])).sum(1)/(~L[i]).sum(1)).mean()+.1*bone

@torch.no_grad()
def metrics(net,ids,temporal,details=False):
    net.eval()
    errors = []
    for i in ids.split(1024):
        y = predict(net,i,temporal)
        if not torch.equal(y[L[i]],D[i][L[i]]):
            raise ValueError('Pinned joints changed')
        errors.append((y-D[i]).norm(dim=2))
    e = torch.cat(errors)
    if not torch.isfinite(e).all():
        raise ArithmeticError('Invalid prediction')
    def summarize(mask):
        free = e[mask][~L[ids[mask]]]
        return dict(n=int(mask.sum()),free_within_05=float((free<=.05).float().mean()),
                    mean_free_error=float(free.mean()),whole_within_05=float((e[mask].amax(1)<=.05).float().mean()))
    m = summarize(torch.ones_like(ids,dtype=torch.bool))
    if details:
        m['groups'] = {name:summarize(G[ids]==k) for k,name in enumerate(meta['groups'])
                       if (G[ids]==k).any()}
    return m

# %% Select each checkpoint independently
v2hash = hashlib.sha256(v2file.read_bytes()).hexdigest()
def subset(ids,k,temporal):
    rows = ids[S[ids]==k]
    return rows[H[rows]>0] if temporal else rows

def fit(k,temporal,seed_net=None):
    name = ('short' if k==1 else 'long')+('-history' if temporal else '')
    torch.manual_seed(100+k+10*int(temporal))
    net = Correction().to(device) if seed_net is None else copy.deepcopy(seed_net)
    if not temporal:
        net.past.requires_grad_(False)
        net.blend.requires_grad_(False)
    else:
        net.requires_grad_(True)
    epochs = 2 if SMOKE else EPOCHS
    tr,va = [subset(ids,k,temporal) for ids in (train,val)]
    config = dict(mode=name,version=4,packs=expected,history=history_hash,v2=v2hash,
                  epochs=epochs,batch=BATCH,patience=PATIENCE,smoke=SMOKE)
    last = name+'-last.pt'
    opt = torch.optim.AdamW(net.parameters(),lr=.00025,weight_decay=.002)
    if (out/last).exists():
        st = read(last)
        if st['config']!=config:
            raise ValueError('Changed settings. Use another RUN folder.')
        net.load_state_dict(st['model'])
        opt.load_state_dict(st['opt'])
        curve,best,last_peak,peak = st['curve'],st['best'],st['last_peak'],st['peak']
        print(name,'resuming after',len(curve)-1)
        del st
    else:
        initial = metrics(net,va,temporal)
        best = dict(epoch=0,metrics=initial,model=copy.deepcopy(net.state_dict()))
        # The temporal fallback is the better of the single-frame model and V2 on this subset.
        if temporal:
            zero = Correction().to(device)
            m = metrics(zero,va,False)
            if m['free_within_05']>initial['free_within_05']:
                best = dict(epoch=0,metrics=m,model=copy.deepcopy(zero.state_dict()))
                net.load_state_dict(best['model'])
        curve = [best['metrics']]
        peak,last_peak = -1.,0
    print(name,'validation fallback',curve[0])
    for epoch in range(len(curve),epochs+1):
        stale = epoch-1-last_peak
        if stale>=PATIENCE:
            break
        torch.manual_seed(15000*k+epoch+1000*int(temporal))
        net.train()
        opt.param_groups[0]['lr'] = (.00018 if temporal else .0003)*(.5**(stale//3))
        order = tr[torch.randperm(len(tr),device=device)]
        for i in order.split(BATCH):
            opt.zero_grad(set_to_none=True)
            loss = objective4(net,i,temporal)
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
            opt.step()
        m = metrics(net,va,temporal)
        curve.append(m)
        score = m['free_within_05']
        # Patience follows the new learner, independently from the deployment fallback.
        if score>peak:
            peak,last_peak = score,epoch
        if score>best['metrics']['free_within_05']:
            best = dict(epoch=epoch,metrics=m,model=copy.deepcopy(net.state_dict()))
        save(last,dict(config=config,model=net.state_dict(),opt=opt.state_dict(),
                       curve=curve,best=best,peak=peak,last_peak=last_peak))
        print(f'{name} {epoch}/{epochs}  validation {score:.2%}  selected epoch {best["epoch"]}',flush=True)
        if SMOKE and os.environ.get('AP12_INTERRUPT')=='1':
            break
    net.load_state_dict(best['model'])
    save(name+'-best.pt',dict(**best,config=config))
    return net.eval(),dict(config=config,curve=curve,selected=best['epoch'])

# %% Train single-frame specialists
nets,summary = {},{}
for k,name in [(1,'short'),(2,'long')]:
    nets[name],summary[name] = fit(k,False)

# %% Train specialists with earlier frames
for k,name in [(1,'short'),(2,'long')]:
    nets[name+'-history'],summary[name+'-history'] = fit(k,True,nets[name])

# %% Compare original and temporal benchmarks
cache_prior(test)
zero = Correction().to(device).eval()
report = dict(training=summary,results={})
for k,name in [(1,'short'),(2,'long')]:
    for temporal in (False,True):
        key = name+('-history' if temporal else '')
        ids = subset(test,k,temporal)
        variants = [('V2',zero,False),('single',nets[name],False)]
        if temporal:
            variants.append(('history',nets[key],True))
        result = {label:metrics(net,ids,flag,True) for label,net,flag in variants}
        report['results'][key] = result
        print(key,len(ids),'examples', {n:f"{m['free_within_05']:.2%}" for n,m in result.items()})
        for g in result['V2']['groups']:
            print(' ',g,{n:f"{m['groups'][g]['free_within_05']:.2%}" for n,m in result.items()})

# %% Export and verify four ONNX graphs
class Export(nn.Module):
    def __init__(self,correction):
        super().__init__()
        self.v2 = copy.deepcopy(v2).cpu()
        self.model = copy.deepcopy(correction).cpu()
    def forward(self,x,hist=None):
        return self.model(x,original(self.v2,x),hist).flatten(1)

work = Path('/content') if not SMOKE else out
for name,net in nets.items():
    temporal = name.endswith('-history')
    ids = subset(test,1 if name.startswith('short') else 2,temporal)[:32]
    args = (inputs(P[ids],D[ids],L[ids]).cpu(),)
    fields = ['pose']
    if temporal:
        args += (context(ids).cpu(),)
        fields.append('history')
    model = Export(net).eval()
    file = work/(name+'.onnx')
    torch.onnx.export(model,args if temporal else (args[0],),str(file),opset_version=17,dynamo=False,
                      input_names=fields,output_names=['response'],
                      dynamic_axes={key:{0:'batch'} for key in fields+['response']})
    onnx.checker.check_model(str(file))
    session = ort.InferenceSession(str(file),providers=['CPUExecutionProvider'])
    with torch.no_grad():
        for n in [1,len(ids)]:
            a = tuple(t[:n] for t in args)
            y = session.run(None,{key:t.numpy() for key,t in zip(fields,a)})[0]
            np.testing.assert_allclose(y,model(*a).numpy(),atol=4e-5,rtol=2e-4)
            np.testing.assert_allclose(y,predict(net,ids[:n],temporal).flatten(1).cpu().numpy(),atol=1e-4,rtol=3e-4)
            c = a[0].numpy().reshape(-1,17,7)
            locked = c[:,:,6]==1
            np.testing.assert_array_equal(y.reshape(-1,17,3)[locked],c[:,:,3:6][locked])
    print('Verified',name)
    del session

schema = dict(joints=meta['joints'],axes=meta['axes'],units=meta['units'],
    pose='float32 [B,119]. Each joint has starting XYZ relative to the initial pelvis, pinned displacement XYZ or zeros, and 0/1 pin flag. Rotate all coordinates into the initial hip-aligned frame.',
    history='Only for -history graphs. float32 [B,103]. For each joint concatenate (p0-p[-1]) and (p0-p[-3])/3, in the same frame and arm units including root travel. Append the positive number of 30 Hz steps ahead.',
    response='float32 [B,51] joint displacements in initial left arm lengths',
    selection='Choose short for 1–12 frames or long for 13–24 frames. Use -history only for forward playback with previous frames available. Continue using V3 controls.onnx for static editing.')
with zipfile.ZipFile(out/'AutoPose12-v4-result.zip','w',zipfile.ZIP_DEFLATED) as bundle:
    for name in nets:
        bundle.write(work/(name+'.onnx'),name+'.onnx')
        bundle.write(out/(name+'-best.pt'),name+'-best.pt')
    bundle.writestr('report.json',json.dumps(report,indent=2))
    bundle.writestr('schema.json',json.dumps(schema,indent=2))
print('Verified',out/'AutoPose12-v4-result.zip')
