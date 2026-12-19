"""Use the 0.7 extension extracted into a clean directory with the Reach demo."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import bpy,sys
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as temp:
    with ZipFile(root/'motion_tools-0.18.0.zip') as z:
        z.extractall(Path(temp)/'motion_tools')
    sys.path.insert(0,temp)
    import motion_tools as addon
    addon.register()
    c=bpy.context
    rig=c.object
    assert rig.animation_data.action.name=='Reach | Auto Pose'
    assert c.active_pose_bone.name=='CTRL_arm_ik_l'
    p=rig.pose.bones
    c.scene.frame_set(1)
    start=p['lowerarm_l'].tail.copy()
    feet=[p['calf_'+side].tail.copy() for side in 'lr']
    c.scene.frame_set(13)
    assert (p['lowerarm_l'].tail-start-V((.24,-.23,.57))).length<.0005
    for side,tip in zip('lr',feet):
        assert (p['calf_'+side].tail-tip).length<.0005
    orig=rig.animation_data.action
    assert bpy.ops.motion_tools.auto_pose(delta=(.02,.01,.03))=={'FINISHED'}
    assert orig!=rig.animation_data.action
    assert bpy.ops.motion_tools.path(command='BUILD')=={'FINISHED'}
    print('PASS saved demo, pinned feet, packaged operator and trajectory')
    addon.unregister()
