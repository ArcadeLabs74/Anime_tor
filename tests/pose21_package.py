"""Exercise the extracted extension, reopened demo, rollback and reference inputs."""
import json
from math import radians
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bpy
from mathutils import Vector as V

root = Path(__file__).resolve().parents[1]
tmp = TemporaryDirectory()
with ZipFile(root/'motion_tools-0.21.0.zip') as z:
    z.extractall(Path(tmp.name)/'motion_tools')
sys.path.insert(0, tmp.name)
import motion_tools as addon
from motion_tools import multipose as mp

addon.register()
ctx = bpy.context
bpy.ops.wm.open_mainfile(filepath=str(root/'Zero-Point-Multi-Pose.blend'))
s, rig = ctx.scene, ctx.object
cfg, ad = rig.mt_multi, rig.animation_data
demo = ad.action
neutral = bpy.data.actions['Pose | Neutral']
assert demo.name == 'Pose | Five edits' and s.frame_end == 225 and s.render.fps == 30
reference = json.loads((root/'evidence/pose21-cascadeur.json').read_text())
assert reference['ok'] and len(reference['cases']) == 5


def positions():
    ev = rig.evaluated_get(ctx.evaluated_depsgraph_get())
    return {mp.KEYS[k]: ev.matrix_world @ v for k, v in mp.endpoints(ev).items()}


def keys(action):
    return {k: [tuple(p.co) for p in curve.keyframe_points]
            for k, curve in addon.blending.curves(action).items()}


