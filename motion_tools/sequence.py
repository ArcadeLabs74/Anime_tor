"""Assemble calibrated Zero Point clips into a native, independently editable action."""
from pathlib import Path
from math import sin, pi

import bpy
import numpy as np
from mathutils import Vector, Quaternion
from bpy.props import CollectionProperty, EnumProperty, IntProperty, PointerProperty

from . import joints, physics
from .ghost import is_zero, rig_for
from .posing import COG, LIMBS

PRESET = ('Walk', 'Run', 'Jump', 'Stop')
GAITS = {'Walk', 'Run'}
ROOT = 'root'
LEFT, RIGHT = 'CTRL_leg_ik_l', 'CTRL_leg_ik_r'
ROT = 'rotation_quaternion'
LOC = 'location'
LABELS = [(k, 'Jump + Land' if k == 'Jump' else k, '') for k in PRESET]
MAX_CLIPS = 8


def validate(ctx, rig):
    if not is_zero(rig) or not rig.is_editable:
        raise ValueError('Select a local Zero Point rig')
    s = ctx.scene
    if abs(s.render.fps / s.render.fps_base - 30) > .001:
        raise ValueError('Set the scene to 30 fps for the motion library')
    if abs(s.mt_physics.floor) > .00001 or not np.allclose(rig.matrix_world, np.eye(4), atol=1e-5):
        raise ValueError('Use the original Zero Point transforms and a flat floor at Z = 0')
    ad = rig.animation_data
    if (not ad or not ad.action or not ad.action_slot or ad.action.library or
            ad.use_tweak_mode or any(not t.mute for t in ad.nla_tracks) or
            ad.action_blend_type != 'REPLACE' or ad.action_influence != 1 or
            rig.mt_advanced.trial or rig.mt_between.trial):
        raise ValueError('Finish previews and use one full-strength local action without active NLA')
    pb = rig.pose.bones
    for name, (_, lower) in LIMBS.items():
        if not any(c.type == 'IK' and c.target == rig and c.subtarget == name and
                   not c.mute and c.influence > .999 for c in pb[lower].constraints):
            raise ValueError('Enable both arm and leg IK pairs')
        if any(not c.mute and c.influence > .0001 for c in pb[name].constraints):
            raise ValueError('Disable IK target follow constraints')


def library(rig):
    """Use armature-space control positions while composing, local rotations throughout."""
    clips = {}
    drivers = {d.data_path for d in rig.animation_data.drivers}
    with np.load(Path(__file__).with_suffix('.npz'), allow_pickle=False) as data:
        for key in data.files:
            kind, path = key.split(':', 1)
            values = data[key]
            if kind == 'rest':
                bone = rig.data.bones.get(path)
                if not bone or not np.allclose(values, bone.matrix_local, atol=1e-5):
                    raise ValueError('Use the original Zero Point rest pose and proportions')
                continue
            name = path.split('"')[1]
            prop = path.rsplit('.', 1)[1]
            b = rig.pose.bones.get(name)
            if not b or path in drivers or (prop == ROT and b.rotation_mode != 'QUATERNION'):
                raise ValueError('Check pose channels and drivers on ' + name)
            rows = clips.setdefault(kind, [{} for _ in values])
            for row, value in zip(rows, values, strict=True):
                row[name, prop] = Quaternion(value).normalized() if prop == ROT else Vector(value)

    for kind, rows in clips.items():
        for row in rows:
            for (name, prop), value in row.items():
                if prop != LOC or name == ROOT:
                    continue
                if name.startswith('ik_'):
                    # The constrained export helpers already follow the actual limbs.
                    row[name, prop] = Vector()
                    continue
                b = rig.data.bones[name]
                if not b.parent or b.parent.name != ROOT:
                    raise ValueError('Expected root-relative control ' + name)
                pos = b.matrix_local @ value + row[ROOT, LOC]
                if kind == 'Jump' and name in (LEFT, RIGHT):
                    # Match the narrower gait stance without sliding either foot.
                    pos.x += -.03 if name == LEFT else .03
                row[name, prop] = pos
            del row[ROOT, LOC]
    return clips


def offset(rows, distance):
    shift = Vector((0, distance, 0))
    return [{k: v + shift if k[1] == LOC and k[0].startswith('CTRL_') else v
             for k, v in row.items()} for row in rows]


