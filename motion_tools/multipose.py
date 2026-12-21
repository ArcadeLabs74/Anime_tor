"""Simultaneous position targets on Zero Point, with evaluated IK and bend guards."""
import json
from math import cos, sin, radians, sqrt
import bpy
import numpy as np
from bpy.props import EnumProperty, FloatProperty, FloatVectorProperty, PointerProperty
from mathutils import Vector as V, Quaternion as Q
from . import joints, physics
from .ghost import rig_for, is_zero, has_preview
from .posing import LIMBS, COG, SPINE, NAMES
from .lock import location_curves
from .cascadeur_drag import MT_OT_cascadeur_drag, MT_GGT_cascadeur

HEAD, NECK = 'head', 'neck_01'
LABELS = {**NAMES, HEAD: 'Head'}
KEYS = {**{k: ('hand_' if 'arm' in k else 'foot_') + k[-1] for k in LIMBS},
        COG: 'pelvis', HEAD: 'head'}
LOC, ROT = 'location', 'rotation_quaternion'
HANDS, FEET = tuple(LIMBS)[:2], tuple(LIMBS)[2:]
TOL = .0005


def rotation(w):
    angle = np.linalg.norm(w)
    if angle < 1e-12:
        return np.eye(3)
    x, y, z = w/angle
    k = np.array([[0., -z, y], [z, 0., -x], [-y, x, 0.]])
    return np.eye(3) + sin(angle)*k + (1-cos(angle))*(k@k)


def limited(v, length):
    return v * min(1., length/max(1e-12, np.linalg.norm(v)))


def endpoints(rig):
    pb = rig.pose.bones
    tips = {key: pb[lower].tail.copy() for key, (_, lower) in LIMBS.items()}
    tips.update({name: pb[name].head.copy() for name in (COG, HEAD)})
    return tips


def targets(rig, cfg):
    tips = endpoints(rig)
    inv = rig.matrix_world.inverted()
    goals = {}
    for key, attr in KEYS.items():
        target = getattr(cfg, attr)
        if target.mode == 'FREE':
            continue
        if target.mode == 'PIN':
            goals[key] = tips[key]
        elif target.mode == 'MOVE':
            goals[key] = tips[key] + inv.to_3x3() @ V(target.delta)
        elif target.mode == 'WORLD':
            goals[key] = inv @ V(target.anchor)
        else:
            if not target.object or target.object == rig:
                raise ValueError('Select a separate target object for '+LABELS[key])
            goals[key] = inv @ target.object.matrix_world.translation
    if not any((goal-tips[k]).length > 1e-6 for k, goal in goals.items()):
        raise ValueError('Move at least one target or choose a different world pin')
    return goals


