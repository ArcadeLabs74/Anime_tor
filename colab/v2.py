"""Build the standalone V2 notebook using the V1 tensor layout and export checks."""
from pathlib import Path
import json
import nbformat as nb

root = Path(__file__).resolve().parent
v1 = (root/'recipe.py').read_text()
hashes = {n:json.loads((root/(n+'.json')).read_text())['sha256'] for n in ['AutoPose12','TPP_optional']}
doc = nb.v4.new_notebook(metadata={'accelerator':'GPU','kernelspec':dict(name='python3',display_name='Python 3',language='python')})
def md(s):
    doc.cells.append(nb.v4.new_markdown_cell(s.strip()))
def code(s):
    doc.cells.append(nb.v4.new_code_cell(s.strip()))

md("""# AutoPose 12 V2 · Correct the previous model
Keep **AutoPose12.npz** in **My Drive / AutoPose12**. Choose a GPU and run all cells. V2 uses the previous AutoPose17 weights already in that file. You do not need a V1 ZIP. Checkpoints go to a separate folder. Rerun all cells to resume. Change RUN to start over.

For an optional expanded run, put **CMU_extra.npz** and its matching **CMU_extra.json** there and enable USE_EXTRA. Enable USE_TPP only if authorized to train on the optional third-person pack in Colab. Start with both disabled for a direct comparison.""")
code('''USE_EXTRA = False
PATIENCE = 6
''' + v1.split('# %% Setup')[1].split('# %% Check')[0].replace('EPOCHS = 60','EPOCHS = 24').replace("specialists-v1","specialists-v2").replace("    out = folder / (RUN", """    if USE_EXTRA:
        RUN += '-extra-'+json.loads((folder/'CMU_extra.json').read_text())['sha256'][:12]
    out = folder / (RUN""").replace("precision('high')","precision('highest')"))
md("""## Verify data and separate sources
The 17-joint inputs include starting positions, control displacements and pin flags. The previous network remains frozen. Only training rows enter the optimizer. The original baseline previously saw some of the current validation rows. Use the held-out report for the final comparison.""")
code(v1[v1.index('expected ='):v1.index('# %% Twelve')].replace('__PACK_HASHES__',repr(hashes)).replace('arrays = {k:',"""if USE_EXTRA:
    expected['CMU_extra'] = json.loads((folder/'CMU_extra.json').read_text())['sha256']
    names.append('CMU_extra')
arrays = {k:""").replace('val = val[:128]', 'val = torch.cat([val[S[val]==i][:128] for i in range(3)])'))
md("""## Learn corrections and preserve limb lengths
Twelve connected regressors predict changes to the frozen model. The last layers start at zero. Dropout regularizes the hidden layers. Three passes adjust arm and leg lengths, with pinned joints fixed. Directions are inferred from positions. There is no twist or finger supervision.""")
arch = v1[v1.index('def facing'):v1.index('def objective')]
arch = arch.replace('nn.SiLU()]','nn.SiLU(),nn.Dropout(.06)]').replace('    return nn.Sequential','    nn.init.zeros_(layers[-1].weight)\n    return nn.Sequential')
arch = arch.replace('        self.direction =',"""        for k,tensor in ref.items():
            self.register_buffer(k,tensor.clone())
        self.register_buffer('strength',torch.tensor(1.))
        self.direction =""")
arch = arch.replace('block(n, widths, m):','block(n, widths, m):\n    n += 51')
arch = arch.replace('    def solve(self,x):\n        z = x*self.gain', '''    def prior(self,x):
        z = x*self.gain
        for i in range(4):
            h = (z@getattr(self,f'w{i}')+getattr(self,f'b{i}')).tanh()
            z = h if i==0 else z+h
        return pinned(x,(z@self.w4+self.b4).reshape(-1,17,3))

    def solve(self,x,base):
        z = torch.cat([x*self.gain,base.flatten(1)*5],1)''')
