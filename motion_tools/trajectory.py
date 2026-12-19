"""Snapshots of evaluated motion. Draw callbacks never change the time or action."""
from dataclasses import dataclass
import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, FloatVectorProperty, IntProperty
from mathutils import Vector
from .lock import validate

MINT = (.12, .97, .68, 1)
BLUE = (.18, .59, 1., 1)
AMBER = (1., .52, .10, 1)
WHITE = (.98, .98, 1., 1)
_cache = {}
_handlers = []


@dataclass
class Path:
    identity: tuple
    start: int
    end: int
    tracks: dict
    keys: list
    length: float
    action: str


def interval(scene, cfg):
    if cfg.custom:
        return cfg.start, cfg.end
    if scene.use_preview_range:
        return scene.frame_preview_start, scene.frame_preview_end
    return scene.frame_start, scene.frame_end


def identity(obj, bone, cfg):
    return obj.session_uid, bone.name if bone else '', cfg.part if bone else 'ORIGIN'


def local_keys(obj, bone, start, end):
    ad = obj.animation_data
    if not ad or not ad.action or not ad.action_slot:
        return []
    prefix = bone.path_from_id() + "." if bone else ""
    paths = {prefix + prop for prop in ('location','rotation_quaternion','rotation_euler',
             'rotation_axis_angle','scale','delta_location','delta_rotation_euler',
             'delta_rotation_quaternion','delta_scale')}
    keys = set()
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(ad.action_slot)
            if bag:
                for fc in bag.fcurves:
                    if fc.data_path in paths and not fc.mute:
                        keys.update(int(k.co.x) for k in fc.keyframe_points
                                    if k.co.x.is_integer() and start <= k.co.x <= end)
    return sorted(keys)


def capture(ctx):
    scene, obj = ctx.scene, ctx.object
    cfg = scene.motion_path_settings
    bone = ctx.active_pose_bone if ctx.mode == 'POSE' else None
    start, end = interval(scene, cfg)
    if not -1048574 <= start < end <= 1048574 or end-start > 10000:
        raise ValueError("Choose 2 to 10,001 frames")
    who = identity(obj, bone, cfg)
    part = who[2]
    if part == 'PARENT' and not bone.parent:
        raise ValueError("This control has no parent bone")
    tracks = {part: []} if part not in ('BOTH','PARENT') else {
        'HEAD': [], 'TAIL' if part == 'BOTH' else 'PARENT': []}
    frame, sub = scene.frame_current, scene.frame_subframe
    try:
        for f in range(start,end+1):
            scene.frame_set(f)
            evaluated = obj.evaluated_get(ctx.evaluated_depsgraph_get())
            world = evaluated.matrix_world
            if not bone:
                tracks['ORIGIN'].append(world.translation.copy())
                continue
            pb = evaluated.pose.bones[who[1]]
            for label in tracks:
                point = pb.parent.head if label == 'PARENT' else getattr(pb, label.lower())
                tracks[label].append(world @ point)
    finally:
        scene.frame_set(frame, subframe=sub)
    primary = next(iter(tracks.values()))
    length = sum((b-a).length for a,b in zip(primary, primary[1:]))
    ad = obj.animation_data
    return Path(who, start, end, tracks, local_keys(obj, bone, start, end),
                length, ad.action.name if ad and ad.action else "No action")


def compare(path, reference):
    if not reference or path.identity != reference.identity:
        return None
    start, end = max(path.start, reference.start), min(path.end, reference.end)
    if start > end:
        return None
    return max((((pts[f-path.start]-reference.tracks[label][f-reference.start]).length, f, label)
                for f in range(start, end+1) for label, pts in path.tracks.items()),
               key=lambda row: row[0])


def redraw(ctx):
    for window in ctx.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


def refresh(ctx):
    path = capture(ctx)
    uid = ctx.scene.session_uid
    old = _cache.get(uid, {})
    ref = old.get('ref')
    if ref and ref.identity != path.identity:
        ref = None
    _cache[uid] = dict(path=path, ref=ref, peak=compare(path, ref))
    ctx.scene.motion_path_settings.visible = True
    redraw(ctx)
    return path