def solve(rig, cfg, goals, suggestion=None):
    """Damped least squares on pelvis translation and spine and neck rotation vectors.

    Elbow and knee limits give inner radii via the law of cosines. World endpoints
    remain hard constraints. Blender's two-link chains resolve the remaining DOFs.
    """
    pb = rig.pose.bones
    tips = endpoints(rig)
    pivot, neck, head = [np.array(pb[k].head) for k in (SPINE, NECK, HEAD)]
    starts = {k: np.array(pb[u].head) for k, (u, _) in LIMBS.items()}
    radius = {}
    for k, (upper, lower) in LIMBS.items():
        a, b = pb[upper].length, pb[lower].length
        angle = cfg.elbow if k in HANDS else cfg.knee
        inner = sqrt(a*a+b*b+2*a*b*cos(angle))
        outer = (a+b)*.998
        if k in goals and (goals[k]-tips[k]).length < 1e-6:
            outer = max(outer, (tips[k]-pb[upper].head).length)
        radius[k] = (inner+.0001, outer)
    goal = {k: np.array(v) for k, v in goals.items()}
    delta = {k: v-np.array(tips[k]) for k, v in goal.items()}
    fixed = COG in goals
    active = [delta[k] for k in HANDS if k in delta and np.linalg.norm(delta[k]) > 1e-6]
    preferred = np.zeros(9)
    if fixed:
        preferred[:3] = delta[COG]
    elif active:
        preferred[:2] = np.mean(active, axis=0)[:2] * cfg.follow
    # Shift toward the remaining support when one ankle lifts.
    if not fixed:
        for k, other in (FEET, FEET[::-1]):
            if k in delta and other in delta and delta[k][2] > .01 and abs(delta[other][2]) < .001:
                preferred[:2] += np.array(tips[other]-tips[COG])[:2]*min(.6, delta[k][2]*6.)
    if active:
        lean = []
        for k in HANDS:
            if k in delta and np.linalg.norm(delta[k]) > 1e-6:
                arm = starts[k]-pivot
                motion = delta[k]-preferred[:3]
                lean.append(np.cross(arm, motion)/max(.01, arm@arm))
        preferred[3:6] = np.mean(lean, axis=0)*cfg.lean

    def bounds(x):
        x = x.copy()
        x[:3] = delta[COG] if fixed else limited(x[:3], .40)
        x[3:6] = limited(x[3:6], cfg.spine)
        x[6:] = limited(x[6:], cfg.neck)
        return x

    def residual(x):
        shift, R = x[:3], rotation(x[3:6])
        errors = []
        if HEAD in goal:
            pos = pivot + shift + R @ (neck-pivot + rotation(x[6:]) @ (head-neck))
            errors.extend(pos-goal[HEAD])
        for k in LIMBS:
            if k not in goal:
                continue
            start = pivot+R@(starts[k]-pivot) if k in HANDS else starts[k]
            distance = np.linalg.norm(goal[k]-start-shift)
            lo, hi = radius[k]
            errors.append(distance-min(max(distance, lo), hi))
        return np.array(errors)

    preferred = bounds(preferred if suggestion is None else suggestion)
    if fixed and np.linalg.norm(preferred[:3]) > .4:
        raise ValueError('Body move exceeds 0.40 rig units')
    x = preferred.copy()
    scales = np.array([0. if fixed else .16]*3 + [.48]*3 + [.54]*3)
    for _ in range(48):
        err = residual(x)
        if np.linalg.norm(err) < .000025:
            break
        jac = np.column_stack([(residual(x+h)-err)/1e-5 for h in np.eye(9)*1e-5])*scales
        step = scales*(jac.T @ np.linalg.solve(jac@jac.T + np.eye(len(err))*1.e-6, -err))
        trial = min((bounds(x+step*t) for t in (1., .5, .25, .125)),
                    key=lambda y: np.linalg.norm(residual(y)))
        if np.linalg.norm(trial-x) < 1e-8:
            break
        x = trial
    if np.linalg.norm(residual(x)) > .00015:
        raise ValueError('Targets conflict with a pin or bend limit. Reduce offsets or release a pin')
    return V(x[:3]), Q(V(x[3:6])), Q(V(x[6:]))


def validate(ctx, rig):
    if not is_zero(rig) or not rig.is_editable:
        raise ValueError('Select an editable Zero Point rig')
    if abs(rig.matrix_world.to_3x3().determinant()) < 1e-9:
        raise ValueError('A nonzero rig scale is required')
    if ctx.scene.frame_subframe or (ctx.screen and ctx.screen.is_animation_playing):
        raise ValueError('Stop on a whole frame')
    if has_preview(rig):
        raise ValueError('Finish the active preview first')
    ad = rig.animation_data
    if (not ad or not ad.action or not ad.action_slot or ad.action.library or ad.use_tweak_mode
            or any(not t.mute for t in ad.nla_tracks) or ad.action_blend_type != 'REPLACE'
            or ad.action_influence != 1):
        raise ValueError('Choose a single local action at full strength without active NLA')
    pb = rig.pose.bones
    for k, (_, low) in LIMBS.items():
        if not any(c.type == 'IK' and c.target == rig and c.subtarget == k
                   and not c.mute and c.influence > .999 for c in pb[low].constraints):
            raise ValueError('Enable both arm and leg IK pairs')
        if any(not c.mute and c.influence > .0001 for c in pb[k].constraints):
            raise ValueError('Disable target follow constraints')
    for k in [*LIMBS, COG]:
        if not pb[k].parent or pb[k].parent.name != 'root':
            raise ValueError('Use the Zero Point control hierarchy')


