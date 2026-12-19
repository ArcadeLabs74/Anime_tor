"""Compare a single blocked step, linear motion and a learned inbetween pass."""
import sys,bpy
from pathlib import Path
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
addon.register()
ctx=bpy.context
s=ctx.scene
rig=ctx.object
ad=rig.animation_data
assert ad.action.name=='Walk | Grounded'
ad.action.use_fake_user=True
source=bpy.data.actions['Walk | Flat']
source.use_fake_user=True
ad.action=source.copy()
base=ad.action
base.name='Step | Two keys'
base.use_fake_user=True
s.frame_start=1
s.frame_end=17
s.mt_terrain.mesh.hide_set(True)
s.mt_terrain.mesh.hide_render=True
s.timeline_markers.clear()
for f,title in [(1,'Start'),(9,'Passing'),(17,'Plant')]:
    s.timeline_markers.new(title,frame=f)
for fc in base.layers[0].strips[0].channelbag(ad.action_slot).fcurves:
    a,b=fc.evaluate(1),fc.evaluate(17)
    fc.keyframe_points.clear()
    for f,v in ((1,a),(17,b)):
        point=fc.keyframe_points.insert(f,v)
        point.interpolation='CONSTANT'
    fc.update()
s.frame_set(9)
opt=rig.mt_between
run=bpy.ops.motion_tools.between
assert run(mode='RANGE')=={'FINISHED'}
for name,mix,ease,lift in [('Linear',0.,0.,0.),('Learned',1.,.65,.105)]:
    ad.action=base
    s.frame_set(9)
    opt.mix,opt.ease,opt.lift=mix,ease,lift
    assert run(mode='PREVIEW')=={'FINISHED'}
    print(name,opt.summary,flush=True)
    assert run(mode='KEEP')=={'FINISHED'}
    ad.action.name='Step | '+name
for area in ctx.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.region_3d.view_location=(0,-.25,.84)
        sp.region_3d.view_rotation=V((-4,3,-.9)).to_track_quat('-Z','Y')
        sp.region_3d.view_distance=2.85
        sp.overlay.show_floor=True
        sp.overlay.show_bones=False
s.frame_set(9)
ctx.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Inbetweens.blend'))
addon.unregister()
