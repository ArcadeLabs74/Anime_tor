"""Build a self-contained two-take Zero Point demo from the CMU action library."""
from pathlib import Path
import json
import sys

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import motion_tools as addon

addon.register()
ctx = bpy.context
ctx.preferences.filepaths.save_version = 0
bpy.ops.wm.open_mainfile(filepath=str(root / 'Zero-Point-CMU-Library-017.blend'))
s, r = ctx.scene, ctx.object
cfg = s.mt_blend
actions = {a.get('cmu_id'): a for a in bpy.data.actions if a.get('cmu_id')}
assert len(actions) == 12
for code in ('02_01', '16_17', '16_33'):
    addon.blending.assign(cfg.clips.add(), actions[code])
turn = addon.blending.build(ctx, r)
turn.name = 'Blend | Walk + Left turn + Slow stop'
assert bpy.ops.motion_tools.blend_edit(edit='PRESET') == {'FINISHED'}
assert bpy.ops.motion_tools.blend_actions() == {'FINISHED'}
straight = r.animation_data.action
straight.name = 'Blend | Walk + Run + Sudden stop'
s.timeline_markers.clear()
s.mt_physics.show = False
r.mt_gait.landings = ''
for a in [straight, turn]:
    a.use_fake_user = True
    print(a.name, a.frame_range[:], a['mt_joins'], a['mt_warnings'], flush=True)

sys.path.insert(0, str(root/'tests'))
from zero_stage import setup
cam = setup(ctx, r)
s.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(root / 'Zero-Point-Blend.blend'))
if '--' in sys.argv:
    dest = Path(sys.argv[sys.argv.index('--')+1])
    dest.mkdir(parents=True, exist_ok=True)
    for tag, action in [('run', straight), ('turn', turn)]:
        r.animation_data.action = action
        if tag == 'turn':
            delta = Vector((-6, -6, 3.6))
            cam.rotation_euler = (-delta).to_track_quat('-Z', 'Y').to_euler()
            cam.location = delta + Vector((.16, -.16, .95))
        s.frame_end = int(action.frame_range.y)
        s.frame_set(1)
        s.render.filepath = str(dest / (tag+'-'))
        (dest / (tag+'.json')).write_text(action['mt_joins'])
        bpy.ops.render.render(animation=True)
addon.unregister()
