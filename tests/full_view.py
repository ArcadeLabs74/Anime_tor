"""Separate Blender window only. Capture the practice viewport, then close."""
import bpy,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
assert Path(bpy.data.filepath)==root/'Full-Body.blend'
sys.path.insert(0,str(root))
import motion_tools as addon
addon.register()

def screenshot():
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'full-body.png'))
    bpy.context.scene.frame_set(13)
    bpy.context.object.data.collections['Skeleton'].is_visible=True
    bpy.app.timers.register(close,first_interval=1.0)

def close():
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'full-skeleton.png'))
    addon.unregister()
    bpy.ops.wm.quit_blender()

bpy.app.timers.register(screenshot,first_interval=1.7)
