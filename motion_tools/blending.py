"""Match, align and crossfade compatible Zero Point actions in armature space."""
from math import atan2, pi, sqrt, isfinite
import json
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion as Q, Vector as V
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty,
                       FloatProperty, IntProperty, PointerProperty)
from . import sequence, joints, physics
from .advanced import runs
from .ghost import rig_for, is_zero
from .posing import COG, LIMBS
from .sequence import LOC, ROT, ROOT, LEFT, RIGHT

UP = V((0, 0, 1))
FEET = (LEFT, RIGHT)
BODY = (COG, LOC)
PRESET = ('02_01', '02_03', '16_08')
TURN = ('02_01', '16_17', '16_33')
CONTROLS = [COG, *LIMBS, *(k.replace('_ik_', '_pole_') for k in LIMBS)]


def curves(action):
    if (not action or len(action.slots) != 1 or len(action.layers) != 1
            or len(action.layers[0].strips) != 1):
        return {}
    bag = action.layers[0].strips[0].channelbag(action.slots[0])
    if not bag:
        return {}
    return {(fc.data_path, fc.array_index): fc for fc in bag.fcurves}


def accepts(_, action):
    if not isinstance(action, bpy.types.Action):
        return False
    paths = curves(action)
    return all((f'pose.bones["{name}"].location', i) in paths
               for name in CONTROLS for i in range(3))


def sample(rig, spec, rest):
    action = spec.action
    if not accepts(None, action):
        raise ValueError('Select a single-slot Zero Point action with all IK controls')
    paths = curves(action)
    first, last = action.frame_range
    if spec.trim:
        first, last = max(first, float(spec.start)), min(last, float(spec.end))
    if not (first.is_integer() and last.is_integer() and 3 <= last-first <= 1499):
        raise ValueError(f'{action.name} needs 4–1500 whole frames')
    frames = range(int(first), int(last)+1)
    rows = [{} for _ in frames]
    drivers = {d.data_path for d in rig.animation_data.drivers}
    for path in sorted({p for p, _ in paths}):
        if not path.startswith('pose.bones["') or path.count('"') != 2:
            raise ValueError('Only Zero Point pose transforms are supported')
        name = path.split('"')[1]
        prop = path.rsplit('.', 1)[1]
        if (name not in rest or prop not in (ROT, LOC) or path in drivers
                or (prop == LOC and name not in CONTROLS and name != ROOT
                    and not name.startswith('ik_'))):
            raise ValueError('Unsupported or driven channel on ' + name)
        bone = rig.pose.bones[name]
        if prop == ROT and bone.rotation_mode != 'QUATERNION':
            raise ValueError('Use quaternion rotations on ' + name)
        axes = [paths.get((path, i)) for i in range(3 if prop == LOC else 4)]
        if any(not c or c.mute or (c.group and c.group.mute) or c.modifiers or
               c.sampled_points or not c.keyframe_points for c in axes):
            raise ValueError('Use complete keyed channels without modifiers on ' + name)
        for row, t in zip(rows, frames):
            values = [c.evaluate(t) for c in axes]
            if not all(map(isfinite, values)) or (prop == ROT and sum(x*x for x in values) < 1e-8):
                raise ValueError(f'Invalid pose at {action.name} frame {t}')
            row[name, prop] = Q(values).normalized() if prop == ROT else V(values)
    for row in rows:
        root = row.pop((ROOT, LOC), V())
        rot = row.get((ROOT, ROT), Q())
        row[ROOT, ROT] = Q()
        for name in CONTROLS:
            mat = rest[name]
            row[name, LOC] = root + rot @ (mat @ row[name, LOC])
            basis = mat.to_quaternion()
            row[name, ROT] = basis.inverted() @ rot @ basis @ row.get((name, ROT), Q())
    return rows, frames.start


def heading(row, rest):
    basis = rest[COG].to_quaternion()
    side = (basis @ row[COG, ROT] @ basis.inverted()) @ V((1, 0, 0))
    return atan2(side.y, side.x)


def orient(rows, rest, yaw, shift):
    turn = Q(UP, yaw)
    rotations = {}
    for name in CONTROLS:
        basis = rest[name].to_quaternion()
        rotations[name] = basis.inverted() @ turn @ basis
    for row in rows:
        for name, q in rotations.items():
            row[name, LOC] = turn @ row[name, LOC] + shift
            row[name, ROT] = q @ row[name, ROT]


