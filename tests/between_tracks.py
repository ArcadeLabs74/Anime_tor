"""Read one CMU motion in a factory Blender process, sampling at 30 fps."""
import sys,bpy,math,hashlib
from pathlib import Path
from mathutils import Quaternion
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from motion_tools import mocap
src,out=map(Path,sys.argv[-2:])
ctx=bpy.context
ctx.scene.render.fps=30
ctx.scene.render.fps_base=1
poses=mocap.capture(ctx,mocap.import_file(src))
hips,chains=poses[0]
axis=chains[2][0]-chains[3][0]
orient=Quaternion((0,0,1),-math.atan2(axis.y,axis.x))
length=sum((a-b).length for a,b in zip(chains[2],chains[2][1:]))
tracks=[]
for center,pose in poses[10:]:
    tracks.append([tuple((orient@(p-hips))/length) for p in (center,*(chain[2] for chain in pose))])
x=np.array(tracks,dtype='f')
assert np.isfinite(x).all()
np.savez_compressed(out,xyz=x,sha=hashlib.sha256(src.read_bytes()).hexdigest())
print('PASS',src,len(x))
