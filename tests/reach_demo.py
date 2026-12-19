"""Create a new 25-frame Reach example using the first Vault pose as a base."""
import sys,bpy
from pathlib import Path
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools
motion_tools.register()
c=bpy.context
scene=c.scene
rig=c.object
assert rig.animation_data.action.name=='Vault'
ad=rig.animation_data
scene.frame_set(1)
source=ad.action
source.use_fake_user=True
base=source.copy()
base.use_fake_user=False
ad.action=base
curves=base.layers[0].strips[0].channelbag(ad.action_slot).fcurves
for fc in curves:
    value=fc.evaluate(1)
    fc.keyframe_points.clear()
    for f in (1,25):
        fc.keyframe_points.insert(f,value)
    fc.update()
scene.frame_start,scene.frame_end=1,25
scene.frame_set(13)
assert bpy.ops.motion_tools.select_control(target='CTRL_arm_ik_l')=={'FINISHED'}
tips={k:rig.pose.bones[lower].tail.copy() for k,(_,lower) in motion_tools.posing.LIMBS.items()}
delta=(.24,-.23,.57)
assert bpy.ops.motion_tools.auto_pose(delta=delta)=={'FINISHED'}
ad.action.name='Reach | Auto Pose'
bpy.data.actions.remove(base)
for f in (1,13,25):
    scene.frame_set(f)
    for k,(_,lower) in motion_tools.posing.LIMBS.items():
        expected=tips[k]+(V(delta) if k=='CTRL_arm_ik_l' and f==13 else V())
        assert (rig.pose.bones[lower].tail-expected).length<.0005
scene.frame_set(13)
scene.mt_ghost.step=12
scene.mt_ghost.spread=1.1
for area in c.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.region_3d.view_rotation=V((-2,6,-1)).to_track_quat('-Z','Y')
        sp.region_3d.view_location=(0,-.12,.83)
        sp.region_3d.view_distance=2.65
        sp.overlay.show_floor=False
        sp.show_region_ui=False
c.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Auto-Pose.blend'))
print('PASS Reach file',list(bpy.data.actions.keys()))
motion_tools.unregister()
