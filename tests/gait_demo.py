"""Build a terrain walk and a shorter, faster synthetic running take."""
from pathlib import Path
import bpy,sys,math
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
addon.register()
c=bpy.context
s=c.scene
r=c.object
ad=r.animation_data
assert ad.action.name=='Walk | Grounded'
grounded=ad.action
grounded.use_fake_user=True
opt=r.mt_gait
flat=bpy.data.actions['Walk | Flat']
run=flat.copy()
run.name='Run | Draft'
run.use_fake_user=True
ad.action=run
bag=run.layers[0].strips[0].channelbag(ad.action_slot)
for fc in bag.fcurves:
    if not fc.data_path.endswith('.location') or len(fc.keyframe_points)<2:
        continue
    name=fc.data_path.split('"')[1]
    axis=(r.pose.bones[name].bone.matrix_local.to_3x3().inverted()@V((0,0,1)))[fc.array_index]
    values=[]
    for i in range(41):
        v=fc.evaluate(1+i*1.6)
        # Both feet leave the floor around each exchange. Preserve the start and finish.
        air=max(0,1-(min(i%10,10-i%10)/2.5)**2) if 3<=i<=37 else 0
        if 'leg_ik' in name or name=='CTRL_COG':
            v+=axis*.065*air
        values.append(v)
    fc.keyframe_points.clear()
    for j,v in enumerate(values,1):
        k=fc.keyframe_points.insert(j,v,options={'FAST'})
        k.interpolation='LINEAR'
    fc.update()
s.mt_physics.end=41
opt.terrain=False
opt.stride=.92
def correct(name):
    before,after,events,peak,gain=addon.locomotion.preview(c,r)
    print(r.mt_advanced.summary,opt.landings,flush=True)
    addon.advanced.finish(c,r,True)
    ad.action.name=name
    return events
correct('Run | Corrected')
s.mt_physics.end=65
opt.stride=1
opt.terrain=True
ad.action=grounded
events=correct('Walk | Locomotion')
s.timeline_markers.clear()
for i,side in events:
    s.timeline_markers.new('Land '+side,frame=i+1)
s.frame_set(25)
s.mt_physics.show=False
c.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Locomotion.blend'))
ad.action=bpy.data.actions["Run | Corrected"]
s.mt_terrain.mesh.hide_set(True)
s.mt_terrain.mesh.hide_render=True
s.timeline_markers.clear()
s.frame_end=s.mt_physics.end=41
opt.terrain=False
opt.stride=.92
s.frame_set(13)
bpy.ops.wm.save_as_mainfile(filepath=str(root/"Zero-Point-Run.blend"))
addon.unregister()
