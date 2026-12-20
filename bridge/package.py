"""Validate the CPU exports and package the experimental add-on without changing the release."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
import time
from zipfile import ZipFile, ZIP_DEFLATED
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
trainer = runpy.run_path(str(ROOT/'tests/train_body.py'))


def validate(folder, start, version='0.19.1', base_version='0.19.0'):
    report = json.loads((folder/'live.json').read_text())
    weights = dict(np.load(folder/'body.npz', allow_pickle=False))
    expected = dict(w=(34,48),b=(48,),v=(48,13),c=(13,),anchors=(512,24))
    for key, shape in expected.items():
        if weights[key].shape != shape or not np.isfinite(weights[key]).all():
            raise ValueError('Invalid tensor '+key)
    dataset = ROOT/'training-data/body-pairs.npz'
    with np.load(dataset,allow_pickle=False) as data:
        rows = np.concatenate([data[k] for k in data.files if k.startswith('test_')])
    report['cmu_sha256'] = sha256(dataset.read_bytes()).hexdigest()
    x,d = trainer['inputs'](rows[:,:34])
    y = rows[:,34:]
    def mean(v):
        return float(np.linalg.norm(v,axis=1).mean())
    def measure(w):
        pred = (np.tanh(x@w['w']+w['b'])@w['v']+w['c'])*d
        return pred,dict(cog=mean(pred[:,:3]-y[:,:3]), torso=mean(pred[:,3:6]-y[:,3:6]),
                         shoulder=mean(pred[:,6:9]-y[:,6:9]),
                         swivel=float(abs(pred[:,9:]-y[:,9:]).mean()))
    shipped = dict(np.load(ROOT/'motion_tools/body.npz',allow_pickle=False))
    if np.array_equal(weights['w'],shipped['w']):
        raise ValueError('Candidate identical to shipped model')
    prediction, candidate = measure(weights)
    runtime = trainer['export'](folder,weights)
    error = float(abs(runtime.run(None,{'pose':x})[0]*d-prediction).max())
    if not error<1e-5:
        raise ValueError('ONNX and NumPy disagree')
    report.update(cmu_test=len(rows),cmu_metrics=dict(shipped=measure(shipped)[1],candidate=candidate,
                  geometry_cog=mean(.35*rows[:,3:6]-y[:,:3])),max_onnx_difference=error)
    package = folder/f'motion_tools-{version}.zip'
    with ZipFile(ROOT/f'motion_tools-{base_version}.zip') as original, ZipFile(package,'w',ZIP_DEFLATED) as archive:
        for name in original.namelist():
            content = original.read(name)
            if name in ('body.npz','body.onnx'):
                content = (folder/name).read_bytes()
            if name=='blender_manifest.toml':
                marker = f'\nversion = "{base_version}"'.encode()
                if content.count(marker)!=1:
                    raise ValueError('Unexpected Blender manifest version')
                content = content.replace(marker,f'\nversion = "{version}"'.encode())
            archive.writestr(name,content)
    report['package_sha256'] = sha256(package.read_bytes()).hexdigest()
    if start is not None:
        report['total_seconds'] = round(time.perf_counter()-start,3)
    (folder/'metrics.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='batches'},indent=2))


if __name__=='__main__':
    validate(Path(sys.argv[1]),None)
