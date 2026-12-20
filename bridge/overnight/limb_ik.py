"""Postprocess AutoPose17 outputs, in left-arm-length units, with exact pin priority."""
import numpy as np


def dot(a,b):
    return (a*b).sum(-1,keepdims=True)


def length(v):
    return np.sqrt(dot(v,v))


def unit(v, fallback):
    v = np.where(length(v)>1e-7,v,fallback)
    return v/np.maximum(length(v),1e-12)


def perpendicular(axis,pole,original):
    def reject(v):
        return v-dot(v,axis)*axis
    fallback = np.eye(3)[np.argmin(abs(axis),axis=-1)]
    return unit(reject(pole),unit(reject(original),reject(fallback)))


def project(features,response):
    """Correct the four two-bone chains. Infeasible locked targets always win."""
    controls = np.asarray(features,dtype=float).reshape(-1,17,7)
    before = controls[:,:,:3]
    pins = controls[:,:,6:7]>0.5
    predicted = np.asarray(response,dtype=float).reshape(-1,17,3)
    if len(predicted)!=len(controls) or not (np.isfinite(controls).all() and np.isfinite(predicted).all()):
        raise ValueError('Invalid AutoPose17 batch')
    after = before+np.where(pins,controls[:,:,3:6],predicted)
    for i in (5,8,11,14):
        a,b,c = [after[:,j].copy() for j in range(i,i+3)]
        u,v,w = [before[:,j] for j in range(i,i+3)]
        la,lb = length(v-u),length(w-v)
        fixed_a,fixed_b,fixed_c = [pins[:,j] for j in range(i,i+3)]
        limit = np.deg2rad(150 if i<11 else 140)
        # Reachable wrist/ankle radius at the maximum permitted flexion.
        minimum = np.sqrt(np.maximum(0,la*la+lb*lb+2*la*lb*np.cos(limit)))
        axis = unit(c-a,unit(w-u,np.array([1.,0.,0.])))
        incoming = unit(b-a,unit(v-u,np.array([1.,0.,0.])))
        outgoing = unit(c-b,unit(w-v,np.array([1.,0.,0.])))
        # Near extension, a tiny endpoint error can induce a large sideways
        # knee or elbow deflection. Infer span from the predicted bend instead
        # when one endpoint can move to accommodate the two original lengths.
        span = length(la*incoming+lb*outgoing)
        radius = np.clip(np.where(fixed_a & fixed_c,length(c-a),span),minimum,la+lb)
        root = np.where(fixed_c & ~fixed_a,c-axis*radius,a)
        tip = np.where(fixed_c,c,root+axis*radius)
        along = (la*la-lb*lb+radius*radius)/(2*np.maximum(radius,1e-12))
        height = np.sqrt(np.maximum(0,la*la-along*along))
        # Use the predicted bend plane, falling back to the original plane at a singularity.
        mid = root+along*axis+height*perpendicular(axis,b-root,v-u)
        # If the bend itself is pinned, pivot the movable segment(s) around it.
        if fixed_b.any():
            too_far = dot(incoming,outgoing)<np.cos(limit)
            def bound(direction,reference,previous):
                adjusted = np.cos(limit)*reference+np.sin(limit)*perpendicular(reference,direction,previous)
                return np.where(too_far,adjusted,direction)
            start = np.where(fixed_c,bound(incoming,outgoing,v-u),incoming)
            end = np.where(fixed_c,outgoing,bound(outgoing,incoming,w-v))
            root = np.where(fixed_b,b-la*start,root)
            tip = np.where(fixed_b,b+lb*end,tip)
        valid = (la>1e-7)&(lb>1e-7)
        for j,point in enumerate((root,mid,tip),i):
            after[:,j] = np.where(valid & ~pins[:,j],point,after[:,j])
    return np.where(pins,controls[:,:,3:6],after-before).reshape(-1,51).astype('f')


def predict(session,features):
    """Use with an ONNX Runtime session loaded from autopose17.onnx."""
    x = np.asarray(features,dtype='f').reshape(-1,119)
    return project(x,session.run(['response'],{'pose':x})[0])