def check(ctx, rig, cfg, goals, floor_before):
    pb = rig.pose.bones
    tips = endpoints(rig)
    errors = {k: (rig.matrix_world.to_3x3()@(tips[k]-goal)).length for k, goal in goals.items()}
    for k, error in errors.items():
        if error > TOL:
            raise ValueError(f'{LABELS[k]} missed its target by {error:.5f} BU')
    for k, (upper, lower) in LIMBS.items():
        if pb[upper].vector.angle(pb[lower].vector) > (cfg.elbow if k in HANDS else cfg.knee)+.0005:
            raise ValueError('Bend limit exceeded at '+LABELS[k])
    joints.check(rig, wrists=True, follow_heading=True)
    for key, p in physics.soles(rig, ctx.scene.mt_physics):
        if p.z < min(ctx.scene.mt_physics.floor, floor_before[key])-.0005:
            raise ValueError('Foot moved below the floor. Lift it or change its pin')
    return max(errors.values(), default=0.)


def build(ctx, rig, *, preview=False, live=False, drag=None):
    validate(ctx, rig)
    cfg = rig.mt_multi
    if drag:
        key, delta = drag
        tips = endpoints(rig)
        goals = {name: tips[name] for name in LIMBS}
        goals[key] = tips[key] + rig.matrix_world.to_3x3().inverted() @ delta
    else:
        goals = targets(rig, cfg)
    suggestion, free, job = None, {}, ''
    if live:
        from . import cascadeur_bridge
        suggestion, free, job = cascadeur_bridge.suggest(rig, endpoints(rig), goals, KEYS, LIMBS)
    shift, twist, nod = solve(rig, cfg, goals, suggestion)
    pb, ad = rig.pose.bones, rig.animation_data
    frame = ctx.scene.frame_current
    old, slot = ad.action, ad.action_slot
    floor = list(physics.soles(rig, ctx.scene.mt_physics))
    low = {s: min(p.z for k,p in floor if k == s) for s in 'lr'}
    start = endpoints(rig)
    before = {key: pb[lower].vector.copy() for key, (_, lower) in LIMBS.items()}
    values = {}
    for name, q in [(SPINE, twist), (NECK, nod)]:
        b = pb[name]
        axes = b.matrix.to_quaternion()
        values[name, ROT] = b.rotation_quaternion @ axes.inverted() @ q @ axes
    pivot = pb[SPINE].head.copy()
    for key in [COG, *LIMBS]:
        b = pb[key]
        dest = start[key]+shift
        if key in free:
            dest = start[key]+free[key]
        elif key in HANDS:
            dest = pivot+shift+twist@(start[key]-pivot)
        if key in FEET and key not in goals:
            world = rig.matrix_world.to_3x3()
            lift = max(0., ctx.scene.mt_physics.floor-low[key[-1]]-(world @ (dest-start[key])).z)
            dest += world.inverted() @ V((0, 0, lift))
        mat = b.matrix.copy()
        mat.translation = goals.get(key, dest)
        values[key, LOC] = rig.convert_space(pose_bone=b, matrix=mat, from_space='POSE', to_space='LOCAL').translation

    changed = {}

    def keyframe(name, prop, value):
        b = pb[name]
        if prop == ROT:
            value.make_compatible(b.rotation_quaternion)
        if max(abs(x-y) for x, y in zip(value, getattr(b, prop))) < 1e-6:
            return
        path = b.path_from_id(prop)
        curves = location_curves(old, slot, path)
        if ((prop == LOC and any(b.lock_location)) or
            (prop == ROT and (b.rotation_mode != 'QUATERNION' or b.lock_rotation_w or any(b.lock_rotation)))
            or any(c.data_path == path for c in ad.drivers)
            or any(c.mute or c.lock or c.modifiers or c.sampled_points or
                   (c.group and c.group.mute) for c in curves.values())):
            raise ValueError('Unlock editable, undriven channels for '+name)
        changed[name, prop] = getattr(b, prop).copy()
        setattr(b, prop, value)
        if not b.keyframe_insert(data_path=prop, frame=frame, group=name):
            raise ValueError('Key insertion failed on '+name)

    trial = old.copy()
    try:
        trial.name = 'Pose | '+old.name.removeprefix('Pose | ')
        trial.use_fake_user = False
        for attr in ('cmu_id', 'review_frames', 'mt_joins', 'mt_warnings', 'mt_drift'):
            if attr in trial:
                del trial[attr]
        ad.action = trial
        ad.action_slot = next(x for x in trial.slots if x.identifier == slot.identifier)
        for (name, prop), value in values.items():
            keyframe(name, prop, value)
        ctx.scene.frame_set(frame)
        for name in HANDS:
            if (name != drag[0] if drag else getattr(cfg, KEYS[name]).mode in ('PIN', 'WORLD')):
                continue
            b = pb[name]
            arc = before[name].rotation_difference(pb[LIMBS[name][1]].vector)
            axes = b.matrix.to_quaternion()
            keyframe(name, ROT, b.rotation_quaternion @ axes.inverted() @ arc @ axes)
        ctx.scene.frame_set(frame)
        error = check(ctx, rig, cfg, goals, low)
        if preview:
            cfg.bridge_job = job
            # Re-selecting the source cannot restore channels without source curves.
            cfg.backup = json.dumps([(name, prop, list(value))
                                     for (name, prop), value in changed.items()])
    except Exception:
        ad.action = old
        ad.action_slot = slot
        bpy.data.actions.remove(trial)
        for (name, prop), value in changed.items():
            setattr(pb[name], prop, value)
        ctx.scene.frame_set(frame)
        raise
    if not preview:
        old.use_fake_user = True
    return trial, error


