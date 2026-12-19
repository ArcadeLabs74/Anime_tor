"""Coordinated reach response in armature axes. The IK solve owns final pins."""
from functools import lru_cache
from math import radians
import numpy as np
from mathutils import Vector,Quaternion
from .learned import Assist,ROOT,Runtime


def smooth(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)


def cap(v,amount):
    return v.normalized()*amount if v.length>amount else v


class Model:
    def __init__(self):
        with np.load(ROOT/'body.npz',allow_pickle=False) as params:
            self.w,self.b,self.v,self.c,self.anchors=(params[k] for k in ('w','b','v','c','anchors'))
        try:
            self.runtime=Runtime('body')
        except Exception:
            self.runtime=None

    def infer(self,x):
        if self.runtime:
            return self.runtime.session.run(['response'],{'pose':x[None,:]})[0][0]
        return np.tanh(x@self.w+self.b)@self.v+self.c


@lru_cache(maxsize=1)
def model():
    return Model()


class Coordinated(Assist):
    def __init__(self,strength,knees=False):
        self.knees=knees
        super().__init__(strength)
        self.mix=0.
        self.poles=(0.,)*4

    def predict(self,features):
        engine=model()
        x=np.asarray(features,dtype=np.float32)
        delta=x[3:6].copy()
        size=float(np.linalg.norm(delta))
        # Nearest training pose is a familiarity heuristic, not a probability.
        distance=float(np.sqrt(np.min(np.mean((engine.anchors-x[6:30])**2,axis=1))))
        self.trust=1-smooth((distance-.15)/.23)
        if self.trust<.001:
            raise ValueError('Outside reference poses')
        self.label=('ONNX' if engine.runtime else 'NumPy')+f' · pose match {self.trust:.0%}'
        x[1:3]=0
        x[3:6]/=max(.01,size)
        outputs=engine.infer(x)*size
        if outputs.shape!=(13,) or not np.isfinite(outputs).all():
            raise ValueError('Invalid body response')
        self.mix=self.strength*self.trust
        self.lean=Vector(outputs[3:6])
        self.shoulder=Vector(outputs[6:9])
        self.poles=tuple(float(a) for a in outputs[9:])
        follow=features[1]
        learned=outputs[:3]
        if follow<=.35:
            learned=learned*(follow/.35)
        else:
            learned=learned+(delta-learned)*((follow-.35)/.65)
        return delta*follow*(1-self.mix)+learned*self.mix

    def rotations(self,twist,amount,length):
        # Fade out at the same distance as the translation prior.
        blend=self.mix*(1-smooth((length-.24)/.08))
        lean=cap(self.lean*(amount/.65),radians(18))
        span=cap(self.shoulder*(amount/.65)*blend,radians(12))
        turns=[min(.21,max(-.21,t*blend)) for t in self.poles]
        if not self.knees:
            turns[2:]=[0.,0.]
        return twist.slerp(Quaternion(lean),blend),Quaternion(span),turns
