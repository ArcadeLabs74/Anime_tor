"""Run the local Blender extractor, then train and verify both CPU exports."""
import argparse,subprocess,sys,os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--blender',default='blender')
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--train',type=Path,nargs='+',required=True)
parser.add_argument('--test',type=Path,nargs='+',required=True)
parser.add_argument('--approved',type=Path)
parser.add_argument('--synthetic',type=int,default=512)
args=parser.parse_args()
if args.output.exists() or not 0<=args.synthetic<=100000:
    parser.error('Choose a new output directory and 0–100000 synthetic trials')
for module in ('numpy','onnx','onnxruntime'):
    __import__(module)
params=['--output',args.output.absolute(),'--synthetic',str(args.synthetic)]
for split,paths in [('--train',args.train),('--test',args.test)]:
    params.extend([split,*(p.resolve(strict=True) for p in paths)])
if args.approved:
    params.extend(['--approved',args.approved.resolve(strict=True)])
subprocess.run([args.blender,'-b','--factory-startup','-noaudio','-Y','-t','3',root/'Zero-Point-Terrain.blend',
                '--python-exit-code','1','-P',root/'tests/collect_training.py','--',*params],check=True,env={**os.environ,"ALSOFT_DRIVERS":"null"})
subprocess.run([sys.executable,root/'tests/train_reach.py',args.output/'examples.npz',
                args.output/'model'],check=True)
print('Verified local candidate in',args.output/'model')
