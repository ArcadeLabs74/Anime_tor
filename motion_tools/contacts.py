"""Flat-ground stance detection and world-space foot correction."""
from itertools import groupby
import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty,
                       FloatProperty, IntProperty, StringProperty)
from mathutils import Vector
from .lock import lock, validate


class MT_Span(bpy.types.PropertyGroup):
    enabled: BoolProperty(default=True)
    start: IntProperty()
    end: IntProperty()
    pivot: StringProperty()
    drift: FloatProperty()


class MT_Contact(bpy.types.PropertyGroup):
    mode: EnumProperty(name="Pivot", items=[
        ('AUTO', "Auto heel / toe", "Track the lower stable point, favoring the previous pivot"),
        ('HEEL', "Heel", "Use the heel marker or control head"),
        ('TOE', "Toe", "Use the toe marker or control tail")])
    heel: StringProperty(name="Heel bone", description="Use this bone's head instead of the control head")
    toe: StringProperty(name="Toe bone", description="Use this bone's head instead of the control tail")
    ground: FloatProperty(name="Floor Z", subtype='DISTANCE')
    tolerance: FloatProperty(name="Floor tolerance", default=.04, min=0, subtype='DISTANCE')
    speed: FloatProperty(name="Max speed (BU/s)", default=.35, min=0, precision=3)
    minimum: IntProperty(name="Min frames", default=3, min=2)
    blend: IntProperty(name="Blend frames", default=2, min=0, max=30)
    protect: BoolProperty(name="Keep location key values", default=False,
                          description="Allow drift at original keyed poses and fade corrections around them")
    manual: BoolProperty(name="Force one plant", description="Use the entire custom interval regardless of speed and height")
    custom: BoolProperty(name="Custom range")
    quick: BoolProperty(name="Manual head lock")
    advanced: BoolProperty(name="Contact settings")
    spans: CollectionProperty(type=MT_Span, options={'SKIP_SAVE'})
    page: IntProperty(default=0, min=0, options={'SKIP_SAVE'})


def interval(scene, cfg):
    if cfg.custom or cfg.manual:
        return scene.motion_start, scene.motion_end
    if scene.use_preview_range:
        return scene.frame_preview_start, scene.frame_preview_end
    return scene.frame_start, scene.frame_end


def points(obj, name, cfg):
    bone = obj.pose.bones[name]
    heel = obj.pose.bones[cfg.heel].head if cfg.heel else bone.head
    toe = obj.pose.bones[cfg.toe].head if cfg.toe else bone.tail
    return {'HEEL': obj.matrix_world @ heel, 'TOE': obj.matrix_world @ toe}


def detect(samples, cfg, fps):
    first, last = min(samples), max(samples)
    if cfg.manual:
        pivot = cfg.mode
        if pivot == 'AUTO':
            pivot = min(samples[first], key=lambda p: abs(samples[first][p].z - cfg.ground))
        return [(first, last, pivot)]
    labels = {}
    previous = None
    for f, pair in samples.items():
        candidates = []
        for p, pos in pair.items():
            if cfg.mode not in ('AUTO', p):
                continue
            height = abs(pos.z - cfg.ground)
            # A landing or takeoff can have a fast neighbor on one side.
            speed = min((samples[g][p] - pos).length * fps
                        for g in (f-1, f+1) if g in samples)
            if height <= cfg.tolerance and speed <= cfg.speed:
                candidates.append(p)
        if previous not in candidates:
            previous = min(candidates, key=lambda p: abs(pair[p].z-cfg.ground), default=None)
        labels[f] = previous
    spans = []
    for pivot, frames in groupby(labels, key=labels.get):
        frames = list(frames)
        if pivot and len(frames) >= cfg.minimum:
            spans.append((frames[0], frames[-1], pivot))
    return spans


def scan(ctx):
    scene, rig, bone = ctx.scene, ctx.object, ctx.active_pose_bone
    cfg = bone.motion_contact
    start, end = interval(scene, cfg)
    _, _, curves = validate(rig, bone, start, end)
    if any(n and n not in rig.pose.bones for n in (cfg.heel, cfg.toe)):
        raise ValueError("Choose existing heel and toe bones or clear those fields")
    frame, sub = scene.frame_current, scene.frame_subframe
    samples = {}
    try:
        for f in range(start, end+1):
            scene.frame_set(f)
            obj = rig.evaluated_get(ctx.evaluated_depsgraph_get())
            samples[f] = points(obj, bone.name, cfg)
    finally:
        scene.frame_set(frame, subframe=sub)
    keys = {int(k.co.x) for fc in curves.values() for k in fc.keyframe_points if k.type != 'GENERATED'}
    spans = detect(samples, cfg, scene.render.fps / scene.render.fps_base)
    return samples, spans, keys


def smooth(t):
    t = min(1, max(t, 0))
    return t*t*(3-2*t)


