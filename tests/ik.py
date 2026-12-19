import sys
from pathlib import Path
import bpy
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import motion_tools as addon
addon.register()
ctx = bpy.context
bpy.ops.object.armature_add(enter_editmode=True)
rig = ctx.object
bones = rig.data.edit_bones
upper = bones[0]
upper.head, upper.tail = (0,0,1.8), (0,-.35,.9)
lower = bones.new('Shin')
lower.head, lower.tail = upper.tail, (0,0,0)
lower.parent, lower.use_connect = upper, True
target = bones.new('Ankle IK')
target.head, target.tail = (0,0,0), (0,.2,0)
bones.active = target
bpy.ops.object.mode_set(mode='POSE')
ik = rig.pose.bones['Shin'].constraints.new('IK')
ik.target, ik.subtarget, ik.chain_count = rig, 'Ankle IK', 2
foot = ctx.active_pose_bone
for f, x in [(1,0), (8,0), (12,.04), (16,.02), (24,.35)]:
    foot.location.x = x
    foot.keyframe_insert('location',frame=f)
assert bpy.ops.motion_tools.lock() == {'FINISHED'}
errors = []
for f in range(8,17):
    ctx.scene.frame_set(f)
    errors.append(rig.pose.bones['Shin'].tail.length)
assert max(errors) < .001, errors
print('PASS IK ankle peak displacement in BU',max(errors))
addon.unregister()

# Verify persistence without touching the user's project or preferences.
import tempfile
with tempfile.TemporaryDirectory() as directory:
    filename = str(Path(directory) / "roundtrip.blend")
    action_name = rig.animation_data.action.name
    rig_name = rig.name
    source_name = next(a.name for a in bpy.data.actions if a.name != action_name)
    bpy.ops.wm.save_as_mainfile(filepath=filename)
    bpy.ops.wm.open_mainfile(filepath=filename)
    rig = bpy.data.objects[rig_name]
    assert rig.animation_data.action.name == action_name
    assert bpy.data.actions[source_name].use_fake_user
    bpy.context.scene.frame_set(12)
    assert rig.pose.bones['Shin'].tail.length < .001
    rig.animation_data.action = bpy.data.actions[source_name]
    bpy.context.scene.frame_set(12)
    assert abs(rig.pose.bones['Ankle IK'].head.x - .04) < 1e-6
    print("PASS saved lock and original action")
