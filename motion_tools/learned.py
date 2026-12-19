"""Packaged Zero Point reach network. Both backends run locally on CPU."""
from functools import lru_cache
from pathlib import Path
import numpy as np

ROOT=Path(__file__).parent


class Portable:
    label='NumPy'

    def __init__(self,model='reach'):
        with np.load(ROOT/(model+'.npz'),allow_pickle=False) as weights:
            self.w,self.b,self.v,self.c=(weights[k] for k in ('w','b','v','c'))

    def run(self,x):
        return x[3:6]/(1+np.exp(-(np.tanh(x@self.w+self.b)@self.v+self.c)))


class Runtime:
    label='ONNX CPU'

    def __init__(self,model='reach'):
        import onnxruntime as ort
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=1
        opts.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(ROOT/(model+'.onnx')),opts,providers=['CPUExecutionProvider'])

    def run(self,x):
        return self.session.run(['shift'],{'pose':x[None,:]})[0][0]


@lru_cache(maxsize=2)
def backend(model='reach'):
    if model not in ('expanded','reach'):
        raise ValueError('Unknown reach model')
    try:
        return Runtime(model)
    except Exception:
        return Portable(model)


class Assist:
    def __init__(self,strength,expanded=False):
        self.expanded=expanded
        self.strength=strength
        self.label='Loading'

    def predict(self,features):
        x=np.asarray(features,dtype=np.float32)
        engine=backend('expanded') if self.expanded else backend()
        self.label=('CMU ' if self.expanded else '')+engine.label
        predicted=engine.run(x)
        # At the training default of .35, full strength returns the raw prior.
        follow=features[1]
        base=x[3:6]*follow
        if follow<=.35:
            learned=predicted*(follow/.35)
        else:
            learned=predicted+(x[3:6]-predicted)*((follow-.35)/.65)
        return base+(learned-base)*self.strength
