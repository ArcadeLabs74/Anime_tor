"""Two plants, animated roll, contact review and key preservation."""
from pathlib import Path
import sys
import bpy
import math
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import motion_tools as addon
addon.register()
ctx = bpy.context
s = ctx.scene
s.frame_start, s.frame_end = 1, 26
s.render.fps = 24
bpy.ops.object.armature_add(enter_editmode=True)
rig = ctx.object
edit = rig.data.edit_bones
ctrl = edit[0]
ctrl.name = 'Foot IK'
ctrl.tail = (0,1,0)
for name, y in [('Heel',0),('Toe',1)]:
    m = edit.new(name)
    m.head, m.tail = (0,y,0),(0,y,.1)
    m.parent = ctrl
edit.active = ctrl
bpy.ops.object.mode_set(mode='POSE')
foot = ctx.active_pose_bone
cfg = foot.motion_contact
cfg.heel, cfg.toe = 'Heel', 'Toe'
foot.rotation_mode = 'XYZ'
for f in (1,3,4,7,10,11,14,15,21,22,26):
    x = f*.005
    if 4 <= f <= 10:
        z, roll = 0,.2
    elif 15 <= f <= 21:
        z, roll = math.sin(.2),-.2
    else:
        z, roll = .4,0
    foot.location = (x,0,z)
    foot.rotation_euler.x = roll
    foot.rotation_euler.z = f*.003
    for path in ['location','rotation_euler']:
        foot.keyframe_insert(path,frame=f)
action = rig.animation_data.action
for fc in action.layers[0].strips[0].channelbag(rig.animation_data.action_slot).fcurves:
    for k in fc.keyframe_points:
        k.interpolation='LINEAR'
s.frame_set(12,subframe=.25)


def scan():
    assert bpy.ops.motion_tools.scan() == {'FINISHED'}
    found = [(row.start,row.end,row.pivot) for row in cfg.spans]
    assert found == [(4,10,'HEEL'), (15,21,'TOE')],found


def at(f, name='Heel'):
    s.frame_set(f)
    return rig.pose.bones[name].head.copy()


scan()
assert rig.animation_data.action == action and s.frame_current_final == 12.25
assert bpy.ops.motion_tools.apply_contacts() == {'FINISHED'}
assert s.frame_current_final == 12.25
for a,b,name in [(4,10,'Heel'),(15,21,'Toe')]:
    anchor = at(a,name)
    assert max((at(f,name)-anchor).length for f in range(a,b+1)) < 1e-6
assert abs(at(11).x - (.055-.03*20/27)) < 1e-6
assert abs(at(13).x-.065)>1e-5
print('PASS two plants, heel / toe markers, animated roll and release')
rig.animation_data.action = action
scan()
assert bpy.ops.motion_tools.jump(frame=cfg.spans[1].start) == {'FINISHED'}
assert s.frame_current == 15
cfg.spans[1].enabled=False
cfg.protect=True
assert bpy.ops.motion_tools.apply_contacts() == {'FINISHED'}
for f in (4,7,10,15,16,17,18,19,20,21):
    assert abs(at(f).x-f*.005)<1e-6, f
assert at(6).x < .03-1e-5
print('PASS checked intervals, retained keyed poses and adjusted breakdowns')
rig.animation_data.action = action
cfg.manual=True
cfg.mode='TOE'
s.motion_start,s.motion_end=15,21
cfg.protect=False
assert bpy.ops.motion_tools.scan() == {'FINISHED'}
assert len(cfg.spans)==1 and cfg.spans[0].pivot=='TOE'
assert bpy.ops.motion_tools.apply_contacts() == {'FINISHED'}
assert (at(21,'Toe')-at(15,'Toe')).length < 1e-6
assert abs(at(22).x-.11)>1e-5 and abs(at(24).x-.12)<1e-6
print('PASS forced toe pivot and manual release')
addon.unregister()