def visible(ctx):
    data = _cache.get(ctx.scene.session_uid)
    if not data or not ctx.scene.motion_path_settings.visible or not ctx.space_data.overlay.show_overlays:
        return None
    obj = ctx.object
    if not obj or obj.session_uid != data['path'].identity[0]:
        return None
    name = data['path'].identity[1]
    if name and (ctx.mode != 'POSE' or not ctx.active_pose_bone or ctx.active_pose_bone.name != name):
        return None
    return data


def markers(path, cfg):
    if cfg.keys_only:
        return path.keys
    return sorted(set(range(path.start, path.end+1, cfg.step)) | {path.end})


def draw_paths():
    ctx = bpy.context
    data = visible(ctx)
    if not data:
        return
    import gpu
    from gpu_extras.batch import batch_for_shader
    cfg = ctx.scene.motion_path_settings
    frame = ctx.scene.frame_current
    line = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    dot = gpu.shader.from_builtin('POINT_UNIFORM_COLOR')
    def draw(kind, pts, color, size):
        if not pts:
            return
        shader = dot if kind == 'POINTS' else line
        batch = batch_for_shader(shader, kind, {"pos": pts})
        shader.bind()
        shader.uniform_float("color", color)
        if shader == line:
            shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
            shader.uniform_float("lineWidth", size)
        else:
            shader.uniform_float("size", size)
        batch.draw(shader)
    old_depth = gpu.state.depth_test_get()
    old_blend = gpu.state.blend_get()
    try:
        gpu.state.depth_test_set('NONE')
        gpu.state.blend_set('ALPHA')
        if data['ref']:
            for pts in data['ref'].tracks.values():
                draw('LINE_STRIP',pts,AMBER,2)
        path = data['path']
        ticks = markers(path,cfg)
        if cfg.edges and len(path.tracks)==2:
            draw('LINES',[pts[f-path.start] for f in ticks for pts in path.tracks.values()],
                 (.65,.83,1.,.4),1)
        for pts, color in zip(path.tracks.values(), (MINT, BLUE)):
            draw('LINE_STRIP',pts,color,3)
            draw('POINTS',[pts[f-path.start] for f in ticks],color,6)
            if path.start <= frame <= path.end:
                draw('POINTS',[pts[frame-path.start]],WHITE,11)
    finally:
        gpu.state.depth_test_set(old_depth)
        gpu.state.blend_set(old_blend)


def draw_labels():
    ctx = bpy.context
    data = visible(ctx)
    if not data or not ctx.scene.motion_path_settings.labels:
        return
    import blf
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    path = data['path']
    pts = next(iter(path.tracks.values()))
    ticks = markers(path,ctx.scene.motion_path_settings)
    now = ctx.scene.frame_current
    if path.start <= now <= path.end:
        ticks = [now] + ticks
    placed = []
    blf.size(0, 13)
    blf.color(0, *WHITE)
    blf.enable(0, blf.SHADOW)
    blf.shadow(0, 3, 0, 0, 0, 1)
    try:
        for f in ticks:
            p = location_3d_to_region_2d(ctx.region, ctx.region_data, pts[f-path.start])
            if p is None or not (0 <= p.x < ctx.region.width and 0 <= p.y < ctx.region.height):
                continue
            if any(abs(x-p.x)<48 and abs(y-p.y)<20 for x,y in placed):
                continue
            blf.position(0,p.x+6,p.y+6,0)
            blf.draw(0,str(f))
            placed.append(p)
            if len(placed)>=80:
                break
    finally:
        blf.disable(0, blf.SHADOW)


class MT_PathSettings(bpy.types.PropertyGroup):
    part: EnumProperty(name="Track", items=[
        ('HEAD','Head','Bone head'),('TAIL','Tail','Bone tail'),
        ('BOTH','Head and tail','Both endpoints'),('PARENT','Head and parent','Head and parent head')])
    custom: BoolProperty(name="Custom range")
    start: IntProperty(name="Start",default=1)
    end: IntProperty(name="End",default=60)
    visible: BoolProperty(name="Show overlay",default=True)
    labels: BoolProperty(name="Frame numbers",default=True)
    keys_only: BoolProperty(name="Key markers only")
    edges: BoolProperty(name="Connect pairs",default=True)
    step: IntProperty(name="Marker spacing",default=4,min=1,max=10000)


