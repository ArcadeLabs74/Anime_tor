"""Collect one BVH take with matched Zero Point features and source bend labels."""
import bpy,sys,hashlib,math
from pathlib import Path
import numpy as np
from mathutils import Vector as V,Quaternion
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from motion_tools import training as tr,mocap
import motion_tools
motion_tools.register()
src,out=map(Path,sys.argv[-2:])
ctx=bpy.context
s=ctx.scene
rig=ctx.object
bpy.ops.object.mode_set(mode='OBJECT')
rig.animation_data.action=bpy.data.actions['Walk | Flat']
s.frame_set(1)
source=mocap.import_file(src)
poses=mocap.capture(ctx,source)
s.frame_set(1)
count=mocap.retarget(ctx,rig,source,src.stem,poses=poses)
base=poses[0][1]
lateral=base[2][0]-base[3][0]
orient=Quaternion((0,0,1),-math.atan2(lateral.y,lateral.x))


def unit(v):
    return v.normalized()


def bend(chain):
    a,b,c=chain
    axis=unit(c-a)
    d=b-a
    radial=d-axis*d.dot(axis)
    return axis,unit(radial),radial.length/max(.001,d.length)


def turn(a,b):
    u,r,x=a
    v,t,y=b
    if min(x,y)<.12 or u.dot(v)<.5:
        return 0.
    transported=u.rotation_difference(v)@r
    angle=math.atan2(v.dot(transported.cross(t)),transported.dot(t))
    return min(.35,max(-.35,angle))


frames=[]
for f,(hips,chains) in enumerate(poses,1):
    s.frame_set(f)
    if f<=10 or tr.quality(rig,s):
        frames.append(None)
        continue
    torso=unit(orient@((chains[0][0]+chains[1][0])*.5-hips))
    span=unit(orient@(chains[0][0]-chains[1][0]))
    frames.append((tr.snapshot(rig),torso,span,[bend(c) for c in chains]))
rows=[]
for i,start in enumerate(frames):
    if start is None:
        continue
    for j in range(max(0,i-8),min(len(frames),i+9)):
        end=frames[j]
        if i==j or end is None:
            continue
        lean=start[1].rotation_difference(end[1])
        shoulder=(lean@start[2]).rotation_difference(end[2])
        if lean.angle>.45 or shoulder.angle>.45:
            continue
        angles=[turn(a,b) for a,b in zip(start[3],end[3])]
        for side in (0,1):
            try:
                row=tr.example(start[0],end[0],side,.08)
            except ValueError:
                continue
            rows.append((*row,*lean.to_exponential_map(),*shoulder.to_exponential_map(),*angles))
data=np.asarray(rows,dtype='f').reshape(-1,47)
assert np.isfinite(data).all()
np.savez_compressed(out,rows=data,sha=hashlib.sha256(src.read_bytes()).hexdigest(),frames=count)
print('PASS',src.stem,count,len(data),flush=True)
motion_tools.unregister()
