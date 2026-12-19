"""Run on Zero-Point-Terrain.blend in an isolated Blender process."""
import argparse,hashlib,json,sys
from collections import Counter
from pathlib import Path
import bpy,numpy as np
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
from motion_tools import training as tr,mocap
from motion_tools.posing import Solve
from motion_tools.proposals import ORDER

parser=argparse.ArgumentParser()
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--train',type=Path,nargs='+',required=True)
parser.add_argument('--test',type=Path,nargs='+',required=True)
parser.add_argument('--approved',type=Path)
parser.add_argument('--synthetic',type=int,default=512)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
args.output.mkdir(exist_ok=False,parents=True)
addon.register()
ctx=bpy.context
rig=ctx.object
s=ctx.scene
ad=rig.animation_data
base=bpy.data.actions['Walk | Flat']
stats={}
groups={}
seen=set()


def collect(name,count,trim):
    frames=[]
    rejects=Counter()
    for f in range(1+trim,count+1):
        s.frame_set(f)
        problem=tr.quality(rig,s)
        if problem:
            rejects[problem]+=1
        frames.append(None if problem else tr.snapshot(rig))
    rows=[]
    for i,start in enumerate(frames):
        if start is None:
            continue
        for j in range(max(0,i-8),min(len(frames),i+9)):
            if i==j or frames[j] is None:
                continue
            for side in (0,1):
                try:
                    rows.append(tr.example(start,frames[j],side,.08))
                except ValueError:
                    rejects['pair']+=1
    stats[name]=dict(frames=count,trim=trim,rejected=dict(rejects),pairs=len(rows))
    print(name,stats[name],flush=True)
    groups[name]=rows


bpy.ops.object.mode_set(mode='OBJECT')
for split,files in [('train',args.train),('test',args.test)]:
    for path in files:
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        name=split+'_'+path.stem
        if digest in seen or name in groups:
            raise ValueError('Duplicate clip or name '+name)
        seen.add(digest)
        ad.action=base
        s.frame_set(1)
        src=mocap.import_file(path)
        count=mocap.retarget(ctx,rig,src,path.stem)
        collect(name,count,min(10,count//5))
        stats[name].update(sha256=digest,mapping=mocap.mapping(src))
        bpy.data.objects.remove(src,do_unlink=True)
        if not groups[name]:
            raise ValueError('No usable pairs for '+name)
ad.action=bpy.data.actions['Vault']
collect('test_Vault',21,0)
ad.action=base
s.frame_set(1)
ctx.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='POSE')
rng=np.random.default_rng(111)
rows=[]
for i in range(args.synthetic):
    side=i%2
    bpy.ops.motion_tools.select_control(target=ORDER[side])
    solver=Solve(ctx)
    before=tr.snapshot(rig)
    if tr.quality(rig,s,True):
        raise ValueError('Use a clean planted synthetic template')
    d=V(rng.normal(size=3)).normalized()*rng.uniform(.02,.23)
    try:
        solver.preview(ctx,d,.35,.65)
        if not tr.quality(rig,s,True):
            rows.append(tr.example(before,tr.snapshot(rig),side,.0005))
    except ValueError:
        pass
    finally:
        solver.restore(ctx)
stats['train_solver']=dict(attempts=args.synthetic,pairs=len(rows))
groups['train_solver']=rows
if args.approved:
    rows=[]
    for line in args.approved.read_text().splitlines():
        if line.strip():
            sample=json.loads(line)
            if sample['schema']!=1:
                raise ValueError('Unknown correction format')
            rows.append(sample['row'])
    groups['train_approved']=rows
    stats['train_approved']=dict(pairs=len(rows))


def mirror(x):
    y=x.copy()
    y[:,0]=1-x[:,0]
    for i in (6,12,18,24):
        y[:,i:i+6]=x[:,[i+3,i+4,i+5,i,i+1,i+2]]
    y[:,30:34]=x[:,[31,30,33,32]]
    y[:,3:30:3]*=-1
    y[:,34]*=-1
    return y


# Split before augmentation. Reserve exact input vectors for evaluation.
dataset={}
used=set()
for key in sorted(groups,key=lambda key:not key.startswith('test_')):
    x=np.asarray(groups[key],dtype='f')
    if x.size==0:
        continue
    if x.ndim!=2 or x.shape[1]!=37 or not np.isfinite(x).all() or abs(x).max()>10:
        raise ValueError('Invalid features in '+key)
    if not np.isin(x[:,0],[0,1]).all() or (x[:,30:34]<=0).any():
        raise ValueError('Invalid hand or length')
    if key.startswith('train_'):
        x=np.concatenate([x,mirror(x)])
    keep=[]
    for i,row in enumerate(x):
        sig=tuple(row[:34].round(5))
        if sig not in used:
            used.add(sig)
            keep.append(i)
    dataset[key]=x[keep]
    stats[key]['saved']=len(keep)
    print(key,len(keep),flush=True)
np.savez_compressed(args.output/'examples.npz',**dataset)
(args.output/'sources.json').write_text(json.dumps(stats,indent=2))
print('PASS collect',sum(len(v) for k,v in dataset.items() if k.startswith('train_')),flush=True)
addon.unregister()
