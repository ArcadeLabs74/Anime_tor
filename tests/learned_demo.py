"""Create paired hand-reach actions from one unmodified Zero Point stance."""
import bpy,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
addon.register()
ctx=bpy.context
s=ctx.scene
rig=ctx.object
ad=rig.animation_data
assert ad.action.name=='Reach | Auto Pose'
s.frame_set(1)
source=ad.action
source.use_fake_user=True
base=source.copy()
base.name='Compare | Stance'
base.use_fake_user=True
ad.action=base
for fc in base.layers[0].strips[0].channelbag(ad.action_slot).fcurves:
    value=fc.evaluate(1)
    fc.keyframe_points.clear()
    for f in (1,25):
        fc.keyframe_points.insert(f,value)
    fc.update()
assert bpy.ops.motion_tools.select_control(target='CTRL_arm_ik_l')=={'FINISHED'}
for learned in (False,True):
    ad.action=base
    s.frame_set(13)
    s.mt_pose.learned=learned
    s.mt_pose.strength=1
    assert bpy.ops.motion_tools.auto_pose(delta=(.04,-.12,.19))=={'FINISHED'}
    ad.action.name='Compare | '+('Learned' if learned else 'Geometry')
    ad.action.use_fake_user=True
    print(ad.action.name,rig.pose.bones['CTRL_COG'].head,flush=True)
s.frame_set(13)
s.timeline_markers.clear()
for f,title in [(1,'Stance'),(13,'Same wrist target'),(25,'Return')]:
    s.timeline_markers.new(title,frame=f)
ctx.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Learned.blend'))
addon.unregister()
