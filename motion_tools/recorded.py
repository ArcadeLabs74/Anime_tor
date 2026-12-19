"""Local nearest-neighbor proposals from the CMU motion library."""
from functools import lru_cache
from pathlib import Path
import numpy as np


@lru_cache(maxsize=1)
def samples():
    with np.load(Path(__file__).with_name('examples.npz'),allow_pickle=False) as source:
        return {k:source[k] for k in source.files}


def blend(distance,values):
    ids=np.argsort(distance)[:6]
    weights=np.exp((distance[ids[0]]-distance[ids])/.025)
    return np.average(values[ids],axis=0,weights=weights)


class RecordedReach:
    label='CMU reach'

    def __init__(self,strength):
        self.strength=strength

    def predict(self,features):
        side=int(features[0])
        offset=np.array(features[3:6])
        start=np.array(features[18:30]).reshape(4,3)[side]-np.array(features[6:18]).reshape(4,3)[side]
        data=samples()['reaches']
        data=data[data[:,0]==side]
        distance=np.square(data[:,4:7]-offset).sum(1)+.18*np.square(data[:,1:4]-start).sum(1)
        if np.min(distance)>.42 or np.linalg.norm(offset)>.8:
            raise ValueError('No nearby recorded reach')
        shift=blend(distance,data[:,7:])
        shift*=min(1.,np.linalg.norm(offset)*.8/max(1e-6,np.linalg.norm(shift)))
        return offset*features[1]*(1-self.strength)+self.strength*shift


def curve(start,end,seconds):
    data=samples()
    delta=end-start
    distance=(np.square(data['delta']-delta).sum((1,2))+
              .12*np.square(data['pose']-(start-start[0])).sum((1,2))+
              .5*np.square(data['seconds']-seconds))
    if np.min(distance)>1.5 or not .1<=seconds<=1.:
        raise ValueError('No similar short interval in the motion library')
    coeff=blend(distance,data['coeff'])
    cap=np.minimum(.2,.5*np.linalg.norm(delta,axis=1))[:,None,None]
    return coeff*np.minimum(1.,cap/np.maximum(1e-6,np.linalg.norm(coeff,axis=2,keepdims=True)))
