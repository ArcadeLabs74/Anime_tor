"""Use -Y with Zero-Point-Review.blend to check the packaged tools."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import bpy,sys
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as temp:
    with ZipFile(root/'motion_tools-0.18.0.zip') as z:
        z.extractall(Path(temp)/'motion_tools')
    sys.path.insert(0,temp)
    import motion_tools
    motion_tools.register()
    ctx=bpy.context
    rig=ctx.object
    assert rig.animation_data.action.name=='Vault'
    assert len(rig.pose.bones)==79
    assert abs(ctx.scene.mt_ghost.spread-1.06)<1e-5
    for n in ('CTRL_leg_ik_l','CTRL_arm_ik_r','CTRL_COG'):
        assert bpy.ops.motion_tools.select_control(target=n)=={'FINISHED'}
        assert ctx.active_pose_bone.name==n
    assert bpy.ops.motion_tools.ghosts()=={'FINISHED'}
    data=motion_tools.ghost.active(ctx)
    assert motion_tools.ghost.pick(data,ctx.scene.mt_ghost,6)==[2,10]
    print('PASS review copy, controls, meshes and ghost samples',data['names'])
    motion_tools.unregister()