s.frame_set(1)
start = positions()
arm = sum(rig.pose.bones[b].length for b in ('upperarm_l', 'lowerarm_l'))
report = dict(job=reference['job'], arm_length_BU=arm, samples=449, cases={})
state = None
for tick in range(449):
    frame = 1 + tick//2
    s.frame_set(frame, subframe=(tick % 2)*.5)
    case = reference['cases'][tick//90]
    row = report['cases'].setdefault(case['name'], dict(max_pin_BU=0., max_target_BU=0., min_sole_BU=1.))
    ev = rig.evaluated_get(ctx.evaluated_depsgraph_get())
    state = addon.joints.check(ev, state, wrists=True, follow_heading=True)
    low = min(p.z for _, p in addon.physics.soles(ev, s.mt_physics))
    row['min_sole_BU'] = min(low, row['min_sole_BU'])
    assert low >= -.001, (frame, low)
    here = positions()
    diff = {k: here[k]-p for k,p in start.items()}
    pin = max(diff[k].length for k in case['pins'])
    row['max_pin_BU'] = max(row['max_pin_BU'], pin)
    assert pin < mp.TOL, (frame, pin)
    if tick % 2:
        continue
    i = (frame-1) % 45
    t = min(i, 44-i, 17)/17
    gain = t*t*(3-2*t)
    miss = max((diff[k]-V(v)*(gain*arm)).length for k,v in case['moves'].items())
    row['max_target_BU'] = max(row['max_target_BU'], miss)
    assert miss < mp.TOL, (frame, miss)
    if i == 17:
        row['relative_response'] = {k: list(v/arm) for k,v in diff.items()}
        row['response_gap_arm_lengths'] = {
            k: (diff[k]/arm-V(v)).length for k,v in case['relative_response'].items()}
        row['target_error'] = miss/arm
        row['pin_error'] = pin/arm
        row['cascadeur_target_error'] = case['target_error']
        row['cascadeur_pin_error'] = case['pin_error']

print('Playback passed', flush=True)
source_keys = keys(neutral)
ad.action = neutral
s.frame_set(13)
slot = ad.action_slot
count = len(bpy.data.actions)


def operate(op, **kwargs):
    assert bpy.ops.motion_tools.multi_pose(operation=op, **kwargs) == {'FINISHED'}


def reject(reason):
    before, original, orig_slot, n = positions(), ad.action, ad.action_slot, len(bpy.data.actions)
    try:
        mp.build(ctx, rig)
    except ValueError as exc:
        assert reason in str(exc), str(exc)
        print('Rejected', exc, flush=True)
    else:
        raise AssertionError('Expected rejection for '+reason)
    assert ad.action == original and ad.action_slot == orig_slot and len(bpy.data.actions) == n
    assert max((p-before[k]).length for k,p in positions().items()) < 1.e-5
    assert keys(neutral) == source_keys


operate('REACH')
cfg.head.mode = 'PIN'
operate('PREVIEW')
assert cfg.trial == ad.action and cfg.source == neutral
assert (positions()['head']-start['head']).length < mp.TOL
reject('active preview')
s.frame_set(23)
operate('DISCARD')
assert not cfg.trial and s.frame_current == 13 and len(bpy.data.actions) == count
assert ad.action == neutral and ad.action_slot == slot
operate('STEP')
operate('PREVIEW')
copy = ad.action
operate('KEEP')
assert not cfg.trial and ad.action == copy != neutral and keys(neutral) == source_keys
assert (positions()['foot_l']-start['foot_l']-V(cfg.foot_l.delta)).length < mp.TOL

ad.action = demo
s.frame_set(1)
operate('RESET')
operate('CAPTURE', point='CTRL_arm_ik_l')
s.frame_set(5)
assert (positions()['hand_l']-start['hand_l']).length > .01
operate('PREVIEW')
assert (positions()['hand_l']-start['hand_l']).length < mp.TOL
operate('DISCARD')
ad.action = neutral
s.frame_set(13)
operate('RESET')
obj = bpy.data.objects.new('Goal', None)
s.collection.objects.link(obj)
obj.location = start['hand_l']+V((0.,-.05,.06))
ctx.view_layer.update()
cfg.hand_l.mode, cfg.hand_l.object = 'OBJECT', obj
cfg.foot_l.mode = 'FREE'
operate('PREVIEW')
assert (positions()['hand_l']-obj.location).length < mp.TOL
assert (positions()['foot_r']-start['foot_r']).length < mp.TOL
operate('DISCARD')
cfg.hand_l.object = None
reject('separate target')
operate('RESET')
cfg.pelvis.mode = 'PIN'
cfg.hand_l.mode = 'MOVE'
cfg.hand_l.delta = (5.,0.,0.)
reject('conflict')
operate('RESET')
cfg.foot_l.mode = 'MOVE'
cfg.foot_l.delta = (0.,0.,-.05)
reject('below the floor')
operate('RESET')
cfg.pelvis.mode = 'MOVE'
cfg.pelvis.delta = (0.,0.,-.10)
cfg.knee = radians(30)
reject('conflict')
cfg.property_unset('knee')
operate('REACH')
cfg.elbow = radians(30)
cfg.pelvis.mode = 'PIN'
cfg.spine = 0.
reject('conflict')
cfg.property_unset('elbow')
cfg.property_unset('spine')
operate('RESET')
cfg.spine = cfg.neck = 0.
cfg.pelvis.mode = 'PIN'
cfg.head.mode = 'MOVE'
cfg.head.delta = (.05,0.,0.)
reject('conflict')
cfg.property_unset('spine')
cfg.property_unset('neck')
operate('REACH')
s.frame_set(13, subframe=.5)
reject('whole frame')
s.frame_set(13)
rig.pose.bones['CTRL_arm_ik_r'].lock_location[0] = True
reject('Unlock')
rig.pose.bones['CTRL_arm_ik_r'].lock_location[0] = False

# A sparse action has no source curve to restore this control on discard.
sparse = neutral.copy()
sparse.use_fake_user = False
ad.action = sparse
bag = sparse.layers[0].strips[0].channelbag(ad.action_slot)
control = rig.pose.bones['CTRL_arm_ik_l']
for fc in list(bag.fcurves):
    if fc.data_path == control.path_from_id('location'):
        bag.fcurves.remove(fc)
s.frame_set(13)
before = positions()
operate('PREVIEW')
assert (positions()['hand_l']-before['hand_l']).length > .1
operate('DISCARD')
assert ad.action == sparse and not sparse.use_fake_user
assert max((p-before[k]).length for k,p in positions().items()) < 1.e-5
assert keys(neutral) == source_keys
(root/'docs/pose21-results.json').write_text(json.dumps(report, indent=2)+'\n')
print('PASS 225 frames, 224 half frames, pins, object, world capture, limits and rollback')
addon.unregister()
tmp.cleanup()