class MOTION_OT_path(bpy.types.Operator):
    bl_idname = 'motion_tools.path'
    bl_label = 'Motion trajectory'
    command: EnumProperty(items=[(key, label, '') for key,label in (
        ('BUILD','Capture'),('PIN','Pin reference'),('DROP','Remove reference'),
        ('CLEAR','Clear'),('PREV','Previous key'),('NEXT','Next key'),('PEAK','Largest change'))])

    def execute(self,ctx):
        uid = ctx.scene.session_uid
        data = _cache.get(uid)
        if self.command == 'BUILD':
            if not ctx.object or ctx.mode not in ('OBJECT','POSE') or (ctx.mode=='POSE' and not ctx.active_pose_bone):
                self.report({'ERROR'}, 'Select an object or a pose bone')
                return {'CANCELLED'}
            try:
                refresh(ctx)
            except ValueError as exc:
                self.report({'ERROR'},str(exc))
                return {'CANCELLED'}
        elif not data:
            return {'CANCELLED'}
        elif self.command == 'CLEAR':
            del _cache[uid]
        elif self.command in ('PIN','DROP'):
            data['ref'] = data['path'] if self.command=='PIN' else None
            data['peak'] = None
        else:
            path, now = data['path'], ctx.scene.frame_current
            if self.command=='PEAK':
                if not data['peak']:
                    return {'CANCELLED'}
                target = data['peak'][1]
            elif not path.keys:
                return {'CANCELLED'}
            elif self.command=='NEXT':
                target = next((f for f in path.keys if f>now),path.keys[0])
            else:
                target = next((f for f in reversed(path.keys) if f<now),path.keys[-1])
            ctx.scene.frame_set(target)
        redraw(ctx)
        return {'FINISHED'}


def offset_point(ctx, delta):
    """Key a translation on a duplicate action, then verify evaluated head position."""
    obj, bone = ctx.object, ctx.active_pose_bone
    scene = ctx.scene
    f = scene.frame_current
    if scene.frame_subframe:
        raise ValueError("Choose a whole frame")
    if not delta.length:
        raise ValueError("Set a nonzero world offset")
    anim, path, _ = validate(obj, bone, f, f+1)
    original, slot = anim.action, anim.action_slot
    slot_id = slot.identifier
    source_location = bone.location.copy()
    evaluated = obj.evaluated_get(ctx.evaluated_depsgraph_get())
    pb = evaluated.pose.bones[bone.name]
    world = evaluated.matrix_world @ pb.matrix
    world.translation += delta
    local = evaluated.convert_space(pose_bone=pb, matrix=world, from_space='WORLD', to_space='LOCAL')
    copy = original.copy()
    try:
        copy.name = original.name + ' | Arc edit'
        copy.use_fake_user = False
        anim.action = copy
        anim.action_slot = next(s for s in copy.slots if s.identifier == slot_id)
        bone.location = local.translation
        if not obj.keyframe_insert(data_path=path,frame=f):
            raise ValueError("Could not insert the location key")
        scene.frame_set(f)
        ev = obj.evaluated_get(ctx.evaluated_depsgraph_get())
        if (ev.matrix_world @ ev.pose.bones[bone.name].head - world.translation).length > 1e-5:
            raise ValueError("Control missed the target. Edit rolled back")
        original.use_fake_user = True
    except Exception:
        anim.action = original
        anim.action_slot = slot
        bone.location = source_location
        bpy.data.actions.remove(copy)
        scene.frame_set(f)
        raise


class MOTION_OT_offset(bpy.types.Operator):
    bl_idname = 'motion_tools.path_offset'
    bl_label = 'Offset Current Pose on Copy'
    bl_description = 'Add a world translation key on a new action and refresh the path'
    bl_options = {'UNDO'}
    delta: FloatVectorProperty(name='World offset',subtype='TRANSLATION',size=3,unit='LENGTH')

    @classmethod
    def poll(cls,ctx):
        if ctx.mode!='POSE' or not ctx.active_pose_bone:
            return False
        data = _cache.get(ctx.scene.session_uid)
        cfg = ctx.scene.motion_path_settings
        return bool(data and data['path'].identity == identity(ctx.object,ctx.active_pose_bone,cfg)
                    and interval(ctx.scene,cfg)==(data['path'].start,data['path'].end)
                    and data['path'].start <= ctx.scene.frame_current <= data['path'].end)

    def invoke(self,ctx,event):
        return ctx.window_manager.invoke_props_dialog(self,confirm_text="Key on Copy")

    def draw(self,ctx):
        self.layout.label(text=f"{ctx.active_pose_bone.name}   |   Frame {ctx.scene.frame_current}")
        self.layout.prop(self,"delta")
        self.layout.label(text="Interpolation can affect neighboring frames.")

    def execute(self,ctx):
        try:
            offset_point(ctx,Vector(self.delta))
        except (ValueError,RuntimeError) as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        refresh(ctx)
        return {'FINISHED'}


