"""Generate a separate Zero Point jump demo from the user's review copy."""
from pathlib import Path
import bpy,sys,math
from mathutils import Vector as V, Quaternion
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
from motion_tools import physics as ph
addon.register()
ctx=bpy.context
s=ctx.scene
rig=ctx.object
pb=rig.pose.bones
ad=rig.animation_data
assert ad.action.name=='Vault'
s.frame_set(1)
ad.action.use_fake_user=True
base=ad.action.copy()
base.name='Jump | Draft'
base.use_fake_user=True
ad.action=base
for fc in base.layers[0].strips[0].channelbag(ad.action_slot).fcurves:
    value=fc.evaluate(1)
    fc.keyframe_points.clear()
    fc.keyframe_points.insert(1,value)
    fc.update()
# Explicit neutral helper keys keep both demo actions independently switchable.
for n in ('ik_foot_l','ik_foot_r','ik_hand_l','ik_hand_r'):
    pb[n].keyframe_insert(data_path='location',frame=1,group=n)
s.frame_start,s.frame_end=1,45
s.render.fps=30
s.render.fps_base=1
s.use_gravity=True
s.gravity=(0,0,-9.81)
cfg=s.mt_physics
cfg.start,cfg.end=13,31
cfg.show=True


def key(name,frame,head,angle):
    b=pb[name]
    rest=b.bone
    rot=rest.matrix_local.to_3x3()
    b.location=rot.inverted()@(V(head)-rest.head_local)
    b.rotation_quaternion=rot.to_quaternion().inverted() @ Quaternion((1,0,0),angle) @ rot.to_quaternion()
    for prop in ('location','rotation_quaternion'):
        b.keyframe_insert(data_path=prop,frame=frame,group=name)


# The root translates the whole character. Hands sweep back in anticipation,
# then rise on takeoff. The draft deliberately has an underpowered flight.
for f,hip,lean,hand_y,hand_z,tuck in [
    (1,.975,.03,-.16,.99,0),(8,.71,.42,.19,.82,0),(13,.986,.07,-.42,1.39,0),
    (17,.93,.13,-.45,1.54,.13),(22,.89,.22,-.48,1.46,.25),
    (27,.92,.17,-.46,1.28,.12),(31,.97,.10,-.32,1.13,0),
    (35,.70,.40,-.37,.87,0),(41,.93,.12,-.2,.99,0),(45,.975,.03,-.16,.99,0)]:
    u=min(1,max(0,(f-13)/18))
    key('root',f,(0,-1.5*u,4*.235*u*(1-u)),0)
    key('CTRL_COG',f,(0,.035 if hip<.8 else -.025,hip),lean)
    for side,sign in [('l',1),('r',-1)]:
        key('CTRL_leg_ik_'+side,f,(sign*.135,-.02-.56*tuck,.105+tuck),-.6*tuck)
        key('CTRL_leg_pole_'+side,f,(sign*.17,-.65,.53),0)
        key('CTRL_arm_ik_'+side,f,(sign*.285,hand_y,hand_z),0)
        key('CTRL_arm_pole_'+side,f,(sign*.56,.18,1.12),0)
for fc in base.layers[0].strips[0].channelbag(ad.action_slot).fcurves:
    if fc.data_path=='pose.bones["root"].location':
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'
        fc.update()
s.frame_set(22)
assert bpy.ops.motion_tools.physics(mode='ARC')=={'FINISHED'}
data=ph.cached(s,rig,cfg)
print('DRAFT',data['runs'],data['peak'],data['change'],data['top'],flush=True)
assert bpy.ops.motion_tools.physics(mode='APPLY')=={'FINISHED'}
ad.action.name='Jump | Gravity corrected'
for f,label in [(1,'Ready'),(8,'Load'),(13,'Takeoff'),(22,'Apex'),(31,'Land'),(35,'Absorb'),(45,'Recover')]:
    s.timeline_markers.new(label,frame=f)
for f in (1,8,13,14,22,30,31,35,45):
    s.frame_set(f)
    point=ph.analyze(rig,cfg)
    print(f,point.state,point.feet,point.clearance,point.margin,point.center,flush=True)
s.frame_set(22)
bpy.ops.motion_tools.select_control(target='CTRL_COG')
for area in ctx.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.shading.type='SOLID'
        sp.shading.single_color=(.73,.82,.92)
        sp.shading.color_type='SINGLE'
        sp.overlay.show_floor=True
        sp.overlay.show_cursor=False
        sp.overlay.show_relationship_lines=False
        sp.region_3d.view_rotation=V((5,1.6,-1.3)).to_track_quat('-Z','Y')
        sp.region_3d.view_location=(0,-.75,1.05)
        sp.region_3d.view_distance=3.45
        sp.region_3d.view_perspective='ORTHO'
        sp.show_region_ui=False
ctx.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Jump.blend'))
addon.unregister()
