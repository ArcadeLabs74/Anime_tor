"""Repeat the jump draft and add known sideways foot drift in each stance."""
import sys,bpy,math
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
assert ad.action.name=='Jump | Gravity corrected'
ad.action.use_fake_user=True
ad.action=bpy.data.actions['Jump | Draft']
base=ad.action
base.use_fake_user=True
draft=base.copy()
draft.name='Double jump | Draft'
ad.action=draft
bag=base.layers[0].strips[0].channelbag(ad.action_slot)
for old in bag.fcurves:
    if len(old.keyframe_points)<2:
        continue
    path=old.data_path
    index=old.array_index
    fc=draft.fcurve_ensure_for_datablock(rig,path,index=index)
    samples=[old.evaluate(t) for t in range(1,46)]
    if 'CTRL_leg_ik_' in path and path.endswith('.location'):
        side='l' if 'CTRL_leg_ik_l' in path else 'r'
        axis=rig.pose.bones['CTRL_leg_ik_'+side].bone.matrix_local.to_3x3().inverted()@V((.022 if side=='l' else -.014,0,0))
        for a,b in [(1,13),(31,45)]:
            for t in range(a,b+1):
                samples[t-1]+=axis[index]*math.sin(math.pi*(t-a)/(b-a))**2
    offset=samples[-1]-samples[0] if '["root"]' in path else 0
    fc.keyframe_points.clear()
    for i,value in enumerate(samples+[v+offset for v in samples[1:]],1):
        k=fc.keyframe_points.insert(i,value,options={'FAST'})
        k.interpolation='LINEAR'
    fc.update()
s.frame_start=s.mt_physics.start=1
s.frame_end=s.mt_physics.end=89
s.mt_physics.show=False
s.timeline_markers.clear()
for f in (13,57):
    for delta,name in [(0,'Takeoff'),(9,'Apex'),(18,'Land'),(21,'Absorb')]:
        s.timeline_markers.new(name,frame=f+delta)
s.frame_set(22)
run=bpy.ops.motion_tools.advanced
assert run(mode='PREVIEW')=={'FINISHED'}
print(rig.mt_advanced.summary,flush=True)
assert run(mode='KEEP')=={'FINISHED'}
ad.action.name='Double jump | Corrected'
for area in ctx.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.region_3d.view_location=(0,-1.55,1.14)
        sp.region_3d.view_distance=4.3
        sp.region_3d.view_rotation=V((6,1.7,-1.1)).to_track_quat('-Z','Y')
        sp.overlay.show_bones=False
        sp.overlay.show_floor=True
        sp.shading.show_cavity=True
        sp.show_region_ui=False
ctx.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Auto-Physics.blend'))
addon.unregister()