class MOTION_PT_path(bpy.types.Panel):
    bl_label = "Motion Trajectory"
    bl_idname = "MOTION_PT_trajectory"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Motion Tools"
    bl_order = 0

    def draw(self,ctx):
        layout = self.layout
        scene = ctx.scene
        cfg = scene.motion_path_settings
        data = _cache.get(scene.session_uid)
        def button(row,cmd,title):
            row.operator('motion_tools.path',text=title).command=cmd
        obj = ctx.object
        bone = ctx.active_pose_bone if ctx.mode=='POSE' else None
        if not obj or (ctx.mode!='OBJECT' and not bone):
            layout.label(text="Select an object or pose bone")
            if data:
                button(layout,'CLEAR','Clear path')
            return
        layout.label(text=bone.name if bone else obj.name, icon='BONE_DATA' if bone else 'OBJECT_DATA')
        if bone:
            layout.prop(cfg,'part')
        a,b = interval(scene,cfg)
        layout.prop(cfg,'custom',text=f"Custom range   {a}–{b}")
        if cfg.custom:
            row = layout.row(align=True)
            row.prop(cfg,'start')
            row.prop(cfg,'end')
        row = layout.row(align=True)
        button(row,'BUILD','Refresh Path' if data else 'Show Path')
        if not data:
            return
        button(row,'CLEAR','Clear')
        path = data['path']
        if identity(obj,bone,cfg)!=path.identity or (a,b)!=(path.start,path.end):
            layout.label(text="Refresh for new target or range",icon='INFO')
            return
        row = layout.row()
        row.prop(cfg,'visible')
        row.prop(cfg,'labels')
        if not ctx.space_data.overlay.show_overlays:
            layout.label(text="Enable Viewport Overlays",icon='INFO')
        layout.prop(cfg,'keys_only')
        if not cfg.keys_only:
            layout.prop(cfg,'step')
        if len(path.tracks)>1:
            layout.prop(cfg,'edges')
        box = layout.box()
        box.label(text=f"{next(iter(path.tracks)).title()} travel   {path.length:.4f} BU")
        box.label(text=f"Snapshot   {path.action}")
        box.label(text="Refresh after animation edits")
        if path.keys:
            row = box.row(align=True)
            button(row,'PREV','Previous Key')
            button(row,'NEXT','Next Key')
        if data['ref']:
            button(layout,'DROP','Remove Amber Reference')
            if data['peak']:
                distance,frame,label=data['peak']
                button(layout,'PEAK',f"Peak {label.lower()}   {distance:.4f} BU at {frame}")
            elif data['ref'] is not path:
                layout.label(text="No overlapping frames")
        else:
            button(layout,'PIN','Pin as Reference')
        if bone:
            layout.operator('motion_tools.path_offset')


@persistent
def clear_cache(*args):
    _cache.clear()


classes = (MT_PathSettings,MOTION_OT_path,MOTION_OT_offset,MOTION_PT_path)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.motion_path_settings = bpy.props.PointerProperty(type=MT_PathSettings)
    for handlers in (bpy.app.handlers.load_pre,bpy.app.handlers.undo_post,bpy.app.handlers.redo_post):
        handlers.append(clear_cache)
    if not bpy.app.background:
        for func, stage in [(draw_paths,'POST_VIEW'),(draw_labels,'POST_PIXEL')]:
            _handlers.append(bpy.types.SpaceView3D.draw_handler_add(func,(),'WINDOW',stage))


def unregister():
    while _handlers:
        bpy.types.SpaceView3D.draw_handler_remove(_handlers.pop(),'WINDOW')
    for handlers in (bpy.app.handlers.load_pre,bpy.app.handlers.undo_post,bpy.app.handlers.redo_post):
        handlers.remove(clear_cache)
    clear_cache()
    del bpy.types.Scene.motion_path_settings
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
