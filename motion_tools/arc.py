"""Shared features and cubic arc basis for two-pose inbetweening."""
from pathlib import Path
from functools import lru_cache
import numpy as np


def features(a,b,seconds):
    # Input shape [windows, 5, 3] in leg lengths, COG, L/R hand, L/R foot.
    out=np.empty((*a.shape[:2],13),dtype='f')
    out[:,:,:3]=np.eye(3)[[0,1,1,2,2]]
    out[:,:,3]=seconds
    out[:,:,4:7]=a-a[:,:1]
    out[:,:,7:10]=b-a
    out[:,:,10:13]=b[:,:1]-a[:,:1]
    out[:,2::2,4::3]*=-1
    return out


def bounded(raw,delta):
    if not np.isfinite(raw).all():
        raise ValueError('Non-finite inbetween prediction')
    distance=np.linalg.norm(delta,axis=-1,keepdims=True)
    coeff=raw.copy().reshape(*delta.shape[:-1],2,3)
    coeff[:,2::2,:,0]*=-1
    norm=np.linalg.norm(coeff,axis=-1,keepdims=True)
    cap=np.minimum(.18,.42*distance)[...,None]
    return coeff*np.minimum(1,cap/np.maximum(norm,1e-8))


def basis(t):
    bell=4*t*(1-t)
    return bell,bell*(2*t-1)


@lru_cache(maxsize=1)
def weights():
    with np.load(Path(__file__).with_name('arc.npz'),allow_pickle=False) as archive:
        return tuple(archive[k] for k in ('w','b','v','c'))


def predict(a,b,seconds):
    w,bias,v,c=weights()
    x=features(a[None],b[None],min(.8,max(.2,seconds)))
    y=np.tanh(x@w+bias)@v+c
    return bounded(y,(b-a)[None])[0]
