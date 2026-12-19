"""Add an expanded-model comparison to the previous learned demo."""
import bpy,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
addon.register()
ctx=bpy.context
rig=ctx.object
s=ctx.scene
ad=rig.animation_data
assert ad.action.name=='Compare | Expanded CMU'
ad.action.use_fake_user=True
ad.action=bpy.data.actions['Compare | Stance']
s.frame_set(13)
s.mt_pose.learned=True
s.mt_pose.coordinated=True
s.mt_pose.strength=1
assert bpy.ops.motion_tools.auto_pose(delta=(.04,-.12,.19))=={'FINISHED'}
ad.action.name='Compare | Coordinated'
ad.action.use_fake_user=True
ctx.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Coordinated.blend'))
addon.unregister()