def sites(rig, row, foot):
    return [row[foot, LOC] + sequence.pivot(rig, row, foot, toe) for toe in (False, True)]


def support(rig, rows, foot):
    pairs = [sites(rig, r, foot) for r in rows]
    result = []
    for i, pair in enumerate(pairs):
        k = int(pair[1].z < pair[0].z)
        p = pair[k]
        v = min((p.xy - pairs[j][k].xy).length for j in (i-1, i+1) if 0 <= j < len(rows))
        result.append((p, v))
    return result


def choose(rig, rest, a, b, n, search, angle, foot_choice):
    # Match the midpoint of two overlapping windows. Search only the available
    # margins, keeping earlier joins intact. A low fast foot is not support.
    mid = n//2
    aa = {k: support(rig, a, k) for k in FEET}
    bb = {k: support(rig, b, k) for k in FEET}
    options = []
    for cut in range(min(search, len(a)-n)+1):
        i = len(a)-n-cut+mid
        for skip in range(min(search, len(b)-n)+1):
            j = skip+mid
            yaw = heading(a[i], rest) - heading(b[j], rest) + angle
            turn = Q(UP, yaw)
            for k in FEET:
                if foot_choice != 'AUTO' and k != foot_choice:
                    continue
                u, v = aa[k][i], bb[k][j]
                score = .006*(cut+skip) + 4*(u[1]+v[1]) + 5*(abs(u[0].z)+abs(v[0].z))
                # Compare pose and stride in the same heading at both edges and centre.
                for offset in (-mid, 0, n-mid-1):
                    x, y = a[i+offset], b[j+offset]
                    for key, weight in [(LEFT, .4), (RIGHT, .4),
                                        ('CTRL_arm_ik_l', .12), ('CTRL_arm_ik_r', .12)]:
                        score += weight*((x[key, LOC]-x[BODY]) - turn @ (y[key, LOC]-y[BODY])).length
                planted = max(u[1], v[1]) < .045 and max(abs(u[0].z), abs(v[0].z)) < .03
                if not planted and foot_choice != 'AUTO':
                    continue
                if planted:
                    shift = u[0] - turn @ v[0]
                else:
                    # No common ground contact (e.g. an elevated ladder interval).
                    # Align the pelvis without dragging the character down.
                    shift = a[i][BODY] - turn @ b[j][BODY]
                shift.z = 0
                options.append((not planted, score, cut, skip, yaw, shift, k if planted else None))
    if not options:
        raise ValueError('No shared contact for that foot. Try Auto or a wider search')
    return min(options, key=lambda v: v[:2])[2:]


def mix(a, b, weight):
    return {k: (v.slerp(b[k], weight) if k[1] == ROT else v.lerp(b[k], weight))
            for k, v in a.items()}


def repair_heading(rig, rows, foot, rest):
    """Reject brief reversed toe directions in noisy retargeted motion."""
    basis = rest[foot].to_quaternion()
    angles = []
    for row in rows:
        axis = (basis @ row[foot, ROT] @ basis.inverted()) @ V((0, -1, 0))
        yaw = atan2(axis.x, -axis.y) - heading(row, rest)
        angles.append((yaw + pi) % (2*pi) - pi)
    for lo, hi in runs([abs(yaw) > 1.1 for yaw in angles]):
        if hi-lo > 9:
            continue
        start, end = max(lo-1, 0), min(hi+1, len(rows)-1)
        a = angles[start] if lo else 0.
        b = angles[end] if end > hi else 0.
        for i in range(lo, hi+1):
            t = (i-lo+1)/(hi-lo+2)
            delta = a + (b-a)*t - angles[i]
            rows[i][foot, ROT] = basis.inverted() @ Q(UP, delta) @ basis @ rows[i][foot, ROT]


