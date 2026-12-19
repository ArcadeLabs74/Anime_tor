"""Capture the demo in a dedicated Blender window, then close that process."""
import bpy,sys,traceback
from pathlib import Path
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
assert Path(bpy.data.filepath)==root/'Zero-Point-Terrain.blend'
sys.path.insert(0,str(root))
import motion_tools
motion_tools.register()
c=bpy.context

def run():
    try:
        return next(steps)
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
    bpy.ops.wm.quit_blender()

def demo():
    area=next(a for a in c.screen.areas if a.type=='VIEW_3D')
    region=next(r for r in area.regions if r.type=='WINDOW')
    sp=area.spaces.active
    sp.show_region_ui=True
    sp.region_3d.view_location=(.0,-.26,.82)
    sp.overlay.show_bones=False
    sp.region_3d.view_distance=3.85
    sp.shading.show_cavity=True
    sp.shading.cavity_type="BOTH"
    yield .6
    sidebar=next(r for r in area.regions if r.type=='UI')
    try:
        sidebar.active_panel_category='Motion Tools'
    except AttributeError:
        pass
    c.scene.frame_set(40)
    area.tag_redraw()
    yield 1.5
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'terrain.png'))
    motion_tools.unregister()
steps=demo()
bpy.app.timers.register(run,first_interval=1.5)
