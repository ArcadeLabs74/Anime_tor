"""Run on the demo in a fresh background Blender. Never saves the Blender file."""
from pathlib import Path
import sys,json
import bpy
from mathutils import Vector
assert bpy.app.background
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root))
import motion_tools
from motion_tools import multipose as mp, cascadeur_bridge as cb
motion_tools.register()
ctx=bpy.context
bpy.ops.wm.open_mainfile(filepath=str(root/'Zero-Point-Multi-Pose.blend'))
rig=ctx.object
ad=rig.animation_data
cfg=rig.mt_multi
ad.action=neutral=bpy.data.actions['Pose | Neutral']
ctx.scene.frame_set(13)
def call(op):
    assert bpy.ops.motion_tools.multi_pose(operation=op)=={'FINISHED'}
call('STATUS')
count=len(bpy.data.actions)
original=cb.request('/health')['scenes']
arm=sum(rig.pose.bones[n].length for n in ('upperarm_l','lowerarm_l'))
for case in json.loads((root/'evidence/pose21-cascadeur.json').read_text())['cases']:
    print('Testing',case['name'],flush=True)
    for key in mp.KEYS.values():
        control=getattr(cfg,key)
        control.mode='PIN' if key in case['pins'] else 'FREE'
        if key in case['moves']:
            control.mode='MOVE'
            control.delta=Vector(case['moves'][key])*(arm*.65)
    old=mp.endpoints(rig)
    call('LIVE')
    assert cfg.trial and cfg.trial!=neutral and cfg.error<mp.TOL and cfg.bridge_job
    print(cfg.bridge_job,cfg.error,'COG shift',list(mp.endpoints(rig)[mp.COG]-old[mp.COG]),flush=True)
    call('DISCARD')
    assert ad.action==neutral and len(bpy.data.actions)==count
    assert max((mp.endpoints(rig)[k]-v).length for k,v in old.items())<1.e-5
    assert cb.request('/health')['scenes']==original
call('REACH')
call('LIVE')
call('KEEP')
assert ad.action!=neutral and not cfg.trial
print('Live bridge passed',flush=True)
