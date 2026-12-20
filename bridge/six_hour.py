"""Offline six-hour follow-up to the completed full AutoPosing experiment."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import shutil
import signal
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'overnight'))
import collect
import network
import reach
import run
from focus import Focus
import limb_ik
from dataset import ROOT, DATA, GROUPS, N, X, Y, encode, save, write, digest

PREVIOUS = ROOT/'overnight-runs/full'
OUTPUT = ROOT/'overnight-runs/six'
LIMIT = 6*3600
COLLECTION = LIMIT-20*60
NEW_SEED = 20122026
# Requested proportions. Acceptance rates depend on the solver.
RATES = np.array([30,9,10,6,5,5,35])/100
EVAL_RATES = np.array([18,15,21,11,10,7,18])/100
MIN_ROWS = 1000
BASE_VERSION = '0.21.0'
HAND_VERSION = '0.21.1'


def read(path):
    return json.loads(path.read_text())


def verify(folder):
    info = read(folder/'COMPLETE.json')
    for name,expected in info['hashes'].items():
        if digest(folder/name)!=expected:
            raise ValueError('Checksum mismatch: '+str(folder/name))


def fingerprint(a):
    return hashlib.sha256(memoryview(np.ascontiguousarray(a))).hexdigest()


def previous(folder=PREVIOUS):
    verify(folder)
    cmu = run.load()
    reach.verify(BASE_VERSION)
    live = {s:collect.assemble(folder/'live',s,n,None)
            for s,n in [('train',100000),('test',5000)]}
    original = np.concatenate([cmu['train'][0],live['train'][0]])
    if fingerprint(original)!=read(folder/'training-data.json')['sha256']:
        raise ValueError('Saved training examples differ from the previous run')
    print('Verified original 200,000 examples and both models.')
    return cmu,live


def mirror(rows):
    # Swap left/right labels and reflect X. Re-normalize to the new left arm.
    swap = [0,1,2,3,4,8,9,10,5,6,7,14,15,16,11,12,13]
    controls = rows[:,:X].reshape(-1,N,7)[:,swap]
    pos = controls[:,:,:3].copy()
    delta = rows[:,X:].reshape(-1,N,3)[:,swap]
    pos[:,:,0] *= -1
    delta[:,:,0] *= -1
    return encode(pos,pos+delta,controls[:,:,6])


@contextmanager
def bounded(seconds):
    # The original bridge polls queued script jobs indefinitely. Never resubmit them.
    def expired(*args):
        raise TimeoutError('Cascadeur did not return in time')
    old = signal.signal(signal.SIGALRM,expired)
    signal.setitimer(signal.ITIMER_REAL,seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,old)


def partition(index):
    return {0:'test',1:'validation'}.get(index%20,'train')


def request(local,index):
    seed = NEW_SEED+index
    targeted = partition(index)=='train'
    rates = RATES if targeted else EVAL_RATES
    groups = np.random.default_rng(seed).choice(len(GROUPS),32,p=rates).tolist()
    collect.offline()
    with bounded(65):
        data = local.run("result=module['batch'](app,state,**ARGS)",
                         groups=groups,seed=seed,varied=True,targeted=targeted)
    rows = np.array(data['rows'],dtype='f').reshape(-1,X+Y)
    labels = np.asarray(data['group'],dtype=int)
    if (labels.shape!=(len(rows),) or not np.isfinite(rows).all()
            or (labels<0).any() or (labels>=len(GROUPS)).any()
            or (np.bincount(labels,minlength=len(GROUPS)) >
                np.bincount(groups,minlength=len(GROUPS))).any()):
        raise ValueError('Invalid trial batch')
    return rows,labels.astype('u1')


def scan(directory):
    paths = sorted(directory.glob('*.npz'))
    accepted = elapsed = 0
    for i,path in enumerate(paths):
        if path.name!=f'{i:06d}.npz':
            raise ValueError('Missing numbered batch')
        with np.load(path,allow_pickle=False) as z:
            if int(z['seed'])!=NEW_SEED+i or float(z['elapsed'])<elapsed:
                raise ValueError('Inconsistent saved batch')
            elapsed = float(z['elapsed'])
            accepted += len(z['group'])
    return len(paths),accepted,elapsed


def capture(out,port,started,finish=False):
    directory = out/'batches'
    directory.mkdir(exist_ok=True)
    done = out/'collection.json'
    if done.exists():
        return read(done)
    index,count,spent = scan(directory)
    begin = index
    # Restarts retain the collection time already consumed by saved batches.
    def elapsed():
        return spent+time.monotonic()-started
    notices = []
    if not finish and elapsed()<COLLECTION-15:
        with bounded(12):
            local,info = collect.session(port)
        manny = Path(info['rig'])
        quinn = manny.with_name('UE5_Quinn.casc')
        manifest = out/'rigs.json'
        rigs = dict(manny=info,quinn=digest(quinn) if quinn.exists() else None)
        if manifest.exists() and read(manifest)!=rigs:
            raise ValueError('Cascadeur version or rig changed. Run six-finish to use cached batches.')
        write(manifest,rigs)
        for rig,cutoff in [(quinn,COLLECTION/2),(manny,COLLECTION)]:
            if elapsed()>=cutoff-15:
                continue
            if not rig.is_file():
                notices.append(f'{rig.name} missing. Using Manny for remaining time.')
                continue
            active = False
            print('Collecting',rig.name,'starting at batch',index,flush=True)
            try:
                collect.offline()
                with bounded(60):
                    collect.start(local,dict(info,rig=str(rig)))
                active = True
                empty = 0
                while elapsed()<cutoff-15:
                    if index%50==0 and shutil.disk_usage(out).free<512*1024**2:
                        raise RuntimeError('Space low, ending collection')
                    rows,labels = request(local,index)
                    empty = 0 if len(rows) else empty+1
                    if empty>=3:
                        raise RuntimeError('No valid poses in 3 consecutive batches')
                    save(directory/f'{index:06d}.npz',rows=rows,group=labels,
                         seed=NEW_SEED+index,elapsed=elapsed(),rig=rig.stem)
                    index += 1
                    count += len(rows)
                    if index%25==0 or index==begin+1:
                        print(f'{count:,} new trials accepted · {max(0,COLLECTION-elapsed())/60:.1f} min of collection left',
                              flush=True)
            except (RuntimeError,OSError,HTTPException) as exc:
                notices.append(f'{rig.stem}: {exc}')
                print('Collector warning:',notices[-1],flush=True)
            finally:
                if active:
                    try:
                        with bounded(20):
                            collect.stop(local)
                    except (RuntimeError,OSError,HTTPException) as exc:
                        notices.append(f'Check temporary tab: {exc}')
                        print(notices[-1],flush=True)
            if notices and rig==quinn:
                print('Trying Manny with the remaining budget.',flush=True)
    if count<MIN_ROWS:
        raise RuntimeError(f'Only {count} accepted. Check the local server and resume with six.')
    summary = dict(batches=index,accepted=count,seconds=elapsed(),warnings=notices,
                   finish_requested=finish)
    write(done,summary)
    return summary


def new_data(out,summary):
    samples = {'train':[], 'validation':[], 'test':[]}
    counts = {}
    for i in range(summary['batches']):
        with np.load(out/'batches'/f'{i:06d}.npz',allow_pickle=False) as z:
            if int(z['seed'])!=NEW_SEED+i:
                raise ValueError('Inconsistent seed')
            rig,rows,g = str(z['rig']),z['rows'],z['group']
            if rows.shape!=(len(g),X+Y) or not np.isfinite(rows).all():
                raise ValueError('Invalid cached example')
            counts[rig] = counts.get(rig,0)+len(rows)
            samples[partition(i)].append((rows,g))
    data = {s:tuple(np.concatenate(part) for part in zip(*v)) for s,v in samples.items()}
    if sum(counts.values())!=summary['accepted'] or any(not len(v[0]) for v in data.values()):
        raise ValueError('Saved train/test rows do not match the run')
    print('Accepted by rig',counts,'· validation',len(data['validation'][0]),
          '· test',len(data['test'][0]),flush=True)
    return data,counts


def scores(weights,rows,groups,ik=False):
    features = rows[:,:X]
    target = rows[:,X:].reshape(-1,N,3)
    prediction = np.concatenate([network.forward(features[i:i+512],weights)[0]
                                 for i in range(0,len(rows),512)]).reshape(-1,N,3)
    if ik:
        prediction = limb_ik.project(features,prediction).reshape(-1,N,3)
    errors = np.linalg.norm(prediction-target,axis=2)
    free = features[:,6::7]==0
    moved = (np.linalg.norm(target,axis=2)>.05)&free
    def metric(mask):
        v = errors[mask]
        return dict(joints=int(v.size),mean=float(v.mean()),within_2pct=float((v<=.02).mean()),
                    within_5pct=float((v<=.05).mean()))
    passed = ((errors<=.05)|~free).all(axis=1)
    result = dict(all=metric(free),whole_pose_5pct=float(passed.mean()),
                  examples=len(passed),failures=int((~passed).sum()),
                  groups={name:dict(**metric(free & (groups==i)[:,None]),
                                   whole_pose_5pct=float(passed[groups==i].mean()),
                                   failures=int((~passed[groups==i]).sum()))
                          for i,name in enumerate(GROUPS)
                          if (groups==i).any()})
    if moved.any():
        result['moving'] = metric(moved)
    return result


def train(out,cmu,old,additional,cutoff,previous_folder=PREVIOUS):
    rows = np.concatenate([cmu['train'][0],mirror(cmu['train'][0]),old['train'][0],
                           additional['train'][0]])
    tests = dict(cmu=cmu['test'],cascadeur=old['test'],fresh=additional['test'])
    validation = additional['validation'][0]
    live_labels = np.concatenate([old['train'][1],additional['train'][1]])
    eligible = np.flatnonzero(np.isin(live_labels,[0,6]))+2*len(cmu['train'][0])
    stamp = dict(training_rows=len(rows),sha256=fingerprint(rows),
                 validation_rows=len(validation),validation_sha256=fingerprint(validation),
                 replay_candidates=len(eligible),live_labels_sha256=fingerprint(live_labels),
                 new_training_groups={k:int((additional['train'][1]==i).sum()) for i,k in enumerate(GROUPS)},
                 test_hashes={key:fingerprint(value[0]) for key,value in tests.items()})
    identity = out/'data.json'
    if identity.exists() and read(identity)!=stamp:
        raise ValueError('Cached data changed. Refusing to reuse optimizer state.')
    write(identity,stamp)
    weights = network.fit(out,rows,seed=NEW_SEED,stop_at=cutoff-180,focus=Focus(eligible,validation))
    report = network.publish(out,weights,tests,len(rows))
    shutil.copyfile(limb_ik.__file__,out/'limb_ik.py')
    with np.load(previous_folder/'autopose17.npz',allow_pickle=False) as z:
        baseline = dict(z)
    comparison = {}
    for name,(examples,groups) in tests.items():
        before,after = [scores(w,examples,groups) for w in (baseline,weights)]
        comparison[name] = dict(previous=before,candidate=after,
                                previous_ik=scores(baseline,examples,groups,ik=True),
                                candidate_ik=scores(weights,examples,groups,ik=True))
        print(f"{name}: whole poses within 5% · {before['whole_pose_5pct']:.2%} → {after['whole_pose_5pct']:.2%}")
        for group in ('hands','multiple'):
            if group in after['groups']:
                print(f"  {group} · {before['groups'][group]['whole_pose_5pct']:.2%} → "
                      f"{after['groups'][group]['whole_pose_5pct']:.2%}")
    write(out/'comparison.json',comparison)
    hands = tuple(np.concatenate(pair) for pair in zip(old['train'],additional['train']))
    addon = reach.train(out/'hand',{'train':hands},version=HAND_VERSION,base_version=BASE_VERSION)
    files = ['hand/'+name for name in ('body.npz','body.onnx','metrics.json',addon.name)]
    hashes = report['hashes'].copy()
    for name in files+['metrics.json','comparison.json','data.json','validation.json','limb_ik.py']:
        hashes[name] = digest(out/name)
    return hashes


def settings():
    files = list((HERE/'overnight').glob('*.py'))+[Path(__file__),HERE/'train.py',HERE/'live.py',
              HERE/'sample.py',HERE/'package.py',ROOT/'tests/train_body.py',ROOT/f'motion_tools-{BASE_VERSION}.zip',
              DATA/'manifest.json',PREVIOUS/'COMPLETE.json']
    return {str(p.resolve().relative_to(ROOT)):digest(p) for p in files}


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['six-check','six','six-finish'])
    parser.add_argument('--port',type=int,default=8765)
    args = parser.parse_args()
    if (OUTPUT/'COMPLETE.json').exists():
        verify(OUTPUT)
        print('Already completed. Verified',OUTPUT)
        return
    if shutil.disk_usage(ROOT).free<1024**3:
        raise RuntimeError('Keep at least 1 GiB free.')
    cmu,old = previous()
    if args.mode=='six-check':
        print('Offline files ready. Live connection checked only when six starts.')
        return
    OUTPUT.mkdir(exist_ok=True)
    with (OUTPUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        config = settings()
        path = OUTPUT/'settings.json'
        if path.exists() and read(path)!=config:
            raise ValueError('The cached experiment uses different code or inputs.')
        write(path,config)
        summary = capture(OUTPUT,args.port,started,finish=args.mode=='six-finish')
        additional,counts = new_data(OUTPUT,summary)
        print('Fitting and validating the new model. Collection ended.',flush=True)
        hashes = train(OUTPUT,cmu,old,additional,started+LIMIT-30)
        write(OUTPUT/'COMPLETE.json',dict(hashes=hashes,accepted_by_rig=counts,
              elapsed_this_session=time.monotonic()-started,collection=summary))
        verify(OUTPUT)
        print('COMPLETE · verified',OUTPUT)


if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.exit('Stopped. Use six to resume the last checkpoint.')
