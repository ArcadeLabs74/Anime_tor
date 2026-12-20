"""Exercise the optional CMU model from the release archive."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys,bpy,numpy as np
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    with ZipFile(root/'motion_tools-0.21.0.zip') as archive:
        archive.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    if '--' in sys.argv:
        sys.path.insert(0,sys.argv[-1])
    import motion_tools as addon
    from motion_tools import learned
    from motion_tools.posing import Solve,COG,LIMBS
    addon.register()
    ctx=bpy.context
    rig=ctx.object
    ad=rig.animation_data
    s=ctx.scene
    pb=rig.pose.bones
    assert ad.action.name=='Compare | Expanded CMU'
    assert s.mt_pose.learned and s.mt_pose.expanded
    engine=learned.backend('expanded')
    if '--' in sys.argv:
        assert engine.label=='ONNX CPU'
    def positions(name):
        ad.action=bpy.data.actions['Compare | '+name]
        s.frame_set(13)
        return [pb[l].tail.copy() for _,l in LIMBS.values()]+[pb[COG].head.copy()]
    expected=positions('Expanded CMU')
    for name in ('Geometry','Learned'):
        other=positions(name)
        assert max((a-b).length for a,b in zip(expected[:-1],other[:-1]))<.0005
        assert (expected[-1]-other[-1]).length>.0001
    positions('Stance')
    for target in ('CTRL_arm_ik_r','CTRL_arm_ik_l'):
        assert bpy.ops.motion_tools.select_control(target=target)=={'FINISHED'}
        solver=Solve.configured(ctx)
        for i in range(1,41):
            solver.preview(ctx,(.001*i,-.003*i,.00475*i),.35,.65)
            assert solver.proposal_status=='suggested'
        solver.restore(ctx)
    assert bpy.ops.motion_tools.auto_pose(delta=(.04,-.12,.19))=={'FINISHED'}
    assert (pb[COG].head-expected[-1]).length<1e-5
    print('PASS expanded',engine.label,'both hands and saved comparison',flush=True)
    addon.unregister()