def plan(samples, spans, keys, cfg):
    """Shift the active control only. Keep the previous offset at pivot handoff."""
    shifts, checks = {}, {}
    zero = Vector((0., 0.))
    width = cfg.blend + 1
    for a, b, pivot in spans:
        prev = max(shifts, default=a-width)
        carry = shifts.get(prev, zero) * smooth(1-(a-prev-1)/width)
        anchor = samples[a][pivot].xy + carry
        for f in range(max(prev+1, min(samples)), a):
            release = shifts.get(prev, zero) * smooth(1-(f-prev)/width)
            # Ease the marker toward its anchor during approach. Bound the
            # correction so a fast swing cannot be dragged across the floor.
            delta = anchor - samples[f][pivot].xy - release
            limit = max(cfg.tolerance, .0001)
            if delta.length > limit:
                delta = delta.normalized() * limit
            shifts[f] = release + delta * smooth(1-(a-f)/width)
        for f in range(a, b+1):
            shifts[f] = anchor - samples[f][pivot].xy
            checks[f] = pivot
    last = max(shifts)
    for f in range(last+1, min(max(samples)+1, last+width)):
        shifts[f] = shifts[last] * smooth(1-(f-last)/width)
    if cfg.protect:
        weights = {}
        for k in keys:
            for f in range(k-width+1, k+width):
                if f in shifts:
                    weights[f] = min(weights.get(f, 1.), smooth(abs(f-k)/width))
        for f, weight in weights.items():
            shifts[f] *= weight
    if not any(v.length > 1e-7 for v in shifts.values()):
        raise ValueError("No correction needed or all drifting frames are protected")
    return shifts, checks


class MT_Operator:
    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE' and context.active_pose_bone is not None


class MOTION_OT_scan(MT_Operator, bpy.types.Operator):
    bl_idname = 'motion_tools.scan'
    bl_label = "Find Foot Contacts"
    bl_description = "Review possible plants without editing the action"

    def execute(self, ctx):
        cfg = ctx.active_pose_bone.motion_contact
        cfg.spans.clear()
        cfg.page = 0
        try:
            samples, spans, _ = scan(ctx)
        except ValueError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        for a, b, p in spans:
            item = cfg.spans.add()
            item.enabled = True
            item.start, item.end, item.pivot = a, b, p
            item.drift = max((samples[f][p].xy-samples[a][p].xy).length for f in range(a,b+1))
        if not spans:
            self.report({'WARNING'}, "No plants found. Check floor, markers and speed, or force one plant")
        return {'FINISHED'}


class MOTION_OT_apply(MT_Operator, bpy.types.Operator):
    bl_idname = 'motion_tools.apply_contacts'
    bl_label = "Lock Selected Plants on Copy"
    bl_description = "Bake linear whole-frame location keys on an action copy, preserving the source"
    bl_options = {'UNDO'}

    def execute(self, ctx):
        bone = ctx.active_pose_bone
        cfg = bone.motion_contact
        try:
            samples, spans, keys = scan(ctx)
            if spans != [(s.start, s.end, s.pivot) for s in cfg.spans]:
                raise ValueError("Contacts changed. Scan again before applying")
            chosen = [span for span, row in zip(spans, cfg.spans) if row.enabled]
            if not chosen:
                raise ValueError("Select a plant first")
            if cfg.manual and cfg.blend:
                scene = ctx.scene
                start, end = min(samples), max(samples)
                frame, sub = scene.frame_current, scene.frame_subframe
                try:
                    for f in (*range(start-cfg.blend, start), *range(end+1, end+1+cfg.blend)):
                        scene.frame_set(f)
                        obj = ctx.object.evaluated_get(ctx.evaluated_depsgraph_get())
                        samples[f] = points(obj, bone.name, cfg)
                finally:
                    scene.frame_set(frame, subframe=sub)
            shifts, checks = plan(samples, chosen, keys, cfg)
            # Unchecked intervals must never receive release corrections.
            for row in cfg.spans:
                if not row.enabled:
                    for f in range(row.start, row.end+1):
                        shifts.pop(f, None)
            if not any(v.length > 1e-7 for v in shifts.values()):
                raise ValueError("The selected contacts require no correction")
            result = lock(ctx, ctx.object, bone, min(samples), max(samples),
                          (shifts, checks, samples, cfg))
        except (ValueError, RuntimeError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        cfg.spans.clear()
        ctx.window_manager.motion_result = ""
        self.report({'INFO'}, f"{len(chosen)} plant(s) applied to {result}")
        return {'FINISHED'}


class MOTION_OT_jump(MT_Operator, bpy.types.Operator):
    bl_idname = 'motion_tools.jump'
    bl_label = "Review plant"
    bl_description = "Go to the first contact frame"
    frame: IntProperty()

    def execute(self, ctx):
        ctx.scene.frame_set(self.frame)
        return {'FINISHED'}


class MOTION_OT_page(MT_Operator, bpy.types.Operator):
    bl_idname = 'motion_tools.page'
    bl_label = "Change contact page"
    step: IntProperty()

    def execute(self, ctx):
        cfg = ctx.active_pose_bone.motion_contact
        cfg.page = max(0, min((len(cfg.spans)-1)//6, cfg.page+self.step))
        return {'FINISHED'}


classes = (MT_Span, MT_Contact, MOTION_OT_scan, MOTION_OT_apply, MOTION_OT_jump, MOTION_OT_page)
