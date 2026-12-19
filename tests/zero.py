"""Run with -Y on the user-supplied rig. Save only the review copy."""
from pathlib import Path
import sys,bpy
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
from motion_tools import ghost
addon.register()
ctx=bpy.context
s=ctx.scene
rig=ctx.object
assert ghost.is_zero(rig)
assert bpy.ops.motion_tools.select_control(target='CTRL_COG')=={'FINISHED'}
assert ctx.active_pose_bone.name=='CTRL_COG'
ad=rig.animation_data
original=ad.action
n=len(s.objects)
s.frame_set(6,subframe=.25)
for clip in ['Ledge_Climb','Ledge_Grab','Ledge_Hang','Mantle','Vault']:
    ad.action=bpy.data.actions[clip]
    s.frame_end=int(ad.action.frame_range[1])
    assert bpy.ops.motion_tools.ghosts()=={'FINISHED'}
    d=ghost.active(ctx)
    assert d and len(d['frames'])==s.frame_end
    assert sorted(d['names'])==['Alpha_Joints','Alpha_Surface']
    assert s.frame_current_final==6.25 and len(s.objects)==n
    print(clip,s.frame_end,len(d['keys']),d['frames'][1][0][0].shape,flush=True)
assert original==ad.action
cfg=s.mt_ghost
assert ghost.pick(d,cfg,6)==[3,9]
cfg.past=False
assert ghost.pick(d,cfg,6)==[9]
cfg.past=True
cfg.mode='KEYS'
assert all(k in d['keys'] for k in ghost.pick(d,cfg,6))
cfg.mode='FIXED'
assert ghost.pick(d,cfg,1)==[15]
cfg.mode='STEP'
cfg.step=4
cfg.spread=1.06
cfg.opacity=.48
s.frame_set(6)
print('bounds',flush=True)
for f in [2,6,10]:
    for v,t in d['frames'][f]:
        print(f,v.min(0),v.max(0))
assert bpy.ops.motion_tools.path(command='BUILD')=={'FINISHED'}
assert bpy.ops.motion_tools.ghosts(clear=True)=={'FINISHED'}
assert not ghost._cache
for area in ctx.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.shading.type='SOLID'
        sp.shading.color_type='SINGLE'
        sp.shading.single_color=(.75,.8,.84)
        sp.overlay.show_cursor=False
        sp.overlay.show_relationship_lines=False
        sp.overlay.show_axis_x=False
        sp.overlay.show_axis_y=False
        sp.overlay.show_overlays=True
        sp.show_region_ui=False
        sp.region_3d.view_rotation=Vector((-3,5,-.75)).to_track_quat('-Z','Y')
        sp.region_3d.view_location=(0,-.15,.58)
        sp.region_3d.view_distance=3.2
        sp.region_3d.view_perspective='ORTHO'
ctx.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Review.blend'))
addon.unregister()
print('PASS ghost rig')
