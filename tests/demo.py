"""Build the practice scene with Blender factory startup, then test its plants."""
import bpy, sys, math
from pathlib import Path
from mathutils import Vector
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import motion_tools as addon
ctx = bpy.context
s = ctx.scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
s.frame_start, s.frame_end, s.render.fps = 1, 60, 24
bpy.ops.object.armature_add(enter_editmode=True)
rig = ctx.object
rig.name = 'Practice | Select Foot IK'
bone = rig.data.edit_bones[0]
bone.name, bone.tail = 'Foot IK', (0,1,0)
rig.data.display_type = 'STICK'
rig.show_in_front = True
bpy.ops.object.mode_set(mode='POSE')
foot = ctx.active_pose_bone
foot.rotation_mode = 'XYZ'
for f, y, z, angle in [(1,-1.35,.3,.2),(8,-.85,0,.2),(24,-.65,0,.2),
                       (30,-.35,.43,.04),(36,-.1,math.sin(.2),-.2),
                       (52,.1,math.sin(.2),-.2),(60,.55,.5,-.1)]:
    foot.location = (0,y,z)
    foot.rotation_euler.x = angle
    for prop in ['location','rotation_euler']:
        foot.keyframe_insert(prop,frame=f)
act = rig.animation_data.action
act.name = 'Practice | Sliding step'
for fc in act.layers[0].strips[0].channelbag(rig.animation_data.action_slot).fcurves:
    for k in fc.keyframe_points:
        k.interpolation='LINEAR'
bpy.ops.object.mode_set(mode='OBJECT')
navy=(.025,.05,.09,1)
mint=(.1,.86,.65,1)
cream=(.96,.9,.71,1)
orange=(1,.28,.06,1)


def finish(ob, name, color, parent=False, bevel=0):
    ob.name, ob.color = name, color
    if parent:
        ob.parent = rig
        ob.parent_type = 'BONE'
        ob.parent_bone = 'Foot IK'
        ob.location.y -= 1
    if bevel:
        mod = ob.modifiers.new('Soft edges','BEVEL')
        mod.width, mod.segments = bevel, 4
    return ob


def block(name, xyz, dims, color, parent=False, bevel=.01):
    bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
    ob = ctx.object
    ob.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(ob,name,color,parent,bevel)


block('Practice floor',(0,0,-.063),(1.55,3.65,.12),navy,bevel=.05)
for i in range(-16,17):
    for x in [-.57,.57]:
        block('Distance tick',(x,i/10,0),(.14 if i%5==0 else .06,.009,.003),cream,bevel=0)
for y,color in [(-.85,mint),(-.1+math.cos(.2),orange)]:
    block('Plant target',(0,y,0),(.92,.018,.004),color,bevel=0)
for label,y,color in [('HEEL',-.85,mint),('TOE',-.1+math.cos(.2),orange)]:
    bpy.ops.object.text_add(location=(.39,y+.04,.005),rotation=(0,0,math.pi/2))
    t = ctx.object
    t.data.body, t.data.size = label, .085
    finish(t,label,color)
block('Sole',(0,.5,.055),(.42,1.04,.11),cream,True,.05)
block('Trainer',(0,.49,.17),(.39,1.01,.2),(.04,.37,.62,1),True,.09)
block('Collar',(0,.22,.28),(.37,.46,.24),(.04,.37,.62,1),True,.09)
block('Cuff',(0,.2,.38),(.34,.37,.08),navy,True,.038)
for y in (.47,.54,.61):
    block('Lace',(0,y,.269),(.29,.028,.029),cream,True,.012)
for y,col in [(0,mint),(1,orange)]:
    block('Contact patch',(0,y,.062),(.43,.065,.08),col,True,.025)
for f,name in [(8,'Heel strike'),(24,'Lift'),(36,'Toe plant'),(52,'Release')]:
    s.timeline_markers.new(name,frame=f)
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True)
ctx.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
s.frame_set(8)
for area in ctx.screen.areas:
    if area.type=='VIEW_3D':
        sp = area.spaces.active
        sp.shading.color_type = 'OBJECT'
        sp.shading.show_cavity = True
        sp.overlay.show_floor = sp.overlay.show_axis_x = sp.overlay.show_axis_y = False
        sp.overlay.show_cursor = False
        sp.show_region_ui = True
        rv = sp.region_3d
        rv.view_rotation = Vector((-4,-.65,-2.6)).to_track_quat('-Z','Y')
        rv.view_distance = 3.5
        rv.view_location = (0,0,.1)
        rv.view_perspective = 'ORTHO'
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Footwork.blend'))
addon.register()
assert bpy.ops.motion_tools.scan() == {'FINISHED'}
spans = [(r.start,r.end,r.pivot) for r in foot.motion_contact.spans]
assert spans==[(8,24,'HEEL'),(36,52,'TOE')], spans
assert bpy.ops.motion_tools.apply_contacts() == {'FINISHED'}
for a,b,p in spans:
    for f in range(a,b+1):
        s.frame_set(f)
        pos = foot.head if p=='HEEL' else foot.tail
        if f==a:
            anchor=pos.copy()
        assert (pos-anchor).length<1e-6
print('PASS demo',spans)
addon.unregister()