class MT_PoseTarget(bpy.types.PropertyGroup):
    mode: EnumProperty(name='Constraint', items=[
        ('FREE','Follow','Move with the body'),
        ('PIN','Pin','Hold the current position'),
        ('MOVE','Move','Offset the current position in world axes'),
        ('WORLD','World pin','Reuse a fixed world coordinate across different frames'),
        ('OBJECT','Object','Use another object origin as the position goal')])
    delta: FloatVectorProperty(name='Offset', subtype='TRANSLATION', unit='LENGTH')
    anchor: FloatVectorProperty(name='Position', subtype='TRANSLATION', unit='LENGTH')
    object: PointerProperty(type=bpy.types.Object, name='Target')


class MT_MultiPose(bpy.types.PropertyGroup):
    hand_l: PointerProperty(type=MT_PoseTarget)
    hand_r: PointerProperty(type=MT_PoseTarget)
    foot_l: PointerProperty(type=MT_PoseTarget)
    foot_r: PointerProperty(type=MT_PoseTarget)
    pelvis: PointerProperty(type=MT_PoseTarget)
    head: PointerProperty(type=MT_PoseTarget)
    elbow: FloatProperty(name='Elbow bend', subtype='ANGLE', min=radians(30), max=radians(155), default=radians(150))
    knee: FloatProperty(name='Knee bend', subtype='ANGLE', min=radians(30), max=radians(145), default=radians(140))
    spine: FloatProperty(name='Spine change', subtype='ANGLE', min=0, max=radians(40), default=radians(24))
    neck: FloatProperty(name='Neck change', subtype='ANGLE', min=0, max=radians(40), default=radians(24))
    follow: FloatProperty(name='Body follow', min=0., max=1., default=.2)
    lean: FloatProperty(name='Spine lean', min=0., max=1., default=.28)
    source: PointerProperty(type=bpy.types.Action)
    trial: PointerProperty(type=bpy.types.Action)
    slot: bpy.props.StringProperty()
    backup: bpy.props.StringProperty()
    frame: bpy.props.IntProperty()
    error: FloatProperty()
    bridge_job: bpy.props.StringProperty()


