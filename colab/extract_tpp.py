"""Read only the curated third-person FBX clips. Run in a fresh Blender background session."""
from pathlib import Path
import bpy,sys,math,hashlib,json
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'bridge/overnight'))
from dataset import JOINTS
base=Path('/run/media/gopik/G-Drive/COD Assets/Zero Point Review')
clips=sorted(p for folder in ['Unity TPP Unarmed','Unity TPP Gameplay Picks']
             for p in (base/folder).rglob('*.fbx'))
cache=root/'training-data/overnight/tpp'
cache.mkdir(exist_ok=True)
names=['spine_03' if n=='spine_04' else n for n in JOINTS]
report={}
for p in clips:
    key=str(p.relative_to(base))
    if 'upper' in p.stem.lower():
        report[key]='upper only'
        continue
    sha=hashlib.sha256(p.read_bytes()).hexdigest()
    target=cache/(sha+'.npz')
    if target.exists():
        report[key]=sha
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.render.fps=30
    try:
        bpy.ops.import_scene.fbx(filepath=str(p),use_image_search=False,use_anim=True)
        rig,=[o for o in sc.objects if o.type=='ARMATURE' and o.animation_data and o.animation_data.action]
        start,end=rig.animation_data.action.frame_range
        if end-start<2 or end-start>3000:
            raise ValueError('clip length')
        xyz=[]
        for frame in range(math.ceil(start),math.floor(end+.001)+1):
            sc.frame_set(frame)
            ev=rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
            xyz.append([tuple(ev.matrix_world@ev.pose.bones[n].head) for n in names])
        xyz=np.array(xyz,dtype='f')
        if not np.isfinite(xyz).all():
            raise ValueError('nonfinite track')
        np.savez_compressed(target,xyz=xyz)
        report[key]=sha
    except Exception as e:
        report[key]='Skipped '+str(e)
    if len(report)%20==0: print('Processed',len(report),'of',len(clips),flush=True)
(cache/'index.json').write_text(json.dumps(report,indent=2))
print('Finished',len(report),'files',len(set(v for v in report.values() if len(v)==64)),'tracks')
