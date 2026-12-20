"""Verify actual sole samples through a coordinated hand drag on planted feet."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from mathutils import Vector
import bpy,sys
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    with ZipFile(root/'motion_tools-0.21.0.zip') as archive:
        archive.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    import motion_tools as addon
    from motion_tools.posing import Solve
    from motion_tools.physics import soles
    addon.register()
    ctx=bpy.context
    s=ctx.scene
    rig=ctx.object
    rig.animation_data.action=bpy.data.actions['Walk | Flat']
    s.frame_set(1)
    s.mt_pose.coordinated=True
    s.mt_pose.learned=True
    s.mt_pose.strength=1
    def points():
        return [p for _,p in soles(rig,s.mt_physics)]
    ref=points()
    assert max(abs(p.z) for p in ref)<.012
    peak=0
    for side in ('l','r'):
        bpy.ops.motion_tools.select_control(target='CTRL_arm_ik_'+side)
        solver=Solve.configured(ctx)
        for j in range(1,41):
            solver.preview(ctx,Vector((0,-.12,.13))*(j/40),.35,.65)
            assert solver.proposal_status=='suggested'
            peak=max(peak,max((a-b).length for a,b in zip(points(),ref)))
        solver.restore(ctx)
    print('Peak sole drift',peak,flush=True)
    assert peak<.0005
    print('PASS planted feet, both hands')
    addon.unregister()
