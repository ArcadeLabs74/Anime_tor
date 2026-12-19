"""Run with blender -b --factory-startup -Y --python-exit-code 1 -P tests/joint_checks.py"""
from pathlib import Path
import sys
import bpy
from mathutils import Vector as V

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from motion_tools.joints import check, _bend


def rejected(fn, message):
    try:
        fn()
    except ValueError as exc:
        assert message in str(exc), exc
    else:
        raise AssertionError(f'Expected rejection for {message}')


def sample(kind, x, y, old=None):
    return _bend(kind, 'l', V((x,y,-1)), V((-x,-y,-1)), old)


for kind, y in [('knee', -.1), ('elbow', .1)]:
    old = sample(kind, .5, y)
    straight = sample(kind, 0, 0, old)
    rejected(lambda: sample(kind, -.5, y, straight), 'plane flipped')
    rejected(lambda: sample(kind, 0, 100*y), 'Excessive')
    rejected(lambda: sample(kind, 0, -y), 'knee' if kind=='knee' else 'elbow')
    rejected(lambda: sample(kind, float('nan'), y), 'Degenerate')
    assert sample(kind, 0, 0) is None

for name in ('Locomotion', 'Run', 'Jump', 'Ramp', 'Auto-Physics', 'Terrain'):
    bpy.ops.wm.open_mainfile(filepath=str(root / f'Zero-Point-{name}.blend'))
    c = bpy.context
    s = c.scene
    rig = c.object
    if name=='Terrain':
        s.frame_set(41)
        rejected(lambda: check(rig.evaluated_get(c.evaluated_depsgraph_get())), 'Backward knee')
        continue
    state = None
    for f in range(s.frame_start, s.frame_end+1):
        s.frame_set(f)
        ev = rig.evaluated_get(c.evaluated_depsgraph_get())
        state = check(ev, state, wrists=name in ('Locomotion','Run'))
    print(name, s.frame_end - s.frame_start + 1, 'frames')
print('PASS Zero Point joint limits, near-extension flips, legacy frame 41 and five active actions')