def roll_handles(rig, action, rows):
    """Correct the chord error of linearly interpolated ankles during heel/toe roll."""
    paths = curves(action)
    for foot in FEET:
        path = rig.pose.bones[foot].path_from_id(LOC)
        axes = [paths[path, i] for i in range(3)]
        inv = rig.data.bones[foot].matrix_local.to_3x3().inverted()
        for i, (a, b) in enumerate(zip(rows, rows[1:])):
            p, q = sites(rig, a, foot), sites(rig, b, foot)
            k = min(range(2), key=lambda j: max(p[j].z, q[j].z))
            mid = {(foot, LOC): a[foot, LOC].lerp(b[foot, LOC], .5),
                   (foot, ROT): a[foot, ROT].slerp(b[foot, ROT], .5)}
            sole = sites(rig, mid, foot)
            low = min(x.z for x in sole)
            if max(p[k].z, q[k].z) < .003:
                shift = p[k].lerp(q[k], .5) - sole[k]
                shift.z = -low
            elif low < .004:
                shift = V((0, 0, .004-low))
            else:
                continue
            if shift.length < .000005:
                continue
            # At t = 1/2 the two handles carry 3/4 of a cubic Bézier's weight.
            delta = inv @ shift * (4/3)
            for fc, d in zip(axes, delta):
                u, v = fc.keyframe_points[i], fc.keyframe_points[i+1]
                u.interpolation = 'BEZIER'
                u.handle_left_type = u.handle_right_type = 'FREE'
                v.handle_right_type = v.handle_left_type = 'FREE'
                u.handle_right = u.co.lerp(v.co, 1/3) + V((0, d))
                v.handle_left = u.co.lerp(v.co, 2/3) + V((0, d))
        for fc in axes:
            fc.update()
    action.update_tag()


def lock_plants(rig, rows, rest):
    """Plant the slower material point. Retain airborne intervals and foot roll."""
    for foot in FEET:
        repair_heading(rig, rows, foot, rest)
        points = support(rig, rows, foot)
        flags = [abs(p.z) < .018 and velocity < .032 for p, velocity in points]
        # A long near-floor shuffle may contain more than one foot plant.
        # Split at a displacement too large to correct as one stationary contact.
        for lo, hi in runs(flags):
            anchor = rows[lo][foot, LOC]
            for j in range(lo+1, hi+1):
                if (rows[j][foot, LOC].xy-anchor.xy).length > .155:
                    flags[j] = False
                    anchor = rows[j][foot, LOC]
        # Heel and toe centres alone miss skating at the lateral edges when
        # the foot spins. Keep the stance yaw fixed and retain the pitch.
        basis = rig.data.bones[foot].matrix_local.to_quaternion()
        twists = [0.] * len(rows)
        for start, end in runs(flags):
            headings = []
            for i in range(start, end+1):
                axis = (basis @ rows[i][foot, ROT] @ basis.inverted()) @ V((0, -1, 0))
                yaw = atan2(axis.x, -axis.y)
                if headings:
                    yaw = headings[-1] + (yaw-headings[-1]+pi) % (2*pi) - pi
                headings.append(yaw)
            center = sum(headings)/len(headings)
            for i, yaw in enumerate(headings, start):
                twists[i] = max(-1.10, min(1.10, center-yaw))
            for edge, sign in [(start, -1), (end, 1)]:
                for step, gain in [(1, .74), (2, .26)]:
                    i = edge + step*sign
                    if not 0 <= i < len(rows) or flags[i]:
                        break
                    twists[i] += twists[edge]*gain
        for row, twist in zip(rows, twists):
            row[foot, ROT] = basis.inverted() @ Q(UP, twist) @ basis @ row[foot, ROT]
        offsets = [V() for _ in rows]
        for i, row in enumerate(rows):
            pair = sites(rig, row, foot)
            gap = min(p.z for p in pair)
            if flags[i]:
                row[foot, LOC].z -= gap
            elif gap < .009:
                # A fast ankle skimming the floor needs swing clearance.
                row[foot, LOC].z += min(.045, .010 + .24*points[i][1]) - gap
        for start, end in runs(flags):
            # Integrate motion of the lower heel/toe, then centre the corrections.
            for i in range(start+1, end+1):
                old, new = (sites(rig, rows[j], foot) for j in (i-1, i))
                k = min(range(2), key=lambda j: max(old[j].z, new[j].z))
                diff = old[k] - new[k]
                diff.z = 0
                offsets[i] = offsets[i-1]+diff
            avg = sum(offsets[start:end+1], V()) / (end-start+1)
            for i in range(start, end+1):
                offsets[i] -= avg
                if offsets[i].length > .12:
                    offsets[i].length = .12
            for edge, sign in [(start, -1), (end, 1)]:
                for step, gain in [(1, .74), (2, .26)]:
                    i = edge + step*sign
                    if not 0 <= i < len(rows) or flags[i]:
                        break
                    offsets[i] += offsets[edge]*gain
        for row, delta in zip(rows, offsets):
            row[foot, LOC] += delta


