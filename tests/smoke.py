import bpy, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import motion_tools as addon
addon.register()
bpy.ops.object.armature_add()
c = bpy.context
rig = c.object
for frame, x in [(8, 0), (12, .04), (16, 0)]:
    rig.location = (x, 0, x * 10)
    rig.keyframe_insert(data_path='location', frame=frame)
bpy.ops.object.mode_set(mode='POSE')
c.scene.frame_set(3, subframe=.5)
assert bpy.ops.motion_tools.drift() == {'FINISHED'}
assert "0.04000 BU at frame 12" in c.window_manager.motion_result
assert c.scene.frame_current_final == 3.5
original = rig.animation_data.action
assert bpy.ops.motion_tools.lock() == {"FINISHED"}
assert rig.animation_data.action != original and original.use_fake_user
assert c.scene.frame_current_final == 3.5
assert addon.measure(c, rig, "Bone", 8, 16)[0] < 1e-6
addon.unregister()
assert not hasattr(c.scene, 'motion_start')
print('PASS drift and cleanup')
