"""Separate Blender-compatible hand model. Never replace the add-on's body network in place."""
import runpy
from zipfile import ZipFile
import numpy as np
from dataset import ROOT,JOINTS,N,X,SEED,digest,write

trainer = runpy.run_path(str(ROOT/'tests/train_body.py'))
adapter = runpy.run_path(str(ROOT/'bridge/sample.py'))
package = runpy.run_path(str(ROOT/'bridge/package.py'))
ARCHIVE = ROOT/'training-data/body-pairs.npz'
VERSION = '0.19.2'


def verify(base_version='0.19.0'):
    if digest(ARCHIVE)!='1d3f2ffe484217dd8490ae6f1f6984d40138c1e7a790ee94bcb610e103b8c1b1':
        raise ValueError('Unexpected coordinated reach archive')
    with ZipFile(ROOT/f'motion_tools-{base_version}.zip') as z:
        if z.testzip() or not {'body.npz','body.onnx','blender_manifest.toml'}<=set(z.namelist()):
            raise ValueError('Invalid base package')
    with np.load(ARCHIVE,allow_pickle=False) as f:
        counts = {part:sum(len(f[k]) for k in f.files if k.startswith(part)) for part in ['train_','test_']}
    if list(counts.values())!=[155332,64094]:
        raise ValueError('Wrong reach split')
    print('Hand model · 155,332 train · 64,094 held out · checksum OK')


def hands(live):
    rows,groups = live
    result = []
    for row in rows[groups==0]:
        start = row[:X].reshape(N,7)[:,:3].astype(float)
        shift = row[X:].reshape(N,3).astype(float)
        side = int(np.linalg.norm(shift[10])>np.linalg.norm(shift[7]))
        before,after = dict(zip(JOINTS,start)),dict(zip(JOINTS,start+shift))
        a,b,c = adapter['CHAINS'][side]
        length = np.linalg.norm(before[a]-before[b])+np.linalg.norm(before[b]-before[c])
        try:
            mapped,_ = adapter['example'](before,after,side,shift[7+3*side]/length)
        except ValueError:
            continue
        result.append(mapped)
    if not result:
        raise ValueError('Empty compatible hand sample set')
    return np.array(result,dtype='f')


def train(folder, live=None, version=VERSION, base_version='0.19.0'):
    folder.mkdir(exist_ok=True)
    with np.load(ARCHIVE,allow_pickle=False) as f:
        cmu = np.concatenate([f[k] for k in f.files if k.startswith('train_')])
    extra = hands(live['train']) if live else None
    count = 0 if extra is None else len(extra)
    if extra is not None:
        extra = np.concatenate((extra,trainer['mirror'](extra)))
    print('Fitting coordinated hand model ·',len(cmu),'CMU +',count,'live before mirroring')
    params = trainer['train'](cmu,seed=SEED,live=extra,full_epochs=6)
    np.savez_compressed(folder/'body.npz',**params)
    write(folder/'live.json',dict(cmu_train=len(cmu),live_train=count,epochs=6,seed=SEED))
    package['validate'](folder,None,version=version,base_version=base_version)
    path = folder/f'motion_tools-{version}.zip'
    with ZipFile(path) as z:
        if z.testzip() or any(z.read(k)!=(folder/k).read_bytes() for k in ('body.onnx','body.npz')):
            raise RuntimeError('ZIP validation failed')
    return path
