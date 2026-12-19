"""Regression checks for two poses, action ownership, fallback and rollback."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys,bpy
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    with ZipFile(root/'motion_tools-0.19.0.zip') as archive:
        archive.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    import motion_tools as addon
    from motion_tools import between as bt
    addon.register()
    ctx=bpy.context
    from motion_tools import posing, recorded
    import numpy as np
    bpy.ops.wm.open_mainfile(filepath=str(root/'Zero-Point-Inbetweens.blend'))
    rig=ctx.object
    ad=rig.animation_data
    ad.action=original=bpy.data.actions['Step | Two keys']
    opt=rig.mt_between
    opt.recorded=True
    opt.start,opt.end=1,17
    run=bpy.ops.motion_tools.between
    assert run(mode='PREVIEW')=={'FINISHED'}
    print(opt.summary,flush=True)
    assert 'CMU' in opt.summary
    assert run(mode='CANCEL')=={'FINISHED'} and ad.action==original
    bpy.ops.wm.open_mainfile(filepath=str(root/'Zero-Point-Auto-Pose.blend'))
    rig=ctx.object
    ctx.scene.frame_set(1)
    ctx.scene.mt_pose.recorded=True
    solve=posing.Solve.configured(ctx)
    assert isinstance(solve.provider,recorded.RecordedReach)
    solve.preview(ctx,V((.02,.01,.03)),.35,.65)
    print('Mode',solve.status(),solve.proposal_status,flush=True)
    assert solve.status()=='CMU reach'
    solve.commit(ctx)
    assert solve.action!=rig.animation_data.action
    solve=posing.Solve.configured(ctx)
    solve.solve(V((-.5,0,0)),.35,.65)
    assert solve.proposal_status.startswith('fallback')
    addon.unregister()
    print('PASS recorded reach, geometric fallback and editable inbetweens')