def preset(cfg, kind):
    for key, attr in KEYS.items():
        t = getattr(cfg, attr)
        t.mode = 'PIN' if key in FEET else 'FREE'
        t.delta = (0.,0.,0.)
    if kind == 'REACH':
        for side, sign in [('l', 1), ('r', -1)]:
            t = getattr(cfg, 'hand_'+side)
            t.mode = 'MOVE'
            t.delta = (sign*.025, -.22, .24)
    if kind == 'STEP':
        cfg.hand_l.mode = 'PIN'
        cfg.hand_r.mode = cfg.foot_l.mode = 'MOVE'
        cfg.hand_r.delta = (.02, -.18, .17)
        cfg.foot_l.delta = (0., -.13, .10)


def finish(ctx, rig, keep):
    cfg, ad = rig.mt_multi, rig.animation_data
    if not cfg.trial or not cfg.source or not ad or ad.action != cfg.trial:
        raise ValueError('Select the preview action first')
    trial = cfg.trial
    if keep:
        cfg.source.use_fake_user = trial.use_fake_user = True
    else:
        slot = next((x for x in cfg.source.slots if x.identifier == cfg.slot), None)
        if not slot:
            raise ValueError('Original action slot missing')
        ad.action = cfg.source
        ad.action_slot = slot
        for name, prop, value in json.loads(cfg.backup or '[]'):
            setattr(rig.pose.bones[name], prop, value)
    cfg.backup = ''
    cfg.source = cfg.trial = None
    if not keep and not trial.users:
        bpy.data.actions.remove(trial)
    ctx.scene.frame_set(cfg.frame)


def run_pose(ctx, rig, *, preview, live, drag=None):
    cfg, ad = rig.mt_multi, rig.animation_data
    source = ad.action if ad else None
    slot = ad.action_slot.identifier if ad and ad.action_slot else ''
    trial, error = build(ctx, rig, preview=preview, live=live, drag=drag)
    if preview:
        cfg.source, cfg.trial, cfg.slot = source, trial, slot
        cfg.frame, cfg.error = ctx.scene.frame_current, error
    return trial, error


def drag_preview(ctx, rig, key, delta):
    return run_pose(ctx, rig, preview=True, live=True, drag=(key, delta))


class MT_OT_multipose(bpy.types.Operator):
    bl_idname = 'motion_tools.multi_pose'
    bl_label = 'Advanced Auto Pose'
    bl_options = {'UNDO'}
    operation: EnumProperty(items=[(k, k.title(), '') for k in
        ('PREVIEW','KEEP','DISCARD','CAPTURE','RESET','REACH','STEP','APPLY','STATUS','LIVE')])
    point: EnumProperty(items=[(k, LABELS[k], '') for k in KEYS])

    @classmethod
    def description(cls, ctx, props):
        if props.operation == 'LIVE':
            return 'Send limb vectors and goals to local Cascadeur AutoPosing on a temporary Manny tab. Preview on a copy'
        if props.operation == 'STATUS':
            return 'Check the local Cascadeur script server without opening a scene'
        if props.operation == 'CAPTURE':
            return 'Capture the current world position and reuse it on other frames'
        if props.operation == 'RESET':
            return 'Set both feet to Pin, release the other targets and clear offsets'
        return 'Solve or review simultaneous position targets on the selected rig'

    @classmethod
    def poll(cls, ctx):
        return bool(is_zero(rig_for(ctx)) and ctx.mode in {'POSE','OBJECT'})

    def execute(self, ctx):
        rig = rig_for(ctx)
        cfg = rig.mt_multi
        op = self.operation
        try:
            if op == 'STATUS':
                from .cascadeur_bridge import health
                version, _ = health()
                self.report({'INFO'}, f'Cascadeur {version} ready on localhost:8765')
            elif op in ('KEEP', 'DISCARD'):
                finish(ctx, rig, op == 'KEEP')
            elif cfg.trial:
                raise ValueError('Keep or discard your previous pose first')
            elif op == 'CAPTURE':
                t = getattr(cfg, KEYS[self.point])
                t.anchor = rig.matrix_world @ endpoints(rig)[self.point]
                t.mode = 'WORLD'
            elif op in ('RESET', 'STEP', 'REACH'):
                preset(cfg, op)
            else:
                trial, error = run_pose(ctx, rig, preview=op in ('PREVIEW', 'LIVE'), live=op == 'LIVE')
                self.report({'INFO'}, f'{trial.name} · maximum error {error:.6f} BU')
        except (KeyError, ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}


