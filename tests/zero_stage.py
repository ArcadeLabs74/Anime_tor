"""Shared Workbench camera, floor and lighting for Zero Point playback examples."""
import bpy
from mathutils import Vector


def setup(ctx, r):
    s = ctx.scene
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

    surface('Floor', (.033, .056, .093), [(-60, -60, 120, 120, -.002)])
    surface('Metre grid', (.067, .11, .16),
            [(i, -30, .009, 60, -.001) for i in range(-30,31)] +
            [(-30, i, 60, .009, -.001) for i in range(-30,31)])
    surface('Grid intersections', (.19, .49, .54),
            [(i-.028, j-.028, .065, .065, 0) for i in range(-6, 14) for j in range(-17, 5)])
    bpy.data.objects['Alpha_Surface'].color = (.69, .89, 1., 1)
    bpy.data.objects['Alpha_Joints'].color = (.035, .225, .25, 1)
    s.render.engine = 'BLENDER_WORKBENCH'
    s.render.resolution_x, s.render.resolution_y = 960, 540
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGB'
    s.render.image_settings.color_depth = '8'
    s.render.image_settings.compression = 20
    s.render.film_transparent = False
    s.view_settings.exposure = .7
    s.display.render_aa = 'FXAA'
    s.display.light_direction = (-.45, -.27, .85)
    s.world = bpy.data.worlds.new('Studio')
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
    cam = bpy.data.objects.new('Blend review', bpy.data.cameras.new('Blend review'))
    s.collection.objects.link(cam)
    s.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 4.7
    delta = Vector((-7, -3.5, 2.15))
    cam.rotation_euler = (-delta).to_track_quat('-Z', 'Y').to_euler()
    cam.location = delta + Vector((0, -.23, .95))
    follow = cam.constraints.new('COPY_LOCATION')
    follow.target = r
    follow.subtarget = 'root'
    follow.use_z = False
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
    return cam
