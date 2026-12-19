"""Run with Blender in background mode. Save 30 Hz world-space joint tracks."""
import bpy,sys,json,numpy as np,math,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[2]
base=root/'training-data/overnight'
sys.path.insert(0,str(root))
from motion_tools import mocap
assert bpy.app.background
out=base/'tracks'
out.mkdir(exist_ok=True)
for file in sorted((base/'raw').glob('ref*.bvh')):
    name=file.stem[3:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.fps=30
    rig=mocap.import_file(file)
    mocap.mapping(rig)
    names=[b.name for b in rig.pose.bones]
    start,end=rig.animation_data.action.frame_range
    data=[]
    for i in range(math.ceil(start)+3,math.floor(end)+1):
        s.frame_set(i)
        data.append([tuple(rig.matrix_world@rig.pose.bones[n].head) for n in names])
    data=np.array(data,dtype='f')
    assert len(data)>5 and np.isfinite(data).all()
    np.savez_compressed(out/(name+'.npz'),xyz=data,names=names,fps=30,source=hashlib.sha256(file.read_bytes()).hexdigest())
    print('READY',name,data.shape,flush=True)
