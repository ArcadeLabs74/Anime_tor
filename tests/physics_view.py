"""Capture the demo in a dedicated Blender window, then close that process."""
import bpy,sys,traceback
from pathlib import Path
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
assert Path(bpy.data.filepath)==root/'Zero-Point-Jump.blend'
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
    sp.region_3d.view_location=(0,-1.34,1.03)
    sp.overlay.show_bones=False
    yield .6
    sidebar=next(r for r in area.regions if r.type=='UI')
    try:
        sidebar.active_panel_category='Motion Tools'
    except AttributeError:
        pass
    c.object.animation_data.action=bpy.data.actions['Jump | Draft']
    c.scene.frame_set(22)
    with c.temp_override(area=area,region=region):
        bpy.ops.motion_tools.physics(mode='ARC')
        c.scene.mt_ghost.mode='FIXED'
        c.scene.mt_ghost.first=13
        c.scene.mt_ghost.second=31
        c.scene.mt_ghost.spread=0
        c.scene.mt_ghost.opacity=.32
        bpy.ops.motion_tools.ghosts()
    area.tag_redraw()
    yield 1.4
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'jump.png'))
    with c.temp_override(area=area,region=region):
        bpy.ops.motion_tools.ghosts(clear=True)
        bpy.ops.motion_tools.physics(mode='RANGE')
        bpy.ops.motion_tools.physics(mode='SCAN')
    c.scene.frame_set(8)
    sp.region_3d.view_location=(.4,-.12,.8)
    sp.region_3d.view_rotation=V((-2,5,-3)).to_track_quat('-Z','Y')
    sp.region_3d.view_distance=2.75
    c.scene.mt_physics.segments=True
    area.tag_redraw()
    yield .85
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'support.png'))
    print('PASS viewport capture',flush=True)
    motion_tools.unregister()
steps=demo()
bpy.app.timers.register(run,first_interval=1.5)
