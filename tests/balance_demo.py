"""Build a Zero Point supported sideways weight shift on an independent action."""
from pathlib import Path
import bpy,sys
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
from motion_tools import dynamics as dyn
addon.register()
c=bpy.context
s=c.scene
rig=c.object
ad=rig.animation_data
assert ad.action.name=='Jump | Gravity corrected'
s.frame_set(1)
ad.action.use_fake_user=True
base=ad.action.copy()
base.name='Lean | Draft'
base.use_fake_user=True
ad.action=base
for fc in base.layers[0].strips[0].channelbag(ad.action_slot).fcurves:
    val=fc.evaluate(1)
    fc.keyframe_points.clear()
    fc.keyframe_points.insert(1,val)
    fc.update()
p=rig.pose.bones
def place(n,v,f):
    b=p[n]
    b.location=b.bone.matrix_local.to_3x3().inverted()@(V(v)-b.bone.head_local)
    b.keyframe_insert(data_path='location',frame=f,group=n)
for f,x in [(1,0),(9,0),(19,.21),(26,.21),(36,0),(45,0)]:
    place('CTRL_COG',(x,-.04,.87),f)
    for side,k in [('l',1),('r',-1)]:
        place('CTRL_arm_ik_'+side,(k*.29+.7*x,-.24,1.1),f)
        place('CTRL_leg_ik_'+side,(k*.105,-.025,.105),f)
s.timeline_markers.clear()
for f,title in [(1,'Stance'),(9,'Shift'),(19,'Lean'),(26,'Return'),(36,'Settle')]:
    s.timeline_markers.new(title,frame=f)
s.mt_physics.start,s.mt_physics.end=1,45
s.frame_set(15)
# The hand passes through a non-rendering wire box for collision review.
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.mesh.primitive_cube_add(size=1,location=(.525,-.25,1.08))
box=c.object
box.name='Practice obstacle'
box.dimensions=(.095,.145,.16)
box.display_type='WIRE'
box.hide_render=True
s.mt_dynamics.obstacle=box
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True)
c.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='POSE')
run=bpy.ops.motion_tools.dynamics
assert run(mode='SCAN')=={'FINISHED'}
src,_=dyn.active(s,rig)
print('Source',dyn.outside(src),dyn.score(src),dyn.alerts(src,1),flush=True)
assert run(mode='PREVIEW')=={'FINISHED'}
src,trial=dyn.active(s,rig)
print('Preview',dyn.outside(trial),dyn.score(trial),flush=True)
for f,(a,b) in enumerate(zip(src,trial),1):
    if min(a.margin,b.margin)<0: print(f,round(a.margin,4),round(b.margin,4),[round(x,3) for x in b.prediction],flush=True)
assert run(mode='APPLY')=={'FINISHED'}
ad.action.name='Lean | Balanced'
balanced=ad.action
balanced.use_fake_user=True
s.mt_dynamics.task='l'
assert run(mode='PREVIEW')=={'FINISHED'}
assert run(mode='APPLY')=={'FINISHED'}
ad.action.name='Lean | Hand clear'
ad.action.use_fake_user=True
ad.action=balanced
s.mt_dynamics.task='BODY'
s.frame_set(15)
for a in c.screen.areas:
    if a.type=='VIEW_3D':
        sp=a.spaces.active
        sp.region_3d.view_rotation=V((-1,5,-1.7)).to_track_quat('-Z','Y')
        sp.region_3d.view_location=(.06,-.1,.82)
        sp.region_3d.view_distance=2.65
        sp.show_region_ui=False
        sp.overlay.show_bones=True
c.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Balance.blend'))
addon.unregister()
