import sys,bpy
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools
motion_tools.register()
r=bpy.context.object
r.animation_data.action=bpy.data.actions['Step | Two keys']
opt=r.mt_between
opt.start,opt.end=1,17
opt.recorded=True
run=bpy.ops.motion_tools.between
assert run(mode='PREVIEW')=={'FINISHED'}
assert run(mode='KEEP')=={'FINISHED'}
r.animation_data.action.name='Step | Recorded'
bpy.context.scene.frame_set(9)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Recorded.blend'),compress=True)
