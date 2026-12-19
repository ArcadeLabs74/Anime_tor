"""Blender 5.2 trajectory regression tests."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import motion_tools as addon
from motion_tools import trajectory as tr
addon.register()
c = bpy.context
scene = c.scene
cfg = scene.motion_path_settings
cmd = bpy.ops.motion_tools.path
scene.use_preview_range=True
scene.frame_preview_start,scene.frame_preview_end=2,8
cube = c.object
for f,x in [(2,0),(5,3),(8,6)]:
    cube.location.x=x
    cube.keyframe_insert('location',frame=f)
scene.frame_set(4,subframe=.5)
assert cmd(command='BUILD')=={'FINISHED'}
data=tr._cache[scene.session_uid]
path=data['path']
assert path.keys == [2,5,8] and abs(path.length-6)<1e-6
assert scene.frame_current_final==4.5
cfg.keys_only=True
assert tr.markers(path,cfg)==[2,5,8]
cfg.keys_only=False
cfg.step=4
assert tr.markers(path,cfg)==[2,6,8]
cmd(command='PREV')
assert scene.frame_current==2
cmd(command='PREV')
assert scene.frame_current==8
cmd(command='NEXT')
assert scene.frame_current==2
cmd(command='PIN')
cfg.custom=True
cfg.start,cfg.end=20,25
cmd(command='BUILD')
assert tr._cache[scene.session_uid]['peak'] is None
print('PASS object, timing, markers, subframe, key wrap and disjoint comparison')
bpy.ops.object.armature_add(enter_editmode=True)
rig=c.object
bones=rig.data.edit_bones
root=bones[0]
tip=bones.new('Target')
tip.head,tip.tail=(1,0,0),(1,1,0)
tip.parent=root
bones.active=tip
bpy.ops.object.mode_set(mode='POSE')
pb=c.active_pose_bone
pb.parent.rotation_mode='XYZ'
rig.scale=(1.5,1.5,1.5)
for f in (1,9):
    pb.parent.rotation_euler.z=f*.1
    pb.parent.keyframe_insert('rotation_euler',frame=f)
    pb.location.x=.01*f
    pb.keyframe_insert('location',frame=f)
cfg.part='PARENT'
cfg.start,cfg.end=1,9
scene.frame_set(5)
cmd(command='BUILD')
data=tr._cache[scene.session_uid]
assert data['ref'] is None
assert (data['path'].tracks['PARENT'][4]-rig.matrix_world@pb.parent.head).length<1e-6
cfg.part='BOTH'
cmd(command='BUILD')
cmd(command='PIN')
old=rig.animation_data.action
delta=Vector((.12,-.08,.05))
assert bpy.ops.motion_tools.path_offset(delta=delta)=={'FINISHED'}
data=tr._cache[scene.session_uid]
assert rig.animation_data.action!=old and old.use_fake_user
for track in ('HEAD','TAIL'):
    assert (data['path'].tracks[track][4]-data['ref'].tracks[track][4]-delta).length<1e-5
assert data['path'].keys==[1,5,9] and data['ref'].keys==[1,9]
assert abs(data['peak'][0]-delta.length)<1e-5
scene.frame_set(1)
cmd(command='PEAK')
assert scene.frame_current==5
cmd(command='DROP')
assert data['ref'] is None and data['peak'] is None
cmd(command='CLEAR')
assert not tr._cache
cmd(command='BUILD')
bpy.ops.wm.open_mainfile(filepath=str(Path(__file__).resolve().parents[1]/'Footwork.blend'))
assert not tr._cache
addon.unregister()
assert tr.clear_cache not in bpy.app.handlers.undo_post
assert not hasattr(bpy.types.Scene,'motion_path_settings')
print('PASS parent, endpoints, world edit, reference, peak jump, reload and unregister')