class MT_PT_multipose(bpy.types.Panel):
    bl_label = 'Advanced Auto Pose'
    bl_idname = 'MT_PT_multipose'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Motion Tools'
    bl_order = -30

    @classmethod
    def poll(cls, ctx):
        return MT_OT_multipose.poll(ctx)

    def draw(self, ctx):
        ui = self.layout
        rig = rig_for(ctx)
        cfg = rig.mt_multi
        def button(row, op, text):
            row.operator('motion_tools.multi_pose', text=text).operation = op
        if cfg.trial:
            if cfg.bridge_job:
                ui.label(text=cfg.bridge_job)
            ui.label(text=f'Frame {cfg.frame} · error {cfg.error:.6f} BU')
            if not rig.animation_data or rig.animation_data.action != cfg.trial:
                ui.label(text='Return to '+cfg.trial.name, icon='INFO')
            row = ui.row(align=True)
            button(row, 'KEEP', 'Keep pose')
            button(row, 'DISCARD', 'Discard')
            return
        if ctx.mode == 'POSE':
            if any(rig.pose.bones.get(k) and rig.pose.bones[k].hide for k in NAMES):
                ui.operator('motion_tools.pose_view', text='Restore full body for drag').focus = 'BODY'
            else:
                ui.prop(ctx.window_manager, 'mt_drag_handles', toggle=True)
            if ctx.window_manager.mt_drag_handles:
                ui.label(text='Drag a ring · other limbs pinned')
                ui.label(text='Release to solve in Cascadeur')
                if not ctx.space_data.show_gizmo:
                    ui.prop(ctx.space_data, 'show_gizmo', text='Show gizmos')
        else:
            ui.label(text='Enter Pose Mode for Cascadeur drag')
        row = ui.row(align=True)
        button(row, 'REACH', 'Both hands')
        button(row, 'STEP', 'Step + reach')
        button(ui, 'RESET', 'Pin feet')
        for name, attr in KEYS.items():
            t = getattr(cfg, attr)
            row = ui.row(align=True)
            row.label(text=LABELS[name])
            row.prop(t, 'mode', text='')
            op = row.operator('motion_tools.multi_pose', text='', icon='PINNED')
            op.operation, op.point = 'CAPTURE', name
            if t.mode in ('MOVE', 'WORLD', 'OBJECT'):
                ui.prop(t, {'MOVE':'delta','WORLD':'anchor','OBJECT':'object'}[t.mode], text='')
        ui.label(text='Follow and joint limits')
        for a,b in [('follow','lean'),('elbow','knee'),('spine','neck')]:
            ui.prop(cfg, a)
            ui.prop(cfg, b)
        button(ui, 'PREVIEW', 'Preview pose on copy')
        box = ui.box()
        box.label(text='Cascadeur · localhost:8765')
        button(box, 'STATUS', 'Check connection')
        button(box, 'LIVE', 'Preview with Cascadeur')


classes = (MT_PoseTarget, MT_MultiPose, MT_OT_multipose, MT_OT_cascadeur_drag, MT_GGT_cascadeur, MT_PT_multipose)


def register():
    bpy.types.WindowManager.mt_drag_handles = bpy.props.BoolProperty(
        name='Cascadeur · Select & Drag', options={'SKIP_SAVE'})
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.mt_multi = PointerProperty(type=MT_MultiPose)


def unregister():
    del bpy.types.WindowManager.mt_drag_handles
    del bpy.types.Object.mt_multi
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
