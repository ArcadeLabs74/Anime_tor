"""Measure prediction error in the raw response space on untouched subjects."""
import numpy as np,json
from pathlib import Path
from train_body import inputs
root=Path(__file__).resolve().parents[1]
models=root/'motion_tools'
pairs=np.load(root/'training-data/body-pairs.npz',allow_pickle=False)
new=np.load(models/'body.npz',allow_pickle=False)
old=np.load(models/'expanded.npz',allow_pickle=False)
def net(x,p):
    return np.tanh(x@p['w']+p['b'])@p['v']+p['c']
def mean(x):
    return float(np.linalg.norm(x,axis=1).mean())
report={}
for name in ['test_14','test_15','test_']:
    rows=np.concatenate([pairs[k] for k in pairs.files if k.startswith(name)])
    x,y=rows[:,:34],rows[:,34:]
    u,d=inputs(x)
    pred=net(u,new)*d
    previous=x[:,3:6]/(1+np.exp(-net(x,old)))
    report[name]={'pairs':len(y),'geometric_cog':mean(.35*x[:,3:6]-y[:,:3]),
                  'expanded_cog':mean(previous-y[:,:3]),'coordinated_cog':mean(pred[:,:3]-y[:,:3])}
    for label,indices in [('torso',slice(3,6)),('shoulder',slice(6,9)),('elbow',slice(9,11)),('knee',slice(11,13))]:
        score=mean if indices.start<9 else lambda a:float(np.abs(a).mean())
        report[name][label]=dict(stationary=score(y[:,indices]),learned=score(y[:,indices]-pred[:,indices]))
print(json.dumps(report['test_'],indent=2))
(root/'evidence/body-comparison.json').write_text(json.dumps(report,indent=2))
