"""Offline training entry point. All files are pre-staged locally."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

import numpy as np
import onnx
import onnxruntime as ort
from dataset import ROOT,DATA,SEED,GROUPS,MIX,JOINTS,X,Y,N,digest,write
import network
import collect
import reach

ort.disable_telemetry_events()


def load():
    manifest = json.loads((DATA/'manifest.json').read_text())
    data = {}
    performers = {}
    for split,expected in [('train',100000),('test',5000)]:
        path = DATA/(split+'.npz')
        if digest(path)!=manifest[split]['sha256']:
            raise ValueError(f'Corrupt input {path}')
        with np.load(path,allow_pickle=False) as f:
            rows,labels,ids = f['rows'],f['group'],f['clip']
        performers[split] = {k.split('_')[0] for k in np.unique(ids)}
        if (rows.shape!=(expected,X+Y) or not np.isfinite(rows).all() or
                not np.array_equal(np.bincount(labels),np.array(MIX)*(expected//100))):
            raise ValueError('Invalid CMU examples')
        data[split] = rows,labels
        print(f'CMU {split} · {len(rows):,} rows · {len(np.unique(ids))} clips · checksum OK')
    if performers['train'] & performers['test']:
        raise ValueError('Performer overlap')
    return data


def check():
    # No real motion in this test. Confirm exact resume with random numerical fixtures.
    rng = np.random.default_rng(17)
    rows = rng.normal(0,.08,(64,X+Y)).astype('f')
    rows[:,6:X:7] = 0
    rows[:,6] = 1
    rows[:,X:X+3] = rows[:,3:6]
    with tempfile.TemporaryDirectory() as temp:
        d = Path(temp)
        w = network.fit(d,rows,1)
        restored = network.fit(d,rows,1)
        if any(not np.array_equal(v,restored[k]) for k,v in w.items()):
            raise RuntimeError('Restore mismatch')
        network.publish(d,w,{'fixture':(rows,np.zeros(len(rows),'u1'))},len(rows))
        hand_rows = rng.normal(0,.05,(630,47)).astype('f')
        params = reach.trainer['train'](hand_rows,full_epochs=2)
        np.savez_compressed(d/'body.npz',**params)
        write(d/'live.json',dict(fixture=True))
        import contextlib,io
        with contextlib.redirect_stdout(io.StringIO()):
            reach.package['validate'](d,None,version=reach.VERSION)
    print('PASS · dependencies, checkpoint reload, exact pin handling and ONNX CPU parity. No production run started.')


def run(args):
    cmu = load()
    reach.verify()
    if args.mode=='check':
        check()
        return
    if args.mode=='probe':
        local,info = collect.session(args.port)
        collect.start(local,info)
        try:
            result = local.run("result=module['batch'](app,state,**ARGS)",
                               groups=list(range(7))*4,seed=1227)
            counts = np.bincount(result['group'],minlength=7)
            print('Accepted',dict(zip(GROUPS,counts.tolist())))
            if np.min(counts)==0:
                raise RuntimeError('At least one controller group failed the live probe')
        finally:
            collect.stop(local)
        return
    out = ROOT/'overnight-runs'/args.mode
    out.mkdir(parents=True,exist_ok=True)
    lock = (out/'lock').open('a')
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        raise RuntimeError('This job is already running')
    if (out/'COMPLETE.json').exists():
        complete = json.loads((out/'COMPLETE.json').read_text())
        if all(digest(out/k)==v for k,v in complete['hashes'].items()):
            print('Already completed and verified:',out)
            return
        raise RuntimeError('A finished artifact changed. Preserve it and move the directory before rerunning.')
    if shutil.disk_usage(out).free < 512*1024**2:
        raise RuntimeError('Keep at least 512 MiB free to run')
    config = dict(mode=args.mode,seed=SEED,epochs=network.EPOCHS,batch=network.BATCH,
                  source=digest(DATA/'manifest.json'),
                  scripts={p.name:digest(p) for p in Path(__file__).parent.glob('*.py')})
    cfg = out/'settings.json'
    if cfg.exists() and json.loads(cfg.read_text())!=config:
        raise ValueError('Changed data or code. Move the previous job directory before restarting.')
    write(cfg,config)
    start = time.monotonic()
    train = cmu['train'][0]
    tests = dict(cmu=cmu['test'])
    live = None
    if args.mode=='full':
        live = collect.gather(out,args.port)
        train = np.concatenate([train,live['train'][0]])
        tests['cascadeur'] = live['test']
    fingerprint = hashlib.sha256(train.tobytes()).hexdigest()
    identity = out/'training-data.json'
    if identity.exists() and json.loads(identity.read_text())['sha256']!=fingerprint:
        raise ValueError('Training rows changed since last run')
    write(identity,dict(sha256=fingerprint,rows=len(train)))
    p = network.fit(out,train)
    report = network.publish(out,p,tests,len(train))
    for source,stats in report['tests'].items():
        print(source,'free-joint error',stats['all'],'ONNX difference',stats['max_onnx_difference'])
    addon = reach.train(out/'hand',live)
    for name in ('body.npz','body.onnx','metrics.json',addon.name):
        report['hashes']['hand/'+name] = digest(addon.parent/name)
    report['hashes']['metrics.json'] = digest(out/'metrics.json')
    write(out/'COMPLETE.json',dict(hashes=report['hashes'],last_session_seconds=time.monotonic()-start))
    print('COMPLETE · verified weights and metrics:',out)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['check','probe','cmu','full'])
    parser.add_argument('--port',type=int,default=8765)
    args = parser.parse_args()
    try:
        run(args)
    except KeyboardInterrupt:
        sys.exit('Stopped. Run the same command again to resume.')
