"""Run after open_demo.py in a disposable Blender with --enable-event-simulate and -- --drag."""
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from motion_tools import multipose as mp

ctx = bpy.context
win = ctx.window
rig = ctx.object
area = next(a for a in ctx.screen.areas if a.type == 'VIEW_3D')
region = next(r for r in area.regions if r.type == 'WINDOW')


def test_mouse():
    original = rig.animation_data.action
    old = mp.endpoints(rig)
    key = mp.HANDS[0]
    p = location_3d_to_region_2d(region, area.spaces.active.region_3d, rig.matrix_world @ old[key])
    x, y = int(region.x + p.x), int(region.y + p.y)

    def restored():
        assert rig.animation_data.action == original and not rig.mt_multi.trial
        assert max((mp.endpoints(rig)[k]-v).length for k, v in old.items()) < 1e-5

    for cancel in (True, False):
        for typ, value, offset in [('MOUSEMOVE', 'NOTHING', 0), ('LEFTMOUSE', 'PRESS', 0),
                                   ('MOUSEMOVE', 'NOTHING', 15), ('MOUSEMOVE', 'NOTHING', 31)]:
            win.event_simulate(type=typ, value=value, x=x, y=y+offset)
            yield .35
        assert ctx.active_pose_bone.name == key
        assert (mp.endpoints(rig)[key] - old[key]).length > .01
        if cancel:
            win.event_simulate(type='ESC', value='PRESS', x=x, y=y+31)
            yield .35
            restored()
            win.event_simulate(type='ESC', value='RELEASE', x=x, y=y+31)
            yield .35
        win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y+31)
        yield .5
        if cancel:
            restored()
    cfg = rig.mt_multi
    assert cfg.trial and cfg.bridge_job and cfg.error < mp.TOL
    assert (mp.endpoints(rig)[key] - old[key]).length > .01
    print(cfg.bridge_job, cfg.error, flush=True)
    bpy.ops.motion_tools.multi_pose(operation='DISCARD')
    restored()
    print('Drag, cancel, live release and discard passed', flush=True)


steps = test_mouse()


def advance():
    try:
        return next(steps)
    except StopIteration:
        bpy.ops.wm.quit_blender()
    except Exception:
        import traceback
        traceback.print_exc()
        bpy.ops.wm.quit_blender()


import sys
if '--enable-event-simulate' in sys.argv and '--drag' in sys.argv:
    bpy.app.timers.register(advance, first_interval=2.)
