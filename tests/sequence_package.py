"""Verify the shipped zip against a reopened action and write the reference fixture."""
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bpy
import numpy as np

root = Path(__file__).resolve().parents[1]
tmp = TemporaryDirectory()
with ZipFile(root / 'motion_tools-0.19.0.zip') as z:
    z.extractall(Path(tmp.name) / 'motion_tools')
sys.path.insert(0, tmp.name)
import motion_tools as addon
from motion_tools import sequence as seq

addon.register()
ctx = bpy.context
bpy.ops.wm.open_mainfile(filepath=str(root / 'Zero-Point-Sequence.blend'))
r, s = ctx.object, ctx.scene
ad = r.animation_data
source = ad.action
assert [x.kind for x in s.mt_sequence.clips] == list(seq.PRESET)
assert s.frame_end == 191 and s.render.fps == 30
expected = [('Walk', 1), ('Run', 74), ('Jump', 121), ('Land', 151), ('Stop', 174)]
assert [(p.name, p.frame) for p in source.pose_markers] == expected


def curves(action):
    bag = action.layers[0].strips[0].channelbag(action.slots[0])
    return np.array([[k.co.y for k in c.keyframe_points] for c in bag.fcurves])


before = curves(source)
assert bpy.ops.motion_tools.sequence() == {'FINISHED'}
assert source != ad.action and source.use_fake_user
assert np.array_equal(curves(source), before)
assert before.shape == (222, 191) and np.allclose(curves(ad.action), before, atol=1e-5)
print('PASS regenerated 222 channels from the package', flush=True)

# Include every half frame. Track the exact same sole samples on consecutive frames.
records, drift, clearance, air, state = [], [], [], [], None
last = None
for i in range(381):
    t = 1 + i/2
    s.frame_set(int(t), subframe=t%1)
    ev = r.evaluated_get(ctx.evaluated_depsgraph_get())
    state = addon.joints.check(ev, state, wrists=True)
    pb = ev.pose.bones
    sites = np.asarray([tuple(p) for _, p in addon.physics.soles(ev, s.mt_physics)])
    low = np.min(sites[:, 2])
    clearance.append(low)
    if low > .003 and t.is_integer() and 130 <= t <= 158:
        air.append(int(t))
    if last is not None:
        active = np.maximum(last[:, 2], sites[:, 2]) < .003
        drift.append(float(np.linalg.norm((sites-last)[active, :2], axis=1).max(initial=0)))
    last = sites
    sample = {'frame': t}
    points = {name: pb[name].head for name in ['root', 'pelvis', 'CTRL_COG', 'hand_l', 'hand_r']}
    for side, j in [('l', 0), ('r', 6)]:
        for label, index in [('heel', j), ('toe', j+4)]:
            points[label+'_'+side] = sites[index:index+2].mean(axis=0)
    for name, point in points.items():
        for axis, value in zip('xyz', point):
            sample[name+'_'+axis] = round(float(value), 7)
    records.append(sample)

assert air == list(range(134, 151)), air
assert min(clearance) >= -.001 and max(drift) < .001, (min(clearance), max(drift))
assert all(records[-1][k] == row[k] for row in records[346:] for k in row if k != 'frame')
assert records[-1]['root_y'] < -4.5
for f in (65, 74, 112, 121, 165, 174):
    j = 2*(f-1)
    window = np.array([[p['pelvis_'+a] for a in 'xyz'] for p in records[j-2:j+3]])
    assert np.linalg.norm(np.diff(window, axis=0), axis=1).max() < .035

# Validate an actual rejection after keys have been written.
s.frame_set(21, subframe=.5)
count, current, slot = len(bpy.data.actions), ad.action, ad.action_slot
check = seq.check
def reject(*args):
    s.frame_set(3)
    raise ValueError('test rejection')
seq.check = reject
try:
    seq.build(ctx, r, ['Run', 'Stop'], 9, 12)
    raise AssertionError('accepted invalid trial')
except ValueError as exc:
    assert str(exc) == 'test rejection'
finally:
    seq.check = check
assert len(bpy.data.actions) == count and ad.action == current and ad.action_slot == slot
assert s.frame_current_final == 21.5 and s.frame_end == 191
for fps, kinds in [(24, ['Walk']), (30, ['Stop']), (30, ['Run']*9)]:
    s.render.fps = fps
    try:
        seq.build(ctx, r, kinds, 9, 12)
        raise AssertionError('bad input accepted')
    except ValueError:
        assert len(bpy.data.actions) == count and ad.action == current
arrange = bpy.ops.motion_tools.arrange
assert arrange(edit='ADD') == arrange(edit='UP', index=4) == {'FINISHED'}
assert [x.kind for x in s.mt_sequence.clips][-2:] == ['Walk', 'Stop']
assert arrange(edit='DOWN', index=3) == arrange(edit='REMOVE', index=4) == {'FINISHED'}
assert arrange(edit='PRESET') == {'FINISHED'}
print('PASS rollback, validation, clip controls, jump timing and subframe contacts', flush=True)

stress = []
for span in [6, 9, 15]:
    for recipe in ['Walk Walk Run Run Walk Stop Walk',
                   'Jump Jump Run Jump Stop Run Stop Jump', 'Walk Jump Walk Stop Stop']:
        length, peak = seq.build(ctx, r, recipe.split(), span, 5)
        assert peak < .001
        stress.append(dict(recipe=recipe, transition=span, frames=length, max_contact_step_BU=peak))
    print('PASS repeated and reordered motions at', span, flush=True)

report = dict(fps=30, frames=191, markers=dict(expected), jump_air_frames=air,
              root_travel_BU=-records[-1]['root_y'], min_sole_z_BU=float(min(clearance)),
              max_contact_half_step_BU=max(drift), stress=stress)
with (root / 'evidence/sequence-blender.csv').open('w', newline='') as out:
    writer = csv.DictWriter(out, fieldnames=list(records[0]))
    writer.writeheader()
    writer.writerows(records)
(root / 'docs/sequence-results.json').write_text(json.dumps(report, indent=2)+'\n')
addon.unregister()
print('PASS motion sequence package')