def pivot(rig, row, name, toe=False):
    """Foot contact offset from the ankle for a rigid foot, including heel roll."""
    side = name[-1]
    bones = rig.data.bones
    b = bones[name]
    marker = bones[('ball_' if toe else 'foot_') + side].head_local.copy()
    marker.y += -.074 if toe else .045
    marker.z = 0
    rest = b.matrix_local.to_quaternion()
    return (rest @ row[name, ROT] @ rest.inverted()) @ (marker - b.head_local)


def connect(rig, previous, incoming, leaving, entering, count):
    """Align the new stance at the old heel. Preserve its pivot through the blend."""
    a = previous[-1]
    heel = a[RIGHT, LOC] + pivot(rig, a, RIGHT)
    start = incoming[0]
    dy = heel.y - (start[RIGHT, LOC] + pivot(rig, start, RIGHT)).y
    incoming = offset(incoming, dy)
    # A continuing stride must not tap the trailing toe at the neutral start pose.
    continuing = leaving in GAITS and entering in GAITS
    if continuing:
        incoming = incoming[2:]
    b = incoming[0]
    toe = a[LEFT, LOC] + pivot(rig, a, LEFT, True)
    bridge = []
    for i in range(1, count):
        t = i / count
        ease = t*t*(3-2*t)
        row = {k: v.slerp(b[k], ease) if k[1] == ROT else v.lerp(b[k], ease)
               for k, v in a.items()}
        # Carry forward speed through the join, easing to rest before a standing jump.
        delta = b[COG, LOC].y - a[COG, LOC].y
        v0 = a[COG, LOC].y - previous[-2][COG, LOC].y if leaving in GAITS else 0.
        v1 = incoming[1][COG, LOC].y - b[COG, LOC].y if entering in GAITS else 0.
        limit = 2 * abs(delta) / count
        carry = count*t*(1-t)*((1-t)*max(v0, -limit) - t*max(v1, -limit))
        for key, pos in row.items():
            if key[1] == LOC and key[0].startswith('CTRL_') and key[0] not in (LEFT, RIGHT):
                pos.y += carry
        row[RIGHT, LOC] = heel - pivot(rig, row, RIGHT)
        if leaving in GAITS:
            # Lift the trailing ankle while the other heel takes the weight.
            swing = t**3 * (10 - 15*t + 6*t*t)
            # Move the toe along the curve so a change in pitch cannot
            # drag the contact patch before lift-off.
            goal_toe = b[LEFT, LOC] + pivot(rig, b, LEFT, True)
            foot = toe.lerp(goal_toe, swing) - pivot(rig, row, LEFT, True)
            if continuing:
                # Meet the rising next foot with an upward velocity.
                foot.z += (goal_toe.z - toe.z)*(t*t - swing)
                foot.z += .054*sin(pi*t)**2
            else:
                foot.z += (.094 if leaving == 'Run' else .081)*sin(pi*t)**2
            # During very long blends, hold the material point until it clears
            # the contact band. Fade the lock out over the next 6 mm.
            tip = foot + pivot(rig, row, LEFT, True)
            pin = max(0., min(1., (.009 - tip.z) / .006))
            foot.y += ((toe if t < .5 else goal_toe).y - tip.y)*pin*pin*(3-2*pin)
            row[LEFT, LOC] = foot
        elif entering in GAITS:
            row[LEFT, LOC] = toe - pivot(rig, row, LEFT, True)
        bridge.append(row)
    return bridge, incoming


def compose(rig, kinds, blend, hold):
    if not 6 <= blend <= 15 or not 2 <= hold <= 90:
        raise ValueError('Use 6–15 transition frames and a 2–90 frame stop')
    if not 1 <= len(kinds) <= MAX_CLIPS or kinds[0] == 'Stop':
        raise ValueError('Start with Walk, Run or Jump and use up to eight clips')
    clips = library(rig)
    clips['Stop'] = [clips['Jump'][-1]]*hold
    rows, markers = [], []
    last = None
    for kind in kinds:
        part = clips[kind]
        if last:
            bridge, part = connect(rig, rows, part, last, kind, blend)
            rows.extend(bridge)
        markers.append((kind, len(rows)+1))
        if kind == 'Jump':
            markers.append(('Land', len(rows)+31))
        rows.extend(part)
        last = kind
    return rows, markers