arch = arch.replace('        return pinned(x,self.solve(x)[0]).flatten(1)', '''        base = self.prior(x)
        y = pinned(x,base+self.strength*self.solve(x,base)[0])
        return project(x,y).flatten(1)''')
code(arch+'''
def project(x,y):
    c = x.reshape(-1,17,7)
    p = c[:,:,:3]
    l = c[:,:,6:7]
    # Four independent 3-joint chains in left/right arm and leg order.
    start = p[:,5:].reshape(-1,4,3,3)
    a,b,h = (start+y[:,5:].reshape(-1,4,3,3)).unbind(2)
    la,lb,lh = l[:,5:].reshape(-1,4,3,1).unbind(2)
    def norm(v):
        return v.norm(dim=-1,keepdim=True).clamp_min(1e-6)
    upper = norm(start[:,:,0]-start[:,:,1])
    lower = norm(start[:,:,1]-start[:,:,2])
    def adjust(u,v,lu,lv,length):
        offset = (u-v)*(1-length/norm(u-v))
        return u-offset*(1-lu)*(.5+.5*lv),v+offset*(1-lv)*(.5+.5*lu)
    for _ in range(3):
        a,b = adjust(a,b,la,lb,upper)
        b,h = adjust(b,h,lb,lh,lower)
    shift = (torch.stack([a,b,h],2)-start).reshape(-1,12,3)
    return pinned(x,torch.cat([y[:,:5],shift],1))

def objective(net,i,base):
    p,d,l = P[i],D[i],L[i]
    x = inputs(p,d,l)
    change,turn,w = net.solve(x,base)
    raw = base+change
    pred = pinned(x,raw)
    e = (pred-d).norm(dim=2)
    free = (~l).sum(1)
    mean = e.sum(1)/free
    # Emphasize the worst free joint near the whole-pose success threshold.
    worst = e.amax(1)
    tail = F.softplus((worst-.035)*50)/50
    bone = (lengths(p+pred)-lengths(p+d)).abs().mean(1)
    wrist = (base[:,[7,10]].flatten(1)+w-d[:,[7,10]].flatten(1)).norm(dim=1)
    facing_error = (turn-facing(p+d)+facing(p)).norm(dim=1)
    loss = mean+.20*tail+.18*bone+.035*wrist+.012*facing_error
    # Weights keep larger, ambiguous motion errors from dominating the correction.
    weight = torch.where(S[i]==0,1.,.12)
    weight = weight*torch.where((G[i]==0)|(G[i]==6),1.4,1.)
    return (weight*loss).mean()
''')
md("""## Select by auto-posing validation results
Compare against the frozen model with limb correction alone (epoch 0). Higher scores are better. Whole poses, hands and multiple controls on the recorded rig get 85% of the score. Free-joint success on short and long CMU tasks gets 15%. All use a 5% arm-length tolerance. The validation score selects a checkpoint. It is not an accuracy percentage.

Each epoch uses every training example and oversamples recorded controls to about 60% of the total. Stop after six epochs without improvement. If the learned correction never beats epoch 0, the exported model keeps limb correction alone.""")
code(v1[v1.index('@torch.no_grad()'):v1.index('config = dict')]+'''
@torch.no_grad()
def validate(net):
    e,_ = evaluate(net,val)
    if not torch.isfinite(e).all():
        raise ArithmeticError('Nonfinite predictions')
    whole = (e.amax(1)<=.05).float()
    rig = S[val]==0
    def rate(mask):
        return float(whole[mask].mean()) if mask.any() else float(whole[rig].mean())
    def cmu(k):
        mask = S[val]==k
        return float((e[mask][~L[val[mask]]]<=.05).float().mean())
    m = dict(whole=rate(rig),hands=rate(rig & (G[val]==0)),
             multiple=rate(rig & (G[val]==6)),cmu=cmu(1),long=cmu(2))
    m['score'] = .55*m['whole']+.15*m['hands']+.15*m['multiple']+.075*(m['cmu']+m['long'])
    return m

config = dict(packs=[expected[k] for k in names],epochs=EPOCHS,batch=BATCH,
              patience=PATIENCE,version=2,smoke=SMOKE)
net = Pose12().to(device)
opt = torch.optim.AdamW(net.parameters(),lr=.001,weight_decay=.001)
def snapshot(epoch,metrics):
    return dict(model=net.state_dict(),epoch=epoch,metrics=metrics,config=config)

if (out/'last.pt').exists():
    state = read('last.pt')
    if state['config']!=config:
        raise ValueError('Settings changed. Pick a new RUN name.')
    net.load_state_dict(state['model'])
    opt.load_state_dict(state['opt'])
    history,best = state['history'],state['best']
    del state
    print('Resuming after epoch',len(history)-1)
else:
    net.eval()
    net.strength.zero_()
    history = [validate(net)]
    best = snapshot(0,history[0])
    best['model'] = {k:v.clone() for k,v in best['model'].items()}
    print('Limb correction only',history[0])

rig = train[S[train]==0]
extra = max(0,round(1.5*(len(train)-len(rig)))-len(rig))
assert len(rig)>0
# Cache baseline predictions using training inputs only.
if len(history)<=EPOCHS and len(history)-1-best['epoch']<PATIENCE:
    cache = torch.zeros_like(D)
    with torch.no_grad():
        for i in train.split(4096):
            cache[i] = net.prior(inputs(P[i],D[i],L[i]))
for epoch in range(len(history),EPOCHS+1):
    stale = epoch-1-best['epoch']
    if stale>=PATIENCE:
        print('Early stop')
        break
    torch.manual_seed(812+epoch)
    net.train()
    net.strength.fill_(1.)
    opt.param_groups[0]['lr'] = .001*(.5**(stale//2))
    ids = torch.cat([train,rig[torch.randint(len(rig),(extra,),device=device)]])
    ids = ids[torch.randperm(len(ids),device=device)]
    for i in ids.split(BATCH):
        opt.zero_grad(set_to_none=True)
        loss = objective(net,i,cache[i])
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
    net.eval()
    metrics = validate(net)
    history.append(metrics)
    if metrics['score']>best['metrics']['score']:
        best = snapshot(epoch,metrics)
        best['model'] = {k:v.clone() for k,v in best['model'].items()}
    save('last.pt',dict(model=net.state_dict(),opt=opt.state_dict(),best=best,
                         history=history,config=config))
    print(f"{epoch}/{EPOCHS}  whole {metrics['whole']:.2%}  hands {metrics['hands']:.2%}  multiple {metrics['multiple']:.2%}  best epoch {best['epoch']}",flush=True)
    if SMOKE and os.environ.get('AP12_INTERRUPT')=='1':
        break
save('best.pt',best)
print('Selected epoch',best['epoch'],best['metrics'])
''')
md('## Compare both networks on the held-out tasks')
code(v1[v1.index("saved = read('best.pt')"):v1.index('# %% Verify')]+'''
print('Whole-pose success on recorded controls')
for group in ['all','hands','multiple']:
    key = 'cascadeur/'+group
    if key in report['new']:
        a,b = [report[n][key]['whole_within_05'] for n in ['previous','new']]
        print(f'{group}: {a:.2%} → {b:.2%} ({100*(b-a):+.2f} percentage points)')
''')
md('## Check ONNX against PyTorch and save the result on Drive')
code(v1[v1.index("torch.set_float32_matmul_precision('highest')"):].replace('test[:32]', 'test[::max(1,len(test)//32)][:32]').replace('AutoPose12-result.zip','AutoPose12-v2-result.zip'))
md("""Download **AutoPose12-v2-result.zip** from the printed folder. The ZIP includes the ONNX graph, best weights, schema, and report. Compare the same groups and sources across experiments. The recorded controls measure agreement on one rig. They cannot establish equivalence to a live posing tool.""")
dest = root/'AutoPose12-v2.ipynb'
nb.write(doc,dest)
nb.validate(nb.read(dest,as_version=4))
