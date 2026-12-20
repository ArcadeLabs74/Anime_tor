"""Test a fresh 0.20 package on the saved examples, all CMU inputs and an edited action."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys
import json
import math
import numpy as np
import bpy

root = Path(__file__).resolve().parents[1]
tmp = TemporaryDirectory()
with ZipFile(root/'motion_tools-0.21.0.zip') as z:
    z.extractall(Path(tmp.name)/'motion_tools')
sys.path.insert(0, tmp.name)
import motion_tools as addon
from motion_tools import blending as B

addon.register()
ctx = bpy.context
bpy.ops.wm.open_mainfile(filepath=str(root/'Zero-Point-Blend.blend'))
rig, scene = ctx.object, ctx.scene
ad = rig.animation_data
cfg = scene.mt_blend
library = {a['cmu_id']: a for a in bpy.data.actions if a.get('cmu_id')}
assert len(library) == 12 and all(B.accepts(None, a) for a in library.values())
report = {}


def keys(action):
    return {key: np.asarray([tuple(k.co) for k in fc.keyframe_points])
            for key, fc in B.curves(action).items()}


def check_input(action, saved):
    current = keys(action)
    assert current.keys() == saved.keys()
    assert all(np.allclose(saved[k], current[k], atol=1e-6) for k in saved)


def metrics(action):
    return dict(frames=int(action.frame_range.y), joins=json.loads(action['mt_joins']),
                join_half_step_BU=action['mt_drift'], warnings=json.loads(action['mt_warnings']))


def evaluate(action):
    out = metrics(action)
    previous = state = None
    peak, low = 0., 1.
    for tick in range(2, 2*out['frames']+1):
        scene.frame_set(tick//2, subframe=(tick%2)/2)
        ev = rig.evaluated_get(ctx.evaluated_depsgraph_get())
        state = addon.joints.check(ev, state, wrists=True, follow_heading=True)
        sole = [v for _, v in addon.physics.soles(ev, scene.mt_physics)]
        low = min(low, min(p.z for p in sole))
        if previous:
            for a, b in zip(previous, sole):
                if max(a.z, b.z) < .003:
                    peak = max(peak, (a.xy-b.xy).length)
        previous = sole
    out.update(all_half_step_BU=peak, min_sole_z_BU=low,
               net_xy_BU=list(ev.pose.bones['root'].head.xy))
    print('Metrics', out, flush=True)
    assert low >= -.001 and peak < .001
    assert not out['warnings'] and out['join_half_step_BU'] < .001
    return out


sources = {k: keys(a) for k, a in library.items()}
for preset, label in [('PRESET', 'Walk + Run + Sudden stop'), ('TURN', 'Walk + Left turn + Slow stop')]:
    saved = bpy.data.actions['Blend | '+label]
    assert bpy.ops.motion_tools.blend_edit(edit=preset) == {'FINISHED'}
    assert bpy.ops.motion_tools.blend_actions() == {'FINISHED'}
    assert ad.action != saved
    check_input(ad.action, keys(saved))
    report[preset] = evaluate(ad.action)
    assert [j['support'] for j in report[preset]['joins']] == ['l', 'r']
    if preset == 'PRESET':
        live = json.loads((root/'evidence/blend-root.json').read_text())['result']
        positions = []
        for frame in range(69, 78):
            scene.frame_set(frame)
            p = rig.pose.bones['root'].head
            positions.append([p.x*100, p.z*100, -p.y*100])
        assert live['source_cm'] == live['dest_cm']
        difference = float(np.max(np.abs(np.asarray(positions)-live['dest_cm'])))
        assert difference < .0001
        report['live_root_max_component_error_cm'] = difference
    cfg.stabilize = False
    baseline = B.build(ctx, rig)
    cfg.stabilize = True
    report[preset]['unlocked_join_half_step_BU'] = baseline['mt_drift']
    assert report[preset]['join_half_step_BU'] < baseline['mt_drift']
assert report['TURN']['net_xy_BU'][0] > 1
assert report['PRESET']['net_xy_BU'][1] < -4

def select(*actions):
    cfg.clips.clear()
    for action in actions:
        B.assign(cfg.clips.add(), action)


report['inputs'] = {}
for code, action in library.items():
    select(library['02_01'], action)
    trial = B.build(ctx, rig)
    report['inputs'][code] = metrics(trial)
    print('CMU', code, report['inputs'][code], flush=True)
    assert trial['mt_drift'] < .003 and not json.loads(trial['mt_warnings'])
for code, action in library.items():
    check_input(action, sources[code])

# A renamed, edited source with no CMU metadata must work with trims and manual curves.
custom = library['02_01'].copy()
del custom['cmu_id']
custom.name = 'Edited stride'
curve = B.curves(custom)['pose.bones["root"].location', 0]
for k in curve.keyframe_points:
    k.co.y += .5
curve.update()
select(library['02_01'], custom)
item = cfg.clips[1]
item.trim, item.start, item.end = True, 2, 72
item.ease_in, item.ease_out, item.angle = .25, .8, math.radians(30)
trial = B.build(ctx, rig)
report['edited'] = metrics(trial)
assert 2 <= report['edited']['joins'][0]['incoming_start'] <= 16
assert ad.action.frame_range.y < 155
assert abs(report['edited']['joins'][0]['rotation_deg']) > 12
assert not report['edited']['warnings']
item.foot = B.LEFT if report['edited']['joins'][0]['support']=='l' else B.RIGHT
assert metrics(B.build(ctx, rig))['joins'][0]['support'] == item.foot[-1]
assert bpy.ops.motion_tools.blend_edit(edit='UP', index=1) == {'FINISHED'}
assert cfg.clips[0].action == custom
assert bpy.ops.motion_tools.blend_edit(edit='DOWN', index=0) == {'FINISHED'}
assert bpy.ops.motion_tools.blend_edit(edit='REMOVE', index=1) == {'FINISHED'}
assert len(cfg.clips) == 1
assert bpy.ops.motion_tools.blend_edit(edit='ADD') == {'FINISHED'}
assert cfg.clips[1].action == ad.action

# Fail before creation and after the new action is assigned.
select(library['02_01'], library['02_03'])
scene.frame_set(14, subframe=.5)
scene.use_preview_range = True
original, slot, count = ad.action, ad.action_slot, len(bpy.data.actions)
old_range = (scene.frame_start, scene.frame_end)
verify = B.verify
def reject(*args):
    scene.frame_set(1)
    raise ValueError('forced rejection')
for bad in ['trim', 'fps', 'late']:
    scene.render.fps = 24 if bad == 'fps' else 30
    cfg.clips[1].trim = bad == 'trim'
    cfg.clips[1].end = 2
    if bad == 'late':
        B.verify = reject
    try:
        B.build(ctx, rig)
        raise AssertionError('Should reject '+bad)
    except ValueError as exc:
        if bad == 'late':
            assert str(exc) == 'forced rejection'
    finally:
        B.verify = verify
    assert ad.action == original and ad.action_slot == slot and len(bpy.data.actions) == count
    assert scene.frame_current_final == 14.5 and scene.use_preview_range
    assert (scene.frame_start, scene.frame_end) == old_range

# Live Cascadeur's plain-transform interval test, in the same zero-based sample indices.
evidence = json.loads((root/'evidence/blend-cascadeur.json').read_text())
x = evidence[1]['result']
assert np.allclose(x['from_frame_4'][12:21], 40)
assert np.allclose(x['layers'][12:21], x['before'][:9])
assert np.allclose(evidence[0]['result']['equal_length'][12:21], 0)
report['interval_fixture'] = dict(start=12, end=20, source=x['before'][:9], copied=x['layers'][12:21])
(root/'docs/blend-results.json').write_text(json.dumps(report, indent=2)+'\n')
addon.unregister()
print('PASS saved actions, half frames, twelve inputs, edits and rollback')