def fit_height(rig, rows, rest):
    # Bound leg extension after pinning or turning. Move hands and poles with the torso.
    bones = rig.data.bones
    basis = rest[COG].to_quaternion()
    for row in rows:
        q = basis @ row[COG, ROT] @ basis.inverted()
        drop = 0.
        for foot in FEET:
            thigh, calf = (bones[k] for k in LIMBS[foot])
            hip = row[BODY] + q @ (thigh.head_local - bones[COG].head_local)
            span = hip - row[foot, LOC]
            reach = (thigh.length + calf.length)*.998
            if span.xy.length >= reach:
                raise ValueError('Leg reach exceeded. Reduce the turn or change the trim')
            drop = max(drop, span.z-sqrt(reach**2-span.xy.length_squared))
        if drop > .2:
            raise ValueError('Excessive height change. Choose another contact')
        for name in CONTROLS:
            if name not in FEET:
                row[name, LOC].z -= drop


def compose(rig, settings):
    specs = settings.clips
    if not 2 <= len(specs) <= 8:
        raise ValueError('Choose two to eight actions')
    with np.load(Path(sequence.__file__).with_suffix('.npz'), allow_pickle=False) as data:
        rest = {k[5:]: rig.data.bones[k[5:]].matrix_local.copy() for k in data.files if k.startswith('rest:')}
        if any(not np.allclose(m, data['rest:'+k], atol=1e-5) for k, m in rest.items()):
            raise ValueError('Use the original Zero Point rest pose')
    takes = [sample(rig, spec, rest) for spec in specs]
    rows, start = takes[0]
    if sum(len(t) for t, _ in takes) > 5000:
        raise ValueError('Trim the input to 5000 frames or fewer')
    markers = [(specs[0].action.name, 1)]
    joins = []
    boundary = 0
    for idx, (incoming, first) in enumerate(takes[1:], 1):
        spec = specs[idx]
        if rows[0].keys() != incoming[0].keys():
            raise ValueError('Use actions with matching keyed pose channels')
        n = spec.overlap
        if n > min(len(rows)-boundary, len(incoming)):
            raise ValueError(f'Clip {idx+1} needs more frames or a shorter overlap')
        margin = min(settings.search, len(rows)-boundary-n, len(incoming)-n)
        if idx+1 < len(takes):
            margin = min(margin, max(0, len(incoming)-n-specs[idx+1].overlap))
        cut, skip, yaw, shift, foot = choose(rig, rest, rows[-n-margin:], incoming[:n+margin],
                                              n, margin, spec.angle, spec.foot)
        orient(incoming, rest, yaw, shift)
        at = len(rows)-cut-n
        track = []
        for f in range(n):
            t = f/(n-1)
            eased = t*t*(3-2*t)
            # Cubic Bézier timing with independent entry and exit slopes.
            weight = eased + (1-spec.ease_in)*t*(1-t)**2 - (1-spec.ease_out)*t*t*(1-t)
            track.append(mix(rows[at+f], incoming[skip+f], weight))
        rows[at:] = track + incoming[skip+n:]
        boundary = at+n
        markers.extend([('Blend '+str(idx), at+1), (spec.action.name, boundary)])
        joins.append(dict(start=at+1, end=boundary, support=foot[-1] if foot else 'body',
                          outgoing_trim=cut, incoming_start=first+skip,
                          rotation_deg=round((yaw*180/pi+180)%360-180, 2)))
    if settings.stabilize:
        lock_plants(rig, rows, rest)
    else:
        # Unlocked takes still need vertical clearance during the crossfade.
        for row in rows:
            for foot in FEET:
                row[foot, LOC].z -= min(0., *(v.z for v in sites(rig, row, foot)))
    fit_height(rig, rows, rest)
    return rows, markers, joins


def verify(ctx, rig, joins):
    peak = 0.
    warnings = []
    for join in joins:
        state = previous = None
        for tick in range(2*join['start'], 2*join['end']+1):
            f = tick / 2
            ctx.scene.frame_set(int(f), subframe=f%1)
            ev = rig.evaluated_get(ctx.evaluated_depsgraph_get())
            try:
                state = joints.check(ev, state, wrists=True, follow_heading=True)
            except ValueError as exc:
                warnings.append(f'{f} · {exc}')
                state = None
            feet = [p for _, p in physics.soles(ev, ctx.scene.mt_physics)]
            if min(p.z for p in feet) < -.001:
                raise ValueError(f'Foot penetrates the floor at frame {f}')
            if previous:
                for a, b in zip(previous, feet):
                    if max(a.z, b.z) < .003:
                        peak = max(peak, (a.xy-b.xy).length)
            previous = feet
    return peak, warnings


