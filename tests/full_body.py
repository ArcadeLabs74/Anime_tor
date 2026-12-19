"""Create the full-body practice file with Blender factory startup."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector as V
root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
addon.register()
ctx=bpy.context
s=ctx.scene
s.render.fps=24
s.frame_start,s.frame_end=1,49
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
assert bpy.ops.motion_tools.character()=={'FINISHED'}
rig=ctx.object
p=rig.pose.bones
assert len(p)==62
assert all((b.head-b.bone.head_local).length<.001 for b in p)
assert ctx.active_pose_bone.name=='Foot IK.L'
assert len([b for b in p if b.custom_shape])==18
print('PASS rest position, selection and shapes',flush=True)
s.tool_settings.use_keyframe_insert_auto=False
s.frame_set(1)


def pose(name,f,offset=(0,0,0),angles=(0,0,0)):
    b=p[name]
    b.location=b.bone.matrix_local.to_3x3().inverted() @ V(offset)
    b.rotation_euler=angles
    for prop in ['location','rotation_euler']:
        b.keyframe_insert(prop,frame=f,group=name)


# Low athletic ready stance, then shift weight and lift the opposite foot.
for f,amount in [(1,0),(7,.55),(13,1),(19,.55),(25,0),(31,-.55),(37,-1),(43,-.55),(49,0)]:
    strength=abs(amount)
    pose('Pelvis',f,(.092*amount,.018,-.105+.042*strength),(-.065,0,0))
    pose('Chest',f,angles=(-.06,.105*amount,.01))
    pose('Head',f,angles=(.10,-.06*amount,0))
    for sx,side in [(1,'.L'),(-1,'.R')]:
        lift=max(0,-sx*amount)
        pose('Foot IK'+side,f,(sx*.035,-.095*lift,.16*lift),(.14*lift,0,0))
        pose('Hand IK'+side,f,(-sx*.11,-.20+.145*sx*amount,.30-.13*sx*amount),(-1.7,.24*sx,.1))
        pose('Elbow'+side,f,(sx*.04,0,-.035))
rig.animation_data.action.name='Side step | Weight transfer'
for f,title in [(1,'Ready'),(13,'Left support'),(25,'Center'),(37,'Right support'),(49,'Loop')]:
    s.timeline_markers.new(title,frame=f)
peak=0
detail=None
for f in range(1,50):
    s.frame_set(f)
    for side in ('.L','.R'):
        for src,dst in [('Forearm','Hand IK'),('Shin','Ankle')]:
            err=(p[src+side].tail-p[dst+side].head).length
            if err>peak:
                peak,detail=err,(f,src,side)
print('Maximum IK error',peak,detail,flush=True)
assert peak<.00001
s.frame_set(1)
s.cursor.location=(0,0,0)
for area in ctx.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.overlay.show_cursor=False
        sp.overlay.show_relationship_lines=False
        sp.overlay.show_axis_x=False
        sp.overlay.show_axis_y=False
        sp.overlay.grid_scale=.25
        sp.shading.color_type='MATERIAL'
        sp.shading.show_cavity=True
        sp.shading.cavity_type='BOTH'
        sp.shading.show_specular_highlight=True
        sp.show_region_ui=False
        rv=sp.region_3d
        rv.view_rotation=V((-2,7,-1.5)).to_track_quat('-Z','Y')
        rv.view_distance=2.27
        rv.view_location=(0,0,.88)
        rv.view_perspective='ORTHO'
ctx.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Full-Body.blend'))
addon.unregister()