def bake(rig, action, rows, markers, *, planar=False):
    """Factor travel onto the root. Convert the IK controls back into its local space."""
    basis = {name: rig.data.bones[name].matrix_local.inverted()
             for name, prop in rows[0] if prop == LOC and name.startswith('CTRL_')}
    previous = {}
    samples = {}
    for row in rows:
        travel = Vector((0, row[COG, LOC].y - rows[0][COG, LOC].y, 0))
        if planar:
            travel.x = row[COG, LOC].x - rows[0][COG, LOC].x
        samples.setdefault((ROOT, LOC), []).append(travel)
        for key, value in row.items():
            name, prop = key
            if prop == LOC and name in basis:
                value = basis[name] @ (value - travel)
            if prop == ROT:
                if key in previous and previous[key].dot(value) < 0:
                    value = -value
                previous[key] = value
            samples.setdefault(key, []).append(value)

    times = np.arange(1, len(rows)+1)
    for (name, prop), values in samples.items():
        path = rig.pose.bones[name].path_from_id(prop)
        for axis, column in enumerate(np.asarray(values).T):
            curve = action.fcurve_ensure_for_datablock(rig, path, index=axis)
            points = curve.keyframe_points
            points.add(len(rows))
            points.foreach_set('co', np.column_stack((times, column)).astype('f').ravel())
            for point in points:
                point.interpolation = 'LINEAR'
                point.type = 'GENERATED'
            curve.update()
    for label, frame in markers:
        action.pose_markers.new(label).frame = frame
    action.update_tag()
    rig.update_tag()


def check(ctx, rig, length):
    scene = ctx.scene
    previous = None
    old = {}
    drift = 0.
    for f in range(1, length+1):
        scene.frame_set(f)
        ev = rig.evaluated_get(ctx.evaluated_depsgraph_get())
        try:
            previous = joints.check(ev, previous, wrists=True)
        except ValueError as exc:
            raise ValueError(f'Frame {f} · {exc}') from exc
        for name, (_, lower) in LIMBS.items():
            if (ev.pose.bones[name].head - ev.pose.bones[lower].tail).length > .001:
                raise ValueError(f'Frame {f} · IK missed {name}')
        sites = dict(enumerate(p for _, p in physics.soles(ev, scene.mt_physics)))
        for i, p in sites.items():
            if p.z < -.001:
                raise ValueError(f'Frame {f} · foot below floor')
            if i in old and max(old[i].z, p.z) < .003:
                drift = max(drift, (p - old[i]).xy.length)
                if drift > .001:
                    raise ValueError(f'Frame {f} · planted foot moved {drift:.4f} BU')
        old = sites
    return drift


def build(ctx, rig, kinds, blend, hold):
    validate(ctx, rig)
    rows, markers = compose(rig, kinds, blend, hold)
    scene, ad = ctx.scene, rig.animation_data
    original, slot = ad.action, ad.action_slot
    frame, sub = scene.frame_current, scene.frame_subframe
    action = bpy.data.actions.new('Sequence | ' + ' · '.join(kinds))
    try:
        ad.action = action
        ad.action_slot = action.slots.new('OBJECT', rig.name)
        bake(rig, action, rows, markers)
        drift = check(ctx, rig, len(rows))
    except Exception:
        ad.action = original
        ad.action_slot = slot
        bpy.data.actions.remove(action)
        scene.frame_set(frame, subframe=sub)
        raise
    original.use_fake_user = True
    scene.use_preview_range = False
    scene.frame_start = scene.mt_physics.start = 1
    scene.frame_end = scene.mt_physics.end = len(rows)
    scene.frame_set(1)
    return len(rows), drift


class MT_SequenceClip(bpy.types.PropertyGroup):
    kind: EnumProperty(name='Motion', items=LABELS)


class MT_SequenceSettings(bpy.types.PropertyGroup):
    clips: CollectionProperty(type=MT_SequenceClip)
    blend: IntProperty(name='Transition frames', default=9, min=6, max=15,
                       description='Frame spacing between the two poses at each join')
    hold: IntProperty(name='Stop frames', default=18, min=2, max=90)


