"""Bake a fresh comparison action from the candidate ZIP on a copy of the demo."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import bpy

folder = Path(sys.argv[-1]).resolve()
target = folder/'Zero-Point-Bridge.blend'
if target.exists():
    raise FileExistsError(target)
with TemporaryDirectory() as tmp:
    with ZipFile(folder/'motion_tools-0.19.1.zip') as z:
        z.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    import motion_tools
    motion_tools.register()
    ctx = bpy.context
    ad = ctx.object.animation_data
    assert ad.action.name=='Compare | Coordinated'
    ad.action.use_fake_user=True
    ad.action.name='Compare | Previous 0.19.0'
    ad.action=bpy.data.actions['Compare | Stance']
    ctx.scene.frame_set(13)
    ctx.scene.mt_pose.learned=True
    ctx.scene.mt_pose.coordinated=True
    ctx.scene.mt_pose.strength=1
    assert bpy.ops.motion_tools.auto_pose(delta=(.04,-.12,.19))=={'FINISHED'}
    ad.action.name='Compare | Coordinated'
    ad.action.use_fake_user=True
    ctx.scene.frame_set(1)
    ctx.scene.frame_set(13)
    bpy.ops.wm.save_as_mainfile(filepath=str(target))
    motion_tools.unregister()