def build(ctx, rig):
    sequence.validate(ctx, rig)
    s = ctx.scene
    rows, markers, joins = compose(rig, s.mt_blend)
    ad = rig.animation_data
    old, slot = ad.action, ad.action_slot
    time, sub = s.frame_current, s.frame_subframe
    trial = bpy.data.actions.new('Blend | ' + ' + '.join(c.action.name.split(' | ')[-1] for c in s.mt_blend.clips))
    try:
        ad.action = trial
        ad.action_slot = trial.slots.new('OBJECT', rig.name)
        sequence.bake(rig, trial, rows, markers, planar=True)
        roll_handles(rig, trial, rows)
        peak, warnings = verify(ctx, rig, joins)
        trial['mt_joins'] = json.dumps(joins)
        trial['mt_drift'] = peak
        trial['mt_warnings'] = json.dumps(warnings)
    except Exception:
        ad.action = old
        ad.action_slot = slot
        bpy.data.actions.remove(trial)
        s.frame_set(time, subframe=sub)
        raise
    old.use_fake_user = True
    for spec in s.mt_blend.clips:
        if not spec.action.library:
            spec.action.use_fake_user = True
    s.use_preview_range = False
    s.frame_start = s.mt_physics.start = 1
    s.frame_end = s.mt_physics.end = len(rows)
    s.frame_set(1)
    return trial


class MT_BlendClip(bpy.types.PropertyGroup):
    action: PointerProperty(type=bpy.types.Action, poll=accepts, name='Action')
    trim: BoolProperty(name='Trim')
    start: IntProperty(name='From', default=1)
    end: IntProperty(name='To', default=30)
    overlap: IntProperty(name='Overlap', min=4, max=30, default=9)
    angle: FloatProperty(name='Turn', subtype='ANGLE', min=-pi/2, max=pi/2,
                         description='Additional turn relative to the matched pelvis heading')
    ease_in: FloatProperty(name='Ease in', min=0, max=1, default=1)
    ease_out: FloatProperty(name='Ease out', min=0, max=1, default=1)
    foot: EnumProperty(name='Pivot', items=[('AUTO', 'Auto', 'Find the best shared support'),
                                           (LEFT, 'Left', 'Require left support'),
                                           (RIGHT, 'Right', 'Require right support')])


class MT_BlendSettings(bpy.types.PropertyGroup):
    clips: CollectionProperty(type=MT_BlendClip)
    stabilize: BoolProperty(name='Lock flat-floor contacts', default=True,
                            description='Reduce sliding and foot spin across the whole take. Floor clearance stays active')
    search: IntProperty(name='Search frames', min=0, max=30, default=14,
                        description='Maximum frames trimmed at each side of a join to match foot phase')


def assign(item, action):
    item.action = action
    if action:
        item.start, item.end = map(int, action.frame_range)


class MT_OT_blend_edit(bpy.types.Operator):
    bl_idname = 'motion_tools.blend_edit'
    bl_label = 'Edit Action List'
    bl_options = {'UNDO'}
    edit: EnumProperty(items=[(k, k.title(), '') for k in ('PRESET', 'TURN', 'ADD', 'UP', 'DOWN', 'REMOVE')])
    index: IntProperty()

    def execute(self, ctx):
        clips = ctx.scene.mt_blend.clips
        i = self.index
        if self.edit in ('PRESET', 'TURN'):
            recipe = TURN if self.edit == 'TURN' else PRESET
            by_id = {a.get('cmu_id'): a for a in bpy.data.actions if a.get('cmu_id')}
            if not all(k in by_id for k in recipe):
                self.report({'ERROR'}, 'Open the Motion Blend demo or append CMU ' + ', '.join(recipe))
                return {'CANCELLED'}
            clips.clear()
            for k in recipe:
                assign(clips.add(), by_id[k])
        elif self.edit == 'ADD' and len(clips) < 8:
            rig = rig_for(ctx)
            ad = rig.animation_data if rig else None
            assign(clips.add(), ad.action if ad and accepts(None, ad.action) else None)
        elif not 0 <= i < len(clips):
            return {'CANCELLED'}
        elif self.edit == 'REMOVE':
            clips.remove(i)
        elif self.edit == 'UP' and i:
            clips.move(i, i-1)
        elif self.edit == 'DOWN' and i+1 < len(clips):
            clips.move(i, i+1)
        else:
            return {'CANCELLED'}
        return {'FINISHED'}


