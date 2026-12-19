import bpy
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import motion_tools as addon
addon.register()
c = bpy.context
scene = c.scene
scene.render.fps = 24
bpy.ops.object.armature_add(enter_editmode=True)
rig = c.object
root = rig.data.edit_bones[0]
foot = rig.data.edit_bones.new('Foot.L')
foot.parent = root
foot.head = (.3, .2, .1)
foot.tail = (.3, .5, .1)
rig.data.edit_bones.active = foot
bpy.ops.object.mode_set(mode='POSE')
foot = c.active_pose_bone
parent = foot.parent
rig.scale = (1.2, 1.2, 1.2)
for bone in (parent, foot):
    bone.rotation_mode = 'XYZ'
for f in (1, 8, 12, 16, 24):
    parent.rotation_euler.y = .02 * f
    parent.keyframe_insert('rotation_euler', frame=f)
    foot.location = (.005*f, .003*f, (.1 if f in (1,24) else .001*f))
    foot.keyframe_insert('location', frame=f)
    foot.rotation_euler.z = .01*f
    foot.keyframe_insert('rotation_euler', frame=f)


def poses():
    results = {}
    for f in range(1,25):
        scene.frame_set(f)
        results[f] = rig.matrix_world @ foot.matrix
    return results


before = poses()
original = rig.animation_data.action
scene.frame_set(14, subframe=.25)
foot.lock_location[0] = True
try:
    addon.lock.lock(c, rig, foot, 8, 16)
except ValueError:
    assert rig.animation_data.action == original
else:
    raise AssertionError("Accepted locked axis")
foot.lock_location[0] = False
assert bpy.ops.motion_tools.lock() == {'FINISHED'}
assert scene.frame_current_final == 14.25
after = poses()
errors = []
for f, matrix in after.items():
    expected = before[f].copy()
    if 8 <= f <= 16:
        expected.translation.xy = before[8].translation.xy
    errors.append(max(abs(a-b) for row1,row2 in zip(matrix,expected) for a,b in zip(row1,row2)))
assert max(errors) < 1e-6, errors
rig.animation_data.action = original
assert all((m.translation-before[f].translation).length < 1e-6 for f,m in poses().items())
print('PASS 24 frames including moving parent, rotation, height, outside poses and original. Max error',max(errors))
addon.unregister()
