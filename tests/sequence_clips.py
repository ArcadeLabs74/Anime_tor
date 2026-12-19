"""Rebuild the offline 30 fps Zero Point samples from the coordinated demos."""
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import motion_tools as addon

addon.register()
ctx = bpy.context
arrays = {}
for kind in ('Walk', 'Run', 'Jump'):
    bpy.ops.wm.open_mainfile(filepath=str(root / f'Zero-Point-Rhythm-{kind}.blend'))
    scene, rig = ctx.scene, ctx.object
    ad = rig.animation_data
    if kind == 'Walk':
        # The saved walk climbs stairs. Rebuild from the level source instead.
        ad.action = bpy.data.actions['Walk | Flat'].copy()
        addon.stride_pose.rebuild(ctx, rig, Vector((0, -1, 0)), 16, False)
        rig.mt_natural.terrain = False
        addon.natural.polish(ctx, rig)
    action = ad.action
    bag = action.layers[0].strips[0].channelbag(ad.action_slot)
    for curve in bag.fcurves:
        if curve.array_index:
            continue
        path = curve.data_path
        dims = 4 if path.endswith('quaternion') else 3
        curves = [bag.fcurves.find(path, index=i) for i in range(dims)]
        samples = [[fc.evaluate(f) for fc in curves] for f in range(1, scene.frame_end + 1)]
        arrays[kind + ':' + path] = np.asarray(samples, dtype=np.float32)
    if kind == 'Walk':
        for name in {key.split('"')[1] for key in arrays}:
            arrays['rest:' + name] = np.asarray(rig.data.bones[name].matrix_local, dtype=np.float32)
np.savez_compressed(root / 'motion_tools/sequence.npz', **arrays)
addon.unregister()
