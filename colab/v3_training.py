# %% Two separate modes
import copy
v2file = folder/'specialists-v2-main'/'best.pt'
if not v2file.exists():
    raise FileNotFoundError(f'Keep the completed V2 best.pt at {v2file}')
prior_state = torch.load(v2file,map_location=device,weights_only=True)
assert prior_state['config']['version']==2 and prior_state['config']['packs']==[expected['AutoPose12']]
v2 = Pose12().to(device)
v2.load_state_dict(prior_state['model'])
v2.eval()
v2.requires_grad_(False)
print('Loaded V2 epoch',prior_state['epoch'])
del prior_state

class Motion(nn.Module):
    """Predict translation and joint residuals from only visible controls."""
    def __init__(self):
        super().__init__()
        self.embed = nn.Sequential(nn.Linear(119+51+4,384),nn.SiLU())
        self.blocks = nn.ModuleList([nn.Sequential(nn.LayerNorm(384),nn.Linear(384,512),
            nn.SiLU(),nn.Dropout(.06),nn.Linear(512,384)) for _ in range(4)])
        self.head = nn.Linear(384,54)
        nn.init.zeros_(self.head.bias)
        nn.init.normal_(self.head.weight,std=.001)
        self.register_buffer('gain',gain.clone())
    def raw(self,x):
        c = x.reshape(-1,17,7)
        pins = c[:,:,6:7]
        avg = c[:,:,3:6].sum(1)/pins.sum(1).clamp_min(1.)
        # Inputs relative to the average requested translation.
        rel = ((c[:,:,3:6]-avg[:,None])*pins).flatten(1)
        amp = c[:,:,3:6].norm(dim=-1).amax(1,keepdim=True)
        z = self.embed(torch.cat([x*self.gain,rel*5,avg*5,amp*5],1))
        for layer in self.blocks:
            z = z+layer(z)
        y = self.head(z)
        delta = avg[:,None]*.5 + (amp[:,None]+.05)*(y[:,:3,None].transpose(1,2)+y[:,3:].reshape(-1,17,3))
        return pinned(x,delta)
    def forward(self,x):
        return project(x,self.raw(x)).flatten(1)

def motion_loss(net,i):
    p,d,l = P[i],D[i],L[i]
    x = inputs(p,d,l)
    pred = net.raw(x)
    error = (pred-d).norm(dim=-1)
    # Smooth approximation of joint error, plus attention near the 5% boundary.
    penalty = error+.04*torch.sigmoid((error-.05)/.014)
    dist = (penalty*(~l)).sum(1)/(~l).sum(1)
    bones = (lengths(p+pred)-lengths(p+d)).abs().mean(1)
    return (dist+.15*bones+.07*error.amax(1)).mean()

def control_loss(net,i):
    base = net.prior(inputs(P[i],D[i],L[i]))
    return objective(net,i,base)

# %% Train and select checkpoints separately
@torch.no_grad()
def validation(fn,mode):
    ids = val[(S[val]==0) if mode=='controls' else (S[val]>0)]
    e,_ = evaluate(fn,ids)
    assert torch.isfinite(e).all()
    if mode=='controls':
        success = (e.amax(1)<=.05).float()
        scores = dict(whole=float(success.mean()),hands=float(success[G[ids]==0].mean()),
                      multiple=float(success[G[ids]==6].mean()))
        scores['score'] = .5*scores['whole']+.2*scores['hands']+.3*scores['multiple']
    else:
        def fraction(k):
            mask = S[ids]==k
            return float((e[mask][~L[ids[mask]]]<=.05).float().mean())
        scores = dict(short=fraction(1),long=fraction(2))
        scores['score'] = (scores['short']+scores['long'])/2
    return scores