class MT_OT_arrange(bpy.types.Operator):
    bl_idname = 'motion_tools.arrange'
    bl_label = 'Edit Motion Sequence'
    bl_options = {'UNDO'}
    edit: EnumProperty(items=[(s, s.title(), '') for s in ('PRESET', 'ADD', 'UP', 'DOWN', 'REMOVE')])
    index: IntProperty()

    def execute(self, ctx):
        clips = ctx.scene.mt_sequence.clips
        i = self.index
        if self.edit == 'PRESET':
            clips.clear()
            for kind in PRESET:
                clips.add().kind = kind
        elif self.edit == 'ADD' and len(clips) < MAX_CLIPS:
            clips.add().kind = 'Walk'
        elif not 0 <= i < len(clips):
            return {'CANCELLED'}
        elif self.edit == 'REMOVE' and len(clips) > 1:
            clips.remove(i)
        elif self.edit == 'UP' and i:
            clips.move(i, i-1)
        elif self.edit == 'DOWN' and i+1 < len(clips):
            clips.move(i, i+1)
        else:
            return {'CANCELLED'}
        return {'FINISHED'}


class MT_OT_sequence(bpy.types.Operator):
    bl_idname = 'motion_tools.sequence'
    bl_label = 'Build Sequence on New Action'
    bl_description = 'Use the bundled forward motions from frame 1 and fit the playback range'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, ctx):
        settings = ctx.scene.mt_sequence
        kinds = [clip.kind for clip in settings.clips] or PRESET
        try:
            count, drift = build(ctx, rig_for(ctx), kinds, settings.blend, settings.hold)
        except (KeyError, ValueError, RuntimeError, OSError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, f'{count} frames · largest contact step {drift:.5f} BU')
        return {'FINISHED'}


class MT_PT_sequence(bpy.types.Panel):
    bl_label = 'Motion Sequence'
    bl_idname = 'MT_PT_sequence'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Motion Tools'
    bl_order = -26

    @classmethod
    def poll(cls, ctx):
        return bool(is_zero(rig_for(ctx)))

    def draw(self, ctx):
        ui = self.layout
        settings = ctx.scene.mt_sequence
        clips = settings.clips
        ui.label(text='Forward · Flat floor · 30 fps')
        ui.operator('motion_tools.arrange', text='Load Walk → Run → Jump → Stop',
                    icon='PRESET').edit = 'PRESET'
        if not clips:
            ui.label(text='Load preset to edit the order')
        for i, clip in enumerate(clips):
            row = ui.row(align=True)
            row.prop(clip, 'kind', text=str(i+1))
            for edit, icon, enabled in [('UP', 'TRIA_UP', i > 0),
                                        ('DOWN', 'TRIA_DOWN', i+1 < len(clips)),
                                        ('REMOVE', 'X', len(clips) > 1)]:
                sub = row.row(align=True)
                sub.enabled = enabled
                op = sub.operator('motion_tools.arrange', icon=icon, text='')
                op.edit, op.index = edit, i
        if 0 < len(clips) < MAX_CLIPS:
            ui.operator('motion_tools.arrange', text='Add motion', icon='ADD').edit = 'ADD'
        if len(clips) != 1:
            ui.prop(settings, 'blend')
        if not clips or any(c.kind == 'Stop' for c in clips):
            ui.prop(settings, 'hold')
        ui.label(text='Jump includes landing')
        ui.operator('motion_tools.sequence', icon='ACTION')
        ad = rig_for(ctx).animation_data
        if ad and ad.action and ad.action.name.startswith('Sequence |'):
            ui.label(text='Review current action')
            grid = ui.grid_flow(columns=2, even_columns=True, align=True)
            for mark in ad.action.pose_markers:
                grid.operator('motion_tools.support_frame',
                              text=f'{mark.name}  {mark.frame}').frame = mark.frame


classes = (MT_SequenceClip, MT_SequenceSettings, MT_OT_arrange, MT_OT_sequence, MT_PT_sequence)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mt_sequence = PointerProperty(type=MT_SequenceSettings)


def unregister():
    del bpy.types.Scene.mt_sequence
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
