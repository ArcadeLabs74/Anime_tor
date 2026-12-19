"""Open only with the review copy in a separate Blender process, with -Y."""
import bpy,sys,traceback
from pathlib import Path
root=Path(__file__).resolve().parents[1]
assert Path(bpy.data.filepath)==root/'Zero-Point-Review.blend'
sys.path.insert(0,str(root))
import motion_tools
motion_tools.register()

def close():
    try:
        bpy.ops.screen.screenshot(filepath=str(root/'docs'/'zero-point.png'))
    finally:
        motion_tools.unregister()
        bpy.ops.wm.quit_blender()

def setup():
    try:
        ctx=bpy.context
        area=next(a for a in ctx.screen.areas if a.type=='VIEW_3D')
        region=next(r for r in area.regions if r.type=='WINDOW')
        with ctx.temp_override(area=area,region=region):
            sp=area.spaces.active
            sp.show_region_ui=False
            from mathutils import Vector
            sp.region_3d.view_rotation=Vector((-3,5,-.75)).to_track_quat('-Z','Y')
            sp.region_3d.view_location=(0,-.15,.58)
            sp.region_3d.view_distance=3.2
            ctx.scene.mt_ghost.spread=1.06
            ctx.scene.mt_ghost.opacity=.48
            bpy.ops.motion_tools.ghosts()
            area.tag_redraw()
    except Exception:
        traceback.print_exc()
    bpy.app.timers.register(close,first_interval=2)
bpy.app.timers.register(setup,first_interval=1.5)