def train_mode(mode,epochs,rate):
    controls = mode=='controls'
    net = copy.deepcopy(v2).requires_grad_(True) if controls else Motion().to(device)
    if controls:
        net.strength.fill_(1.)
    ids = train[(S[train]==0) if controls else (S[train]>0)]
    fn = control_loss if controls else motion_loss
    opt = torch.optim.AdamW(net.parameters(),lr=rate,weight_decay=.001)
    config = dict(version=3,packs=[expected[n] for n in names],mode=mode,epochs=epochs,
                  batch=BATCH,rate=rate,patience=PATIENCE,smoke=SMOKE,v2=v2hash)
    last = mode+'-last.pt'
    if (out/last).exists():
        state = read(last)
        if state['config']!=config:
            raise ValueError('Settings changed. Use a fresh RUN.')
        net.load_state_dict(state['model'])
        opt.load_state_dict(state['opt'])
        history,best = state['history'],state['best']
        print(mode,'resuming after epoch',len(history)-1)
        del state
    else:
        initial = validation(v2,mode)
        history = [initial]
        best = dict(epoch=0,metrics=initial,model=copy.deepcopy(v2.state_dict()),kind='V2')
        print(mode,len(ids),'training examples. Initial V2 validation',initial)
    for epoch in range(len(history),epochs+1):
        stale = epoch-1-best['epoch']
        if stale>=PATIENCE:
            print(mode,'early stop')
            break
        torch.manual_seed(9123+epoch)
        net.train()
        opt.param_groups[0]['lr'] = rate*(.5**(stale//3))
        order = ids[torch.randperm(len(ids),device=device)]
        for i in order.split(BATCH):
            opt.zero_grad(set_to_none=True)
            loss = fn(net,i)
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
            opt.step()
        net.eval()
        metrics = validation(net,mode)
        history.append(metrics)
        # No monitored validation category may regress below V2.
        if metrics['score']>best['metrics']['score'] and all(
                metrics[k]>=history[0][k] for k in history[0] if k!='score'):
            best = dict(epoch=epoch,metrics=metrics,model=copy.deepcopy(net.state_dict()),kind=mode)
        save(last,dict(model=net.state_dict(),opt=opt.state_dict(),config=config,
                       history=history,best=best))
        print(mode,epoch,{k:round(100*v,2) for k,v in metrics.items()},'best',best['epoch'],flush=True)
        if SMOKE and os.environ.get('AP12_INTERRUPT')=='1':
            break
    save(mode+'-best.pt',dict(**best,config=config))
    if best['kind']=='V2':
        print(mode,'retained the original V2 model')
        net = copy.deepcopy(v2)
    else:
        net.load_state_dict(best['model'])
    return net.eval(),dict(epoch=best['epoch'],kind=best['kind'],validation=history,config=config)

v2hash = hashlib.sha256(v2file.read_bytes()).hexdigest()
torch.manual_seed(12121)
motion,motion_info = train_mode('motion',2 if SMOKE else 36,.00065)

# %% Fine-tune the control model
controls,control_info = train_mode('controls',2 if SMOKE else 14,.00012)

# %% Held-out comparisons
report = dict(motion=motion_info,controls=control_info,results={})
for label,fn in [('V2',v2),('motion',motion),('controls',controls)]:
    e,b = evaluate(fn,test)
    metrics = {}
    for k in range(3):
        for g in [None]+list(range(len(meta['groups']))):
            mask = S[test]==k
            if g is not None:
                mask &= G[test]==g
            if not mask.any():
                continue
            key = meta['sources'][k]+'/'+('all' if g is None else meta['groups'][g])
            free = e[mask][~L[test[mask]]]
            metrics[key] = dict(n=int(mask.sum()),mean_free_error=float(free.mean()),
                free_within_02=float((free<=.02).float().mean()),
                free_within_05=float((free<=.05).float().mean()),
                whole_within_05=float((e[mask].amax(1)<=.05).float().mean()),
                mean_bone_error=float(b[mask].mean()))
    report['results'][label] = metrics
print('Held-out results. Controls use whole-pose success. CMU uses free-joint success.')
for k in range(3):
    mode = 'motion' if k else 'controls'
    field = 'free_within_05' if k else 'whole_within_05'
    for key in report['results']['V2']:
        if key.startswith(meta['sources'][k]+'/'):
            a,b = [report['results'][n][key][field] for n in ['V2',mode]]
            print(f'{key:<26} {a:7.2%} → {b:7.2%}  {100*(b-a):+6.2f} pp')

# %% Export two verified models
work = Path('/content') if not SMOKE else out
schema = dict(joints=meta['joints'],units=meta['units'],axes=meta['axes'],
    pose='float32 [B,119], 17 rows of starting XYZ relative to starting pelvis, requested XYZ displacement (zero for free joints), pin flag',
    response='float32 [B,51], displacements in starting left arm lengths',
    modes=dict(controls='Static rig edits',motion='Motion between frames with sparse targets, hips aligned along X'))
for name,fn in [('controls',controls),('motion',motion)]:
    model = copy.deepcopy(fn).cpu().eval()
    sample_ids = torch.cat([test[S[test]==k][:16] for k in range(3)])
    sample = inputs(P[sample_ids],D[sample_ids],L[sample_ids]).cpu()
    file = work/(name+'.onnx')
    torch.onnx.export(model,sample[:2],str(file),opset_version=17,dynamo=False,
        input_names=['pose'],output_names=['response'],dynamic_axes={'pose':{0:'batch'},'response':{0:'batch'}})
    onnx.checker.check_model(str(file))
    session = ort.InferenceSession(str(file),providers=['CPUExecutionProvider'])
    with torch.no_grad():
        for x in [sample[:1],sample]:
            y = session.run(None,{'pose':x.numpy()})[0]
            np.testing.assert_allclose(y,model(x).numpy(),atol=3e-5,rtol=1e-4)
            c = x.numpy().reshape(-1,17,7)
            locked = c[:,:,6]==1
            np.testing.assert_array_equal(y.reshape(-1,17,3)[locked],c[:,:,3:6][locked])
    del session
with zipfile.ZipFile(out/'AutoPose12-v3-result.zip','w',zipfile.ZIP_DEFLATED) as bundle:
    for mode in ['controls','motion']:
        bundle.write(work/(mode+'.onnx'),mode+'.onnx')
        bundle.write(out/(mode+'-best.pt'),mode+'-best.pt')
    bundle.writestr('schema.json',json.dumps(schema,indent=2))
    bundle.writestr('report.json',json.dumps(report,indent=2))
print('Verified',out/'AutoPose12-v3-result.zip')
