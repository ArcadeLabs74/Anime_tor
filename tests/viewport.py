"""Run only in a new Blender process with the supplied Footwork.blend."""
import bpy
from pathlib import Path
import sys
import traceback
root = Path(__file__).resolve().parents[1]
assert Path(bpy.data.filepath) == root / 'Footwork.blend'
sys.path.insert(0,str(root))
import motion_tools
motion_tools.register()


def setup():
    try:
        ctx = bpy.context
        area = next(a for a in ctx.screen.areas if a.type == 'VIEW_3D')
        region = next(r for r in area.regions if r.type == 'WINDOW')
        with ctx.temp_override(area=area,region=region):
            ctx.scene.motion_path_settings.part='BOTH'
            ctx.scene.motion_path_settings.step=6
            bpy.ops.motion_tools.path(command='BUILD')
            bpy.ops.motion_tools.path(command='PIN')
            bpy.ops.motion_tools.scan()
            bpy.ops.motion_tools.apply_contacts()
            bpy.ops.motion_tools.path(command='BUILD')
            ctx.scene.frame_set(30)
            rv = area.spaces.active.region_3d
            rv.view_distance = 4.7
            rv.view_location = (0,.89,.1)
            sidebar = next(r for r in area.regions if r.type=='UI')
            if hasattr(sidebar,'active_panel_category'):
                sidebar.active_panel_category='Motion Tools'
            area.tag_redraw()
    except Exception:
        traceback.print_exc()
    bpy.app.timers.register(finish,first_interval=2)


def finish():
    try:
        bpy.ops.screen.screenshot(filepath=str(root/'docs'/'viewport.png'))
        motion_tools.unregister()
        print("Viewport run complete",flush=True)
    finally:
        bpy.ops.wm.quit_blender()


bpy.app.timers.register(setup,first_interval=1.5)
