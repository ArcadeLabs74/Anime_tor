"""Sample five constrained edits, hold each, then return to the same neutral stance."""
import sys
import json
from pathlib import Path
import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root/'tests')]
import motion_tools as addon
from motion_tools import multipose as mp
from zero_stage import setup

addon.register()
ctx = bpy.context
ctx.preferences.filepaths.save_version = 0
bpy.ops.wm.open_mainfile(filepath=str(root/'Zero-Point-Rhythm-Jump.blend'))
s, rig = ctx.scene, ctx.object
s.frame_set(1)
cfg, ad = rig.mt_multi, rig.animation_data
ref = json.loads((root/'evidence/pose21-cascadeur.json').read_text())
labels = ['Two-hand reach', 'Fixed pelvis', 'Step and reach', 'Head and hand', 'Crouch']
base = ad.action
base.use_fake_user = True
arm = sum(rig.pose.bones[k].length for k in ('upperarm_l','lowerarm_l'))
def read():
    return {k: c.evaluate(1) for k,c in addon.blending.curves(ad.action).items()}

# Only the requested targets are interpolated. Solve IK, reach and limits afresh.
samples, markers = [], []
neutral = read()
for label, case in zip(labels, ref['cases']):
    markers.append((label, len(samples)+1))
    rising = [neutral]
    for f in range(1, 18):
        t = f/17
        strength = t*t*(3-2*t)
        for attr in mp.KEYS.values():
            item = getattr(cfg, attr)
            item.mode = 'PIN' if attr in case['pins'] else 'FREE'
            if attr in case['moves']:
                item.mode = 'MOVE'
                item.delta = Vector(case['moves'][attr])*(arm*strength)
        trial, error = mp.build(ctx, rig)
        rising.append(read())
        ad.action = base
        s.frame_set(1)
        bpy.data.actions.remove(trial)
    samples.extend(rising + [rising[-1]]*9 + rising[::-1])
    print(label, len(samples), error, flush=True)
s.timeline_markers.clear()
s.frame_start = s.mt_physics.start = 1
s.frame_end = s.mt_physics.end = len(samples)
s.mt_physics.show = False
s.use_preview_range = False
for name, rows in [('Pose | Neutral', [neutral, neutral]), ('Pose | Five edits', samples)]:
    action = base.copy()
    action.name = name
    action.use_fake_user = True
    for key, c in addon.blending.curves(action).items():
        c.keyframe_points.clear()
        c.keyframe_points.add(len(rows))
        for i, (point, row) in enumerate(zip(c.keyframe_points, rows)):
            point.co = (i+1 if len(rows)>2 else 1+i*(len(samples)-1)), row[key]
            point.interpolation = 'LINEAR'
        c.update()
    ad.action = action
    action.update_tag()
for label, frame in markers:
    s.timeline_markers.new(label, frame=frame)
mp.preset(cfg, 'REACH')
s.frame_set(1)
cam = setup(ctx, rig)
cam.constraints.clear()
delta = Vector((-5., -7., 1.55))
cam.rotation_euler = (-delta).to_track_quat('-Z', 'Y').to_euler()
cam.location = delta + Vector((0, -.10, .96))
cam.data.ortho_scale = 4.52
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Multi-Pose.blend'))
if '--' in sys.argv:
    folder = Path(sys.argv[-1])
    folder.mkdir(exist_ok=True, parents=True)
    s.render.filepath = str(folder/'pose-')
    bpy.ops.render.render(animation=True)
addon.unregister()