class MT_OT_blend_actions(bpy.types.Operator):
    bl_idname = 'motion_tools.blend_actions'
    bl_label = 'Blend on New Action'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, ctx):
        try:
            action = build(ctx, rig_for(ctx))
        except (KeyError, RuntimeError, ValueError, OSError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        count = len(json.loads(action['mt_warnings']))
        drift = action['mt_drift']
        self.report({'WARNING' if count or drift > .003 else 'INFO'},
                    f'{ctx.scene.frame_end} frames · {count} joint warnings · half-frame step {drift:.5f} BU')
        return {'FINISHED'}


class MT_PT_blending(bpy.types.Panel):
    bl_label = 'Motion Blend'
    bl_idname = 'MT_PT_blending'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Motion Tools'
    bl_order = -28

    @classmethod
    def poll(cls, ctx):
        return bool(is_zero(rig_for(ctx)))

    def draw(self, ctx):
        ui = self.layout
        cfg = ctx.scene.mt_blend
        clips = cfg.clips
        ui.label(text='Zero Point actions · 30 fps')
        if all(any(a.get('cmu_id') == k for a in bpy.data.actions) for k in PRESET):
            ui.operator('motion_tools.blend_edit', text='Load Walk → Run → Stop', icon='PRESET').edit = 'PRESET'
        if all(any(a.get('cmu_id') == k for a in bpy.data.actions) for k in TURN):
            ui.operator('motion_tools.blend_edit', text='Load Walk → Left turn → Stop', icon='PRESET').edit = 'TURN'
        for i, item in enumerate(clips):
            box = ui.box()
            row = box.row(align=True)
            row.prop(item, 'action', text=str(i+1))
            for cmd, icon, enabled in [('UP', 'TRIA_UP', i > 0), ('DOWN', 'TRIA_DOWN', i+1 < len(clips)),
                                       ('REMOVE', 'X', True)]:
                sub = row.row(align=True)
                sub.enabled = enabled
                op = sub.operator('motion_tools.blend_edit', text='', icon=icon)
                op.edit, op.index = cmd, i
            row = box.row(align=True)
            row.prop(item, 'trim')
            if item.trim:
                row.prop(item, 'start')
                row.prop(item, 'end')
            elif item.action:
                a, b = item.action.frame_range
                row.label(text=f'Frames {a:g}–{b:g}')
            if i:
                row = box.row(align=True)
                row.prop(item, 'overlap')
                row.prop(item, 'angle')
                row = box.row(align=True)
                row.prop(item, 'ease_in', slider=True)
                row.prop(item, 'ease_out', slider=True)
                box.prop(item, 'foot')
        if len(clips) < 8:
            ui.operator('motion_tools.blend_edit', text='Add active action', icon='ADD').edit = 'ADD'
        if len(clips) >= 2:
            ui.prop(cfg, 'search')
            ui.prop(cfg, 'stabilize')
            ui.operator('motion_tools.blend_actions', icon='ACTION')
        ad = rig_for(ctx).animation_data
        if ad and ad.action and ad.action.get('mt_joins'):
            result = ad.action
            ui.label(text='Current action · joins')
            for j in json.loads(result['mt_joins']):
                title = f"{j['start']}–{j['end']}   ·   {j['support'].upper()}   ·   {j['rotation_deg']:.1f}°"
                ui.operator('motion_tools.support_frame', text=title).frame = j['start']
            ui.label(text=f"Peak half-frame step {result['mt_drift']:.5f} BU")
            for msg in json.loads(result['mt_warnings'])[:3]:
                ui.label(text=msg, icon='ERROR')


classes = (MT_BlendClip, MT_BlendSettings, MT_OT_blend_edit, MT_OT_blend_actions, MT_PT_blending)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mt_blend = PointerProperty(type=MT_BlendSettings)


def unregister():
    del bpy.types.Scene.mt_blend
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
