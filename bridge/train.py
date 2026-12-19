"""Collect and fit inside Cascadeur, then verify and package an independent Blender candidate."""
import argparse
from http.client import HTTPConnection
import json
from pathlib import Path
import time
import uuid
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


class Local:
    def __init__(self, port):
        self.port = port
        self.session = 'reach-'+uuid.uuid4().hex

    def request(self, path, payload=None):
        conn = HTTPConnection('127.0.0.1',self.port,timeout=90)
        try:
            conn.request('GET' if payload is None else 'POST',path,
                         json.dumps(payload) if payload is not None else None,
                         {'Content-Type':'application/json'})
            reply = conn.getresponse()
            if reply.status != 200:
                raise RuntimeError(f'Cascadeur HTTP {reply.status}')
            return json.load(reply)
        finally:
            conn.close()

    def run(self, code, **args):
        reply = self.request('/run',dict(code=code,args=args,session=self.session,timeout=45))
        while reply.get('status') in ('queued','running'):
            time.sleep(1)
            reply = self.request('/result/'+reply['job'])
        if not reply.get('ok'):
            raise RuntimeError(str(reply.get('error') or reply.get('errors') or reply))
        return reply['result']


def collect(args):
    local = Local(args.port)
    info = local.request('/health')
    if info.get('modal_dialog') or info.get('running') or not info.get('scenes'):
        raise RuntimeError('Finish the current Cascadeur operation and return to an idle scene')
    rig = Path(info['exe']).parent/'samples/UE5_Manny.casc'
    t = time.perf_counter()
    local.run("""import runpy
bridge = runpy.run_path(ARGS['module'])
state = bridge['begin'](app,ARGS['rig'])
result = True""",module=str(ROOT/'bridge/live.py'),rig=str(rig))
    stats = []
    try:
        for i in range(args.batches+args.holdout):
            row = local.run("result = bridge['batch'](app,state,**ARGS)",
                            count=args.batch_size,seed=args.seed+i+1)
            row['split'] = 'test' if i>=args.batches else 'train'
            print(i+1,row,flush=True)
            stats.append(row)
        fit = local.run("result = bridge['fit'](state,**ARGS)",test_batches=args.holdout,seed=args.seed)
    finally:
        local.run("bridge['finish'](app,state)\nresult = True")
    weights = {k:np.asarray(v,dtype='f') for k,v in fit.pop('weights').items()}
    fit.update(batches=stats,cascadeur_version=info['version'],rig=rig.name,
               live_seconds=round(time.perf_counter()-t,3))
    return fit, weights


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--seed',type=int,default=61219)
    parser.add_argument('--batch-size',type=int,default=32)
    parser.add_argument('--batches',type=int,default=32)
    parser.add_argument('--holdout',type=int,default=6)
    args = parser.parse_args()
    if not (1<=args.batches<=512 and 1<=args.holdout<=128 and 1<=args.batch_size<=128):
        parser.error('Choose 1–512 training batches, 1–128 test batches and 1–128 trials per batch')
    import onnx, onnxruntime
    start = time.perf_counter()
    args.out.mkdir(parents=True,exist_ok=False)
    report, weights = collect(args)
    np.savez_compressed(args.out/'body.npz',**weights)
    (args.out/'live.json').write_text(json.dumps(report,indent=2))
    from package import validate
    validate(args.out,start)


if __name__=='__main__':
    main()
