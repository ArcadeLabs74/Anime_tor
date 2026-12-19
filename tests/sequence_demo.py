"""Create the playback example and optional Workbench frames in a separate process."""
from pathlib import Path
import sys

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import motion_tools as addon

addon.register()
ctx = bpy.context
ctx.preferences.filepaths.save_version = 0
bpy.ops.wm.open_mainfile(filepath=str(root / 'Zero-Point-Rhythm-Run.blend'))
s, r = ctx.scene, ctx.object
assert bpy.ops.motion_tools.arrange(edit='PRESET') == {'FINISHED'}
assert bpy.ops.motion_tools.sequence() == {'FINISHED'}
r.mt_gait.landings = ''
s.timeline_markers.clear()


# A fixed scale and tracks on the floor make foot slip and travel visible.
def surface(name, color, rects):
    mesh = bpy.data.meshes.new(name)
    vertices, faces = [], []
    for x, y, w, h, z in rects:
        first = len(vertices)
        vertices.extend([(x, y, z), (x+w, y, z), (x+w, y+h, z), (x, y+h, z)])
        faces.append(tuple(range(first, first+4)))
    mesh.from_pydata(vertices, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    obj.color = (*color, 1)
    obj.hide_select = True
    s.collection.objects.link(obj)

surface('Floor', (.044, .068, .11), [(-40, -40, 80, 80, -.001)])
surface('Lane', (.078, .119, .172), [(-.55, -18, 1.1, 30, -.0005)])
surface('Distance marks', (.22, .33, .43),
        [(x, -12, .009, 19, 0) for x in (-.55, .55)] +
        [(-.55, n*.25, .09 if n%4 else .19, .012, 0) for n in range(-40, 16)])
surface('Metre marks', (.13, .72, .65),
        [(-.6, n, .06, .023, .0002) for n in range(-10, 4)])
bpy.data.objects['Alpha_Surface'].color = (.68, .86, 1.0, 1)
bpy.data.objects['Alpha_Joints'].color = (.04, .175, .235, 1)
s.render.engine = 'BLENDER_WORKBENCH'
s.render.resolution_x, s.render.resolution_y = 960, 540
s.render.resolution_percentage = 100
s.render.image_settings.file_format = 'PNG'
s.render.image_settings.compression = 10
s.render.film_transparent = False
s.view_settings.exposure = .7
s.display.render_aa = 'FXAA'
s.display.light_direction = (-.45, -.27, .85)
s.world = bpy.data.worlds.new("Stage")
s.world.color = (.044, .068, .11)
s.view_settings.view_transform = 'Standard'

def shade(shading):
    shading.type = 'SOLID'
    shading.light = 'STUDIO'
    shading.studio_light = 'paint.sl'
    shading.color_type = 'OBJECT'
    shading.show_shadows = True
    shading.shadow_intensity = .58
    shading.show_specular_highlight = True
    shading.show_object_outline = False

shade(s.display.shading)
cam = bpy.data.objects.new('Sequence review', bpy.data.cameras.new('Sequence review'))
s.collection.objects.link(cam)
s.camera = cam
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 4.92
delta = Vector((-7, -2.7, 1.65))
cam.rotation_euler = (-delta).to_track_quat('-Z', 'Y').to_euler()
cam.location = delta + Vector((0, -.28, 1.06))
follow = cam.constraints.new('COPY_LOCATION')
follow.target = r
follow.subtarget = 'root'
follow.use_x = follow.use_z = False
follow.use_offset = True
for area in ctx.screen.areas:
    if area.type == 'VIEW_3D':
        space = area.spaces.active
        shade(space.shading)
        space.overlay.show_overlays = False
        space.show_region_ui = False
        space.region_3d.view_perspective = 'CAMERA'
        space.region_3d.view_camera_zoom = 12
        space.region_3d.view_camera_offset = (0, 0)
s.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(root / 'Zero-Point-Sequence.blend'))
if '--' in sys.argv:
    # Use an eased dolly in the exported video. The editable scene follows any new sequence.
    cam.constraints.remove(follow)
    for frame, y in [(1, -.68), (52, -1.58), (90, -2.6), (120, -3.33),
                     (143, -3.82), (165, -4.34), (s.frame_end, -4.34)]:
        cam.location = delta + Vector((0, y, 1.06))
        cam.keyframe_insert('location', frame=frame)
    dest = Path(sys.argv[sys.argv.index('--')+1])
    dest.mkdir(parents=True, exist_ok=True)
    s.render.filepath = str(dest / 'frame-')
    if '--sample' in sys.argv:
        s.frame_end = 3
    bpy.ops.render.render(animation=True)
addon.unregister()
