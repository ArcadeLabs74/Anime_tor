"""Local AutoPosing client. Contract and permissions in bridge/autopose/BRIDGE.md."""
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import time
import uuid
import numpy as np
from mathutils import Vector

PORT = 8765


def request(path, payload=None, timeout=3):
    conn = HTTPConnection('127.0.0.1', PORT, timeout=timeout)
    try:
        body = None if payload is None else json.dumps(payload, allow_nan=False)
        conn.request('GET' if body is None else 'POST',path,body,{'Content-Type':'application/json'})
        reply = conn.getresponse()
        if reply.status != 200:
            raise RuntimeError(f'Cascadeur HTTP {reply.status}')
        data = json.load(reply)
        if not isinstance(data,dict):
            raise ValueError('Unexpected script server response')
        return data
    except (OSError,HTTPException,json.JSONDecodeError) as exc:
        raise RuntimeError('Cascadeur unavailable. Check MCP > Start script server on port 8765') from exc
    finally:
        conn.close()


def health():
    info=request('/health')
    if not info.get('version') or 'cascadeur' not in Path(info.get('exe','')).name.lower():
        raise RuntimeError('Unexpected service on port 8765')
    if info.get('modal_dialog') or info.get('running') or not info.get('scenes'):
        raise RuntimeError('Finish the current Cascadeur operation and leave a scene open')
    sample=Path(info['exe']).parent/'samples'/'UE5_Manny.casc'
    if not sample.is_file():
        raise RuntimeError('Missing Cascadeur sample UE5_Manny.casc')
    return info['version'],str(sample)


def run(limbs,moves):
    if set(limbs)!={'hand_l','hand_r','foot_l','foot_r'} or not moves or not set(moves)<=set(limbs)|{'pelvis','head'}:
        raise ValueError('Invalid controller selection')
    for v in [*limbs.values(),*moves.values()]:
        if np.shape(v)!=(3,) or not np.isfinite(v).all() or np.linalg.norm(v)>2:
            raise ValueError('Invalid or excessive controller offset')
    version,sample=health()
    code=Path(__file__).with_name('cascadeur_solver.py').read_text(encoding='utf8')
    args=dict(sample=sample,limbs=limbs,moves=moves)
    reply=request('/run',dict(code=code,args=args,timeout=10),timeout=14)
    deadline=time.monotonic()+15
    while reply.get('status') in ('queued','running'):
        if time.monotonic()>deadline:
            raise RuntimeError('Cascadeur job pending. Wait for it to finish before trying again')
        time.sleep(.1)
        reply=request('/result/'+reply['job'])
    if not reply.get('ok'):
        detail=str(reply.get('error') or reply.get('errors') or 'AutoPosing failed').strip().splitlines()
        raise RuntimeError('Cascadeur: '+detail[-1][:200])
    data=reply['result']
    length=float(data['length'])
    if not np.isfinite(length) or length<=1e-6:
        raise ValueError('Invalid Manny scale')
    keys=set(limbs)|{'pelvis','head','neck_01','upperarm_l','upperarm_r'}
    def points(name):
        values={k:np.asarray(data[name][k],dtype=float) for k in keys}
        if any(v.shape!=(3,) or not np.isfinite(v).all() for v in values.values()):
            raise ValueError('Invalid AutoPosing response')
        return values
    return points('initial'),points('final'),length,f"Cascadeur {version} · job {reply['job']}"


def turn(a,b):
    if min(np.linalg.norm(a),np.linalg.norm(b))<1.e-6:
        raise ValueError('Degenerate torso response')
    q=Vector(a).rotation_difference(Vector(b))
    return np.array(q.to_exponential_map())


def suggest(rig,tips,goals,keys,chains):
    pb=rig.pose.bones
    length=pb['upperarm_l'].length+pb['lowerarm_l'].length
    limbs={keys[k]:list((tips[k]-pb[a].head)/(pb[a].length+pb[b].length))
           for k,(a,b) in chains.items()}
    moves={keys[k]:list((v-tips[k])/length) for k,v in goals.items()}
    a,b,size,job=run(limbs,moves)
    def torso(p):
        return .5*(p['upperarm_l']+p['upperarm_r'])-p['pelvis']
    spine=turn(torso(a),torso(b))
    neck=turn(a['head']-a['neck_01'],b['head']-b['neck_01'])-spine
    shift=(b['pelvis']-a['pelvis'])*(length/size)
    free={k:Vector((b[keys[k]]-a[keys[k]])*(length/size)) for k in chains if k not in goals}
    return np.concatenate([shift,spine,neck]),free,job
